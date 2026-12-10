"""Remessa Unicred Cooperativa CNAB 240, versões 103 de arquivo e 042 de lote."""

from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import GenerationResult
from .models import PaymentRemittance


_GENERATOR = _TransferBatch042(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
)


class UnicredCooperativaPagForGenerator:
    """Gera um lote Unicred Cooperativa de pagamentos em conta com segmentos A e B."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _GENERATOR.generate(remittance)
