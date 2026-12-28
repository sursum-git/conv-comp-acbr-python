"""Leitura posicional do N4 GARE-SP no perfil genérico herdado do ACBr."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _read_amount, _read_date


@dataclass(frozen=True, slots=True)
class GareSpReturnGuide:
    """Campos de N4 para conferência; o conteúdo não comprova pagamento."""

    revenue_code: str
    registration_type: str
    registration_number: str
    tax_code: str
    due_date: date | None
    state_registration: str
    label_number: str
    reference: str
    installment_number: str
    revenue_amount: Decimal | None
    penalty_amount: Decimal | None
    interest_amount: Decimal | None


def read_gare_sp_return_guide(row: str) -> GareSpReturnGuide:
    """Lê os campos nas posições gravadas pelo escritor N4 genérico."""
    return GareSpReturnGuide(
        row[110:116], row[116:118], row[118:132], row[132:134], _read_date(row[134:142]),
        row[142:154], row[154:167], row[167:173], row[173:186], _read_amount(row[186:201]),
        _read_amount(row[201:215]), _read_amount(row[215:229]),
    )
