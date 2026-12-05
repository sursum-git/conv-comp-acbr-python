"""API de geração de remessas de pagamentos."""

from . import banco_do_brasil
from .diagnostics import GenerationResult
from .models import PaymentRemittance


class PagForGenerator:
    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return banco_do_brasil.generate(remittance)
