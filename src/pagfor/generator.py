"""API de geração de remessas de pagamentos."""

from . import banco_do_brasil
from .diagnostics import GenerationResult
from .models import PaymentRemittance


class PagForGenerator:
    def generate(self, remittance: PaymentRemittance | None, *, cancel_concessions: bool = False) -> GenerationResult:
        """Gera a remessa BB. Use cancel_concessions para excluir um lote de contas agendadas."""
        return banco_do_brasil.generate(remittance, cancel_concessions=cancel_concessions)
