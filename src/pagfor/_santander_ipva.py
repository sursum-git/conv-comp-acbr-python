"""Segmento N3 de IPVA para o PagFor Santander v11.7."""

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _record, _text
from ._santander_vehicle import _DETRAN_STATES, _PLATE, _document, _optional_identifier, _renavam_fields
from .models import IpvaPayment


def _ipva_segment(payment: IpvaPayment, sequence: int) -> tuple[str, int]:
    """Serializa exclusivamente o N3/IPVA Santander de 240 posições."""
    if payment.revenue_code not in ("", "000000"):
        raise _InvalidField("revenue_code", "O IPVA Santander reserva a receita com zeros.")
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o Nosso Número vazio na inclusão de IPVA Santander.")
    if payment.due_date is not None:
        raise _InvalidField("due_date", "O N3 Santander não possui campo de vencimento.")
    if _cents(payment.discount, "discount", allow_zero=True):
        raise _InvalidField("discount", "O N3 Santander não possui campo de desconto.")

    kind, document = _document(payment.taxpayer_tax_id)
    exercise = _digits(payment.exercise, 4, "exercise", exact=True)
    old_renavam, new_renavam = _renavam_fields(payment)
    state = payment.state
    if not isinstance(state, str) or len(state) != 2 or not state.isascii() or not state.isalpha():
        raise _InvalidField("state", "Informe a sigla da UF do veículo.")
    state = state.upper()
    if state not in _DETRAN_STATES:
        raise _InvalidField("state", "O IPVA Santander aceita somente veículos de SP, PR ou MG.")
    municipality = _digits(payment.municipality, 5, "municipality", exact=True)
    if municipality == "00000":
        raise _InvalidField("municipality", "Informe o código de município do veículo.")
    plate = payment.plate
    if not isinstance(plate, str) or not plate.isascii() or _PLATE.fullmatch(plate) is None:
        raise _InvalidField("plate", "Informe a placa no formato LLLNNNN.")
    option = _digits(payment.payment_option, 1, "payment_option", exact=True)
    if not "1" <= option <= "8":
        raise _InvalidField("payment_option", "Informe uma opção de pagamento de IPVA entre 1 e 8.")
    cents = _cents(payment.amount)
    return _record(
        "03300013", f"{sequence:05d}", "N000",
        _optional_identifier(payment.payer_reference, "payer_reference"), " " * 20,
        _text(payment.taxpayer_name, 30, "taxpayer_name"), _date_field(payment.payment_date, "payment_date"),
        f"{cents:015d}", "0" * 6, kind, document, "25", exercise, old_renavam, state, municipality,
        plate.upper(), option, new_renavam, " " * 56, " " * 10,
    ), cents
