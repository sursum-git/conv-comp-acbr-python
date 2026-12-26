"""API de geração de remessas de pagamentos."""

from . import banco_do_brasil
from .diagnostics import GenerationResult
from .models import PaymentRemittance


class PagForGenerator:
    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *, cancel_concessions: bool = False,
                         cancel_scheduled: bool = False) -> GenerationResult:
        """Gera um arquivo BB com lotes independentes do mesmo contexto."""
        return banco_do_brasil.generate_batches(
            remittances, cancel_concessions=cancel_concessions, cancel_scheduled=cancel_scheduled,
        )

    def generate(self, remittance: PaymentRemittance | None, *, cancel_concessions: bool = False,
                 cancel_scheduled: bool = False) -> GenerationResult:
        """Gera a remessa BB. cancel_scheduled exclui agendamentos em lotes O, J/J52 ou N."""
        return banco_do_brasil.generate(remittance, cancel_concessions=cancel_concessions, cancel_scheduled=cancel_scheduled)
