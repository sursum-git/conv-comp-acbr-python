"""Consulta Santander de tributos veiculares pelo serviço 14."""

from ._cnab240 import _InvalidField, _date_field, _digits, _record, _text
from ._santander_vehicle import _DETRAN_STATES, _PLATE, _document, _optional_identifier, _renavam_fields
from .models import SantanderVehicleTaxQuery


_FORMS = {"IPVA": "25", "DPVAT": "27", "LICENSING": "26"}


def _vehicle_query_segment(query: SantanderVehicleTaxQuery, sequence: int) -> tuple[str, str]:
    if not isinstance(query.tax_kind, str) or query.tax_kind not in _FORMS:
        raise _InvalidField("tax_kind", "Informe IPVA, DPVAT ou LICENSING.")
    form = _FORMS[query.tax_kind]
    if not isinstance(query.state, str) or query.state.upper() not in _DETRAN_STATES:
        raise _InvalidField("state", "Informe SP, PR ou MG para a consulta Santander.")
    state = query.state.upper()
    option = query.payment_option
    if query.tax_kind == "IPVA":
        valid_options = tuple("12345678")
    elif state == "PR":
        valid_options = ("3", "4") if query.tax_kind == "DPVAT" else ("1", "2")
    else:
        valid_options = ("5",)
    if option not in valid_options:
        raise _InvalidField("payment_option", "Informe uma opção compatível com a modalidade e UF.")
    if query.tax_kind == "LICENSING":
        if query.withdrawal_option not in (("1", "2") if state == "SP" else ("0",)):
            raise _InvalidField("withdrawal_option", "Informe a opção de retirada compatível com a UF.")
        withdrawal = query.withdrawal_option
    else:
        if query.withdrawal_option != "":
            raise _InvalidField("withdrawal_option", "A consulta não possui opção de retirada de CRLV.")
        withdrawal = ""
    exercise = _digits(query.exercise, 4, "exercise", exact=True)
    if exercise == "0000":
        raise _InvalidField("exercise", "Informe o exercício da consulta.")
    kind, document = _document(query.taxpayer_tax_id, query.tax_kind)
    old, new = _renavam_fields(query)
    municipality = _digits(query.municipality, 5, "municipality", exact=True)
    if municipality == "00000":
        raise _InvalidField("municipality", "Informe o código de município do veículo.")
    if not isinstance(query.plate, str) or not query.plate.isascii() or _PLATE.fullmatch(query.plate) is None:
        raise _InvalidField("plate", "Informe a placa no formato LLLNNNN.")
    segment = _record(
        "03300013", f"{sequence:05d}", "N000", _optional_identifier(query.payer_reference, "payer_reference"),
        " " * 20, _text(query.taxpayer_name, 30, "taxpayer_name"), _date_field(query.query_date, "query_date"),
        "0" * 15, "0" * 6, kind, document, form, exercise, old, state, municipality, query.plate.upper(),
        option, withdrawal, new, " " * (55 if withdrawal else 56), " " * 10,
    )
    return segment, form
