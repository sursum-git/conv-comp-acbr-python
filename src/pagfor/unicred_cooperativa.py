"""Remessa Unicred Cooperativa CNAB 240, versões 103 de arquivo e 042 de lote."""

from functools import partial

from ._cnab240_boleto import _conventional_boleto
from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import GenerationResult
from .models import PaymentRemittance


_GENERATOR = _TransferBatch042(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    boleto_segments=partial(_conventional_boleto, bank="136", j52_movement="01"),
)


class UnicredCooperativaPagForGenerator:
    """Gera um lote Unicred Cooperativa de pagamentos em conta (A/B) ou boletos (J/J52 e J53 para DDA)."""

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False) -> GenerationResult:
        return _GENERATOR.generate(remittance, dda=dda)
