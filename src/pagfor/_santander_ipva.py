"""Segmento N3 de IPVA para o PagFor Santander v11.7."""

import re

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _identifier, _record, _text
from ._tax_return import valid_numeric_registration
from .models import IpvaPayment


_DETRAN_STATES = frozenset(("SP", "PR", "MG"))
_PLATE = re.compile(r"[A-Za-z]{3}[0-9]{4}")


def _optional_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _document(value: str) -> tuple[str, str]:
    if not isinstance(value, str) or len(value) not in (11, 14):
        raise _InvalidField("taxpayer_tax_id", "Informe os 11 dígitos do CPF ou os 14 dígitos do CNPJ.")
    cpf = len(value) == 11
    document = _digits(value, len(value), "taxpayer_tax_id", exact=True)
    padded = document.zfill(14)
    if not valid_numeric_registration(padded, cpf=cpf):
        raise _InvalidField("taxpayer_tax_id", "Informe um CPF ou CNPJ válido para o IPVA Santander.")
    return ("01" if cpf else "02"), padded


def _renavam_fields(payment: IpvaPayment) -> tuple[str, str]:
    old = "0" * 9 if payment.renavam == "" else _digits(payment.renavam, 9, "renavam", exact=True)
    raw_new = payment.new_renavam
    if raw_new == "":
        new = "0" * 12
    else:
        if (not isinstance(raw_new, str) or not raw_new.isascii() or not raw_new.isdigit()
                or len(raw_new) not in (11, 12) or (len(raw_new) == 12 and raw_new[0] != "0")):
            raise _InvalidField("new_renavam", "Informe o novo RENAVAM com 11 dígitos.")
        new = raw_new[-11:].zfill(12)
    if old == "0" * 9 and new == "0" * 12:
        raise _InvalidField("renavam", "Informe o RENAVAM antigo ou o novo RENAVAM.")
    return old, new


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
