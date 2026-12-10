"""Remessa Sicredi CNAB 240, versões 082 de arquivo e 042 de lote."""

from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import GenerationResult
from .models import PaymentRemittance


_GENERATOR = _TransferBatch042(bank_code="748", bank_name="Sicredi", file_layout="082")


class SicrediPagForGenerator:
    """Gera um lote Sicredi de pagamentos em conta com segmentos A e B."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _GENERATOR.generate(remittance)
