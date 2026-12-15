"""Remessa Unicred Cooperativa CNAB 240, incluindo perfil contratual Unimed Lavras."""

from dataclasses import dataclass
from functools import partial

from ._cnab240 import _InvalidField
from ._cnab240_boleto import _conventional_boleto
from ._cnab240_supplier import _concession_segment
from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import Diagnostic, GenerationResult
from .models import ConcessionPayment, PaymentRemittance


_GENERATOR = _TransferBatch042(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    boleto_segments=partial(_conventional_boleto, bank="136", j52_movement="01"),
)

_UNIMED_LAVRAS_CONCESSION_PROFILE = "unimed_lavras_2023"


@dataclass(frozen=True, slots=True)
class _UnimedLavrasConcessionBatch(_TransferBatch042):
    """Envelope Unicred 103/046 exclusivo do convênio Unimed Lavras."""

    concession_service: str = "20"

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        details = []
        total = 0
        for payment in remittance.payments:
            reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            if not isinstance(payment, ConcessionPayment):
                error = _InvalidField("payments", "O perfil Unimed Lavras aceita somente contas de arrecadação.")
                error.reference = reference
                raise error
            try:
                if payment.our_number != "":
                    raise _InvalidField("our_number", "O perfil Unimed Lavras exige Nosso Número em branco.")
                detail, cents = _concession_segment(payment, len(details) + 1, self.bank_code)
            except _InvalidField as error:
                error.reference = payment.payer_reference
                raise
            details.append(detail)
            total += cents
        return details, self.concession_service, "11", total


_UNIMED_LAVRAS_CONCESSION_GENERATORS = {
    service: _UnimedLavrasConcessionBatch(
        bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
        payment_limit=99999, batch_layout="046", batch_tail="  01" + " " * 16,
        concession_service=service,
    )
    for service in ("20", "22")
}


class UnicredCooperativaPagForGenerator:
    """Gera A/B, J/J52 ou o perfil O-only contratual Unimed Lavras da Unicred."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
    ) -> GenerationResult:
        """Ative O somente com o perfil contratual e o serviço explícito do convênio."""
        if concession_profile is None:
            if concession_service is not None:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Informe concession_profile para usar concession_service.", "concession_profile",
                ),))
            return _GENERATOR.generate(remittance, dda=dda)
        if concession_profile != _UNIMED_LAVRAS_CONCESSION_PROFILE:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe concession_profile como unimed_lavras_2023.", "concession_profile",
            ),))
        if concession_service not in ("20", "22"):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe concession_service como 20 ou 22.", "concession_service",
            ),))
        return _UNIMED_LAVRAS_CONCESSION_GENERATORS[concession_service].generate(remittance, dda=dda)
