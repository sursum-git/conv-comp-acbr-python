"""Leitura posicional do segmento N8 de DARJ em retornos CNAB 240."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _read_amount, _read_date


@dataclass(frozen=True, slots=True)
class DarjReturnGuide:
    """Campos específicos do N8, preservados para conferência de DARJ."""

    revenue_code: str
    registration_type: str
    registration_number: str
    state_registration: str
    origin_document: str
    principal_amount: Decimal | None
    monetary_update_amount: Decimal | None
    mora_amount: Decimal | None
    penalty_amount: Decimal | None
    due_date: date | None
    period_or_installment: str


def read_darj_return_guide(row: str) -> DarjReturnGuide:
    """Lê N8 conforme os offsets gravados pelo writer atual do ACBr."""
    return DarjReturnGuide(
        row[110:116], row[116:118], row[118:132], row[132:140], row[140:156],
        _read_amount(row[156:171]), _read_amount(row[171:186]), _read_amount(row[186:201]),
        _read_amount(row[201:216]), _read_date(row[216:224]), row[224:230],
    )


def validate_darj_complement_order(complements: list[str], *, repeatable_b: bool = False) -> None:
    """Aceita somente N8 seguido de B opcional, W repetível e Z opcional."""
    order = {"B": 0, "W": 1, "Z": 2}
    previous = -1
    seen = set()
    for row in complements:
        segment = row[13]
        rank = order.get(segment)
        if rank is None or rank < previous or (segment in seen and segment != "W" and not (segment == "B" and repeatable_b)):
            raise ValueError("Complementos DARJ esperados em ordem B, W e Z.")
        previous = rank
        seen.add(segment)
