"""Complementos N5, N6 e N7 dos perfis tributários de compatibilidade ACBr."""

from collections.abc import Callable

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _record, _tax_id, _tax_id_alphanumeric, _text
from .models import DpvatPayment, IpvaPayment, LicensingPayment


_VEHICLE_TAX_PAYMENTS = (IpvaPayment, DpvatPayment, LicensingPayment)


def _choice(value: str, field: str, allowed: str, message: str) -> str:
    choice = _text(value, 1, field)
    if choice not in allowed:
        raise _InvalidField(field, message)
    return choice


def _state(value: str) -> str:
    state = _text(value, 2, "state")
    if not state.isalpha():
        raise _InvalidField("state", "Informe a UF com duas letras.")
    return state


def _plate(value: str) -> str:
    plate = _text(value, 7, "plate")
    conventional = plate[:3].isalpha() and plate[3:].isdigit()
    mercosur = plate[:3].isalpha() and plate[3].isdigit() and plate[4].isalpha() and plate[5:].isdigit()
    if not conventional and not mercosur:
        raise _InvalidField("plate", "Informe a placa no formato LLLNNNN ou LLLNLNN.")
    return plate


def _vehicle_tax_form(payment: IpvaPayment | DpvatPayment | LicensingPayment) -> tuple[str, str, str]:
    if isinstance(payment, IpvaPayment):
        return "25", _choice(payment.payment_option, "payment_option", "12345678", "Informe a opção de IPVA de 1 a 8."), ""
    if isinstance(payment, DpvatPayment):
        return "27", "5", ""
    return "26", "5", _choice(
        payment.withdrawal_option, "withdrawal_option", "12", "Informe a retirada do CRLV como 1 ou 2.",
    )


def _vehicle_tax_segment(
    payment: IpvaPayment | DpvatPayment | LicensingPayment, sequence: int, bank: str,
    payer_reference: str, our_number: str, occurrences: str, *, allow_alphanumeric_cnpj: bool = False,
) -> tuple[str, int]:
    form, payment_option, withdrawal_option = _vehicle_tax_form(payment)
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    formatter = _tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id
    document = formatter(payment.taxpayer_tax_id, "taxpayer_tax_id")
    registration = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    exercise = _digits(payment.exercise, 4, "exercise", exact=True)
    renavam = _digits(payment.renavam, 9, "renavam")
    state = _state(payment.state)
    municipality = _digits(payment.municipality, 5, "municipality")
    plate = _plate(payment.plate)
    new_renavam = _digits(payment.new_renavam, 12, "new_renavam")
    total = _cents(payment.amount, "amount")
    complement = (
        revenue + registration + document + form + exercise + renavam + state + municipality + plate
        + payment_option + withdrawal_option + new_renavam + " " * (56 - len(withdrawal_option))
    )
    return _record(
        bank, "00013", f"{sequence:05d}", "N", "000", payer_reference, our_number,
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}", complement, occurrences,
    ), total


def _acbr_vehicle_tax_batch_details(
    payments, bank: str, identifier: Callable[[str, str], str], *, mixed_message: str,
    occurrences: str = " " * 10, allow_alphanumeric_cnpj: bool = False,
) -> tuple[list[str], str, int]:
    """Monta N5, N6 ou N7 homogêneo sem assumir aceite de banco."""
    first_type = next((kind for kind in _VEHICLE_TAX_PAYMENTS if isinstance(payments[0], kind)), None)
    if first_type is None:
        raise _InvalidField("payments", mixed_message)
    details = []
    total = 0
    form = ""
    for sequence, payment in enumerate(payments, 1):
        reference = getattr(payment, "payer_reference", None)
        try:
            if not isinstance(payment, first_type):
                raise _InvalidField("payments", mixed_message)
            detail, cents = _vehicle_tax_segment(
                payment, sequence, bank, identifier(payment.payer_reference, "payer_reference"),
                identifier(payment.our_number, "our_number"), occurrences,
                allow_alphanumeric_cnpj=allow_alphanumeric_cnpj,
            )
            form, _, _ = _vehicle_tax_form(payment)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, form, total
