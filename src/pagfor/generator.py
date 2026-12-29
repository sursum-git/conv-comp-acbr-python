"""API de geração de remessas de pagamentos."""

from . import banco_do_brasil
from .diagnostics import GenerationResult
from .models import PaymentRemittance, PostalAddress


class PagForGenerator:
    def generate_fgts_cancellation(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                                   company_address: PostalAddress | None = None,
                                   batch_message_profile: str | None = None) -> GenerationResult:
        """Gera exclusão estrutural FGTS BB; O/W1 e chave exigem homologação."""
        return banco_do_brasil.generate_fgts_cancellation(remittance, batch_message=batch_message, company_address=company_address,
                                                         batch_message_profile=batch_message_profile)

    def generate_payroll(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                         company_address: PostalAddress | None = None, batch_message_profile: str | None = None) -> GenerationResult:
        """Gera remessa de folha BB com crédito em conta corrente ou poupança interna."""
        return banco_do_brasil.generate_payroll(remittance, batch_message=batch_message, company_address=company_address,
                                               batch_message_profile=batch_message_profile)

    def generate_payroll_cancellation(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                                      company_address: PostalAddress | None = None,
                                      batch_message_profile: str | None = None) -> GenerationResult:
        """Gera exclusão estrutural de folha BB; a homologação do convênio é necessária."""
        return banco_do_brasil.generate_payroll_cancellation(remittance, batch_message=batch_message, company_address=company_address,
                                                            batch_message_profile=batch_message_profile)

    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *, cancel_concessions: bool = False,
                         cancel_scheduled: bool = False, payroll_batches: tuple[int, ...] = (),
                         payroll_cancellation_batches: tuple[int, ...] = (), tax_profile: str | None = None,
                         batch_messages: tuple[str | None, ...] | None = None,
                         company_addresses: tuple[PostalAddress | None, ...] | None = None,
                         batch_message_profile: str | None = None) -> GenerationResult:
        """Gera um arquivo BB com lotes independentes do mesmo contexto."""
        return banco_do_brasil.generate_batches(
            remittances, cancel_concessions=cancel_concessions, cancel_scheduled=cancel_scheduled,
            payroll_batches=payroll_batches, payroll_cancellation_batches=payroll_cancellation_batches,
            tax_profile=tax_profile, batch_messages=batch_messages, company_addresses=company_addresses,
            batch_message_profile=batch_message_profile,
        )

    def generate(self, remittance: PaymentRemittance | None, *, cancel_concessions: bool = False,
                 cancel_scheduled: bool = False, tax_profile: str | None = None, batch_message: str | None = None,
                 company_address: PostalAddress | None = None, batch_message_profile: str | None = None) -> GenerationResult:
        """Gera a remessa BB. cancel_scheduled exclui agendamentos em lotes O, J/J52 ou N."""
        return banco_do_brasil.generate(remittance, cancel_concessions=cancel_concessions,
                                       cancel_scheduled=cancel_scheduled, tax_profile=tax_profile,
                                       batch_message=batch_message, company_address=company_address,
                                       batch_message_profile=batch_message_profile)
