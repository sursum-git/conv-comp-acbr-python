"""Campos comuns do segmento O em retornos CNAB 240 de arrecadação."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _read_amount, _read_date


@dataclass(frozen=True, slots=True)
class ConcessionReturnFields:
    sequence: int
    movement: str
    barcode: str
    concessionaire_name: str
    due_date: date | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


def read_concession_return_fields(row: str) -> ConcessionReturnFields:
    """Lê as posições compartilhadas de O (arrecadação com código de barras)."""
    return ConcessionReturnFields(
        int(row[8:13]), row[14:17], row[17:61], row[61:91].rstrip(" "),
        _read_date(row[91:99]), _read_date(row[99:107]), _read_amount(row[107:122]),
        row[122:142].rstrip(" "), row[142:162].rstrip(" "), row[162:230],
        _occurrences(row), row[230:],
    )
