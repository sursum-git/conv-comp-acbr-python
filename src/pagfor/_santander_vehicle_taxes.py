"""Segmentos N4/N5 de guias de veículo para o PagFor Santander v11.7."""

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _record, _text
from ._santander_vehicle import (
    _DETRAN_STATES, _PLATE, _document, _normalized_renavam, _optional_identifier, _renavam_fields,
)
from .models import DpvatPayment, LicensingPayment, SantanderDpvatPayment, SantanderLicensingPayment


def _vehicle_fields(payment: DpvatPayment | LicensingPayment, guide: str) -> tuple[
    str, str, str, str, str, str, str, str, int,
]:
    if payment.revenue_code not in ("", "000000"):
        raise _InvalidField("revenue_code", f"O {guide} Santander reserva a receita com zeros.")
    if payment.our_number != "":
        raise _InvalidField("our_number", f"Deixe o Nosso Número vazio na inclusão de {guide} Santander.")

    kind, document = _document(payment.taxpayer_tax_id, guide)
    exercise = _digits(payment.exercise, 4, "exercise", exact=True)
    old_renavam, new_renavam = _renavam_fields(payment)
    state = payment.state
    if not isinstance(state, str) or len(state) != 2 or not state.isascii() or not state.isalpha():
        raise _InvalidField("state", "Informe a sigla da UF do veículo.")
    state = state.upper()
    if state not in _DETRAN_STATES:
        raise _InvalidField("state", f"O {guide} Santander aceita somente veículos de SP, PR ou MG.")
    municipality = _digits(payment.municipality, 5, "municipality", exact=True)
    if municipality == "00000":
        raise _InvalidField("municipality", "Informe o código de município do veículo.")
    plate = payment.plate
    if not isinstance(plate, str) or not plate.isascii() or _PLATE.fullmatch(plate) is None:
        raise _InvalidField("plate", "Informe a placa no formato LLLNNNN.")
    return kind, document, exercise, old_renavam, new_renavam, state, municipality, plate.upper(), _cents(payment.amount)


def _detail_fields(payment: DpvatPayment | LicensingPayment) -> tuple[str, str, str]:
    return (
        _optional_identifier(payment.payer_reference, "payer_reference"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"),
    )


def _dpvat_fields(payment: DpvatPayment | SantanderDpvatPayment) -> tuple[tuple[str, str, str, str, str, str, str, str, int], tuple[str, str, str]]:
    wrapped = isinstance(payment, SantanderDpvatPayment)
    guide = payment.payment if wrapped else payment
    if not isinstance(guide, DpvatPayment):
        raise _InvalidField("payment", "Informe uma guia DPVAT para o Santander.")
    fields = _vehicle_fields(guide, "DPVAT")
    if fields[5] == "PR" and not wrapped:
        raise _InvalidField("state", "O DPVAT Santander para PR exige SantanderDpvatPayment com opção 3 ou 4.")
    if wrapped and (fields[5] != "PR" or payment.payment_option not in ("3", "4")):
        raise _InvalidField("payment_option", "Informe opção 3 ou 4 exclusivamente para DPVAT do PR.")
    return fields, _detail_fields(guide)


def _dpvat_segment(payment: DpvatPayment | SantanderDpvatPayment, sequence: int) -> tuple[str, int]:
    """Serializa exclusivamente o N4/DPVAT Santander de 240 posições."""
    (kind, document, exercise, old_renavam, new_renavam, state, municipality, plate, cents), (reference, name, payment_date) = _dpvat_fields(payment)
    return _record(
        "03300013", f"{sequence:05d}", "N000",
        reference, " " * 20, name, payment_date,
        f"{cents:015d}", "0" * 6, kind, document, "27", exercise, old_renavam, state, municipality,
        plate, payment.payment_option if isinstance(payment, SantanderDpvatPayment) else "5", new_renavam,
        " " * 56, " " * 10,
    ), cents


def _dpvat_duplicate_key(payment: DpvatPayment | SantanderDpvatPayment) -> tuple[str, str, str]:
    fields, _ = _dpvat_fields(payment)
    guide = payment.payment if isinstance(payment, SantanderDpvatPayment) else payment
    return "27", _normalized_renavam(guide), fields[2]


def _licensing_options(payment: LicensingPayment, state: str, *, with_shipping: bool = False) -> tuple[str, str]:
    option = payment.payment_option
    withdrawal = payment.withdrawal_option
    if state in ("SP", "MG"):
        if option not in ("", "5"):
            raise _InvalidField("payment_option", "Licenciamento Santander em SP ou MG exige opção de pagamento 5.")
        option = "5"
    elif option not in ("1", "2"):
        raise _InvalidField("payment_option", "Licenciamento Santander no PR exige opção de pagamento 1 ou 2.")

    if state == "SP":
        if withdrawal == "1" and not with_shipping:
            raise _InvalidField(
                "withdrawal_option",
                "A retirada de CRLV pelos Correios exige taxa de expedição; use SantanderLicensingPayment.",
            )
        if withdrawal not in (("1", "2") if with_shipping else ("2",)):
            raise _InvalidField("withdrawal_option", "Licenciamento Santander em SP exige retirada de CRLV 2.")
    elif withdrawal != "0":
        raise _InvalidField("withdrawal_option", "Licenciamento Santander em MG ou PR exige retirada de CRLV 0.")
    return option, withdrawal


def _licensing_fields(
    payment: LicensingPayment | SantanderLicensingPayment,
) -> tuple[tuple[str, str, str, str, str, str, str, str, int], tuple[str, str, str], str, str]:
    wrapped = isinstance(payment, SantanderLicensingPayment)
    guide = payment.payment if wrapped else payment
    if not isinstance(guide, LicensingPayment):
        raise _InvalidField("payment", "Informe uma guia de licenciamento para o Santander.")
    if guide.due_date is not None:
        raise _InvalidField("due_date", "O N5 Santander não possui campo de vencimento.")
    fields = _vehicle_fields(guide, "licenciamento")
    if wrapped:
        if fields[5] != "SP" or guide.withdrawal_option != "1":
            raise _InvalidField("withdrawal_option", "A taxa de expedição exige retirada 1 em SP.")
        shipping = _cents(payment.shipping_fee, "shipping_fee")
        total = fields[8] + shipping
        if total >= 10**15:
            raise _InvalidField("amount", "O total com taxa excede o campo de 15 posições.")
        fields = (*fields[:8], total)
    option, withdrawal = _licensing_options(guide, fields[5], with_shipping=wrapped)
    return fields, _detail_fields(guide), option, withdrawal


def _licensing_segment(payment: LicensingPayment | SantanderLicensingPayment, sequence: int) -> tuple[str, int]:
    """Serializa exclusivamente o N5/licenciamento Santander de 240 posições."""
    (kind, document, exercise, old_renavam, new_renavam, state, municipality, plate, cents), (reference, name, payment_date), option, withdrawal = _licensing_fields(payment)
    return _record(
        "03300013", f"{sequence:05d}", "N000",
        reference, " " * 20, name, payment_date,
        f"{cents:015d}", "0" * 6, kind, document, "26", exercise, old_renavam, state, municipality,
        plate, option, withdrawal, new_renavam, " " * 55, " " * 10,
    ), cents


def _licensing_duplicate_key(payment: LicensingPayment | SantanderLicensingPayment) -> tuple[str, str]:
    _licensing_fields(payment)
    return "26", _normalized_renavam(payment.payment if isinstance(payment, SantanderLicensingPayment) else payment)
