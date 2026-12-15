"""Remessa Unicred Cooperativa CNAB 240, incluindo perfil contratual Unimed Lavras."""

from dataclasses import dataclass, replace
from functools import partial

from ._cnab240 import _InvalidField
from ._cnab240_boleto import _conventional_boleto
from ._cnab240_supplier import (
    _ACBR_CONCESSION_COMPATIBILITY_PROFILE, _AcbrConcessionCompatibilityOptions, _concession_segment,
    _resolve_acbr_concession_compatibility,
)
from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import Diagnostic, GenerationResult
from .models import ConcessionPayment, PaymentRemittance


_GENERATOR = _TransferBatch042(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    boleto_segments=partial(_conventional_boleto, bank="136", j52_movement="01"),
)

_UNIMED_LAVRAS_CONCESSION_PROFILE = "unimed_lavras_2023"


def _concession_details(
    batch: _TransferBatch042, remittance: PaymentRemittance, *, profile_name: str,
    service: str, form: str, require_blank_our_number: bool,
) -> tuple[list[str], str, str, int]:
    details = []
    total = 0
    for payment in remittance.payments:
        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
        if not isinstance(payment, ConcessionPayment):
            error = _InvalidField("payments", f"O perfil {profile_name} aceita somente contas de arrecadação.")
            error.reference = reference
            raise error
        try:
            if require_blank_our_number and payment.our_number != "":
                raise _InvalidField("our_number", f"O perfil {profile_name} exige Nosso Número em branco.")
            detail, cents = _concession_segment(payment, len(details) + 1, batch.bank_code)
        except _InvalidField as error:
            error.reference = payment.payer_reference
            raise
        details.append(detail)
        total += cents
    return details, service, form, total


@dataclass(frozen=True, slots=True)
class _UnimedLavrasConcessionBatch(_TransferBatch042):
    """Envelope Unicred 103/046 exclusivo do convênio Unimed Lavras."""

    concession_service: str = "20"

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        return _concession_details(
            self, remittance, profile_name="Unimed Lavras", service=self.concession_service,
            form="11", require_blank_our_number=True,
        )


@dataclass(frozen=True, slots=True)
class _AcbrConcessionBatch(_TransferBatch042):
    """Envelope 042 do segmento O herdado pelo ACBr."""

    concession_service: str = "20"
    concession_form: str = "11"

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        return _concession_details(
            self, remittance, profile_name="Unicred de compatibilidade ACBr", service=self.concession_service,
            form=self.concession_form, require_blank_our_number=False,
        )


_UNIMED_LAVRAS_CONCESSION_GENERATORS = {
    service: _UnimedLavrasConcessionBatch(
        bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
        payment_limit=99999, batch_layout="046", batch_tail="  01" + " " * 16,
        concession_service=service,
    )
    for service in ("20", "22")
}

_ACBR_CONCESSION_GENERATOR = _AcbrConcessionBatch(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    payment_limit=99999, batch_layout="042", batch_tail=" " * 20,
)


class UnicredCooperativaPagForGenerator:
    """Gera A/B, J/J52, O Unimed Lavras ou O de compatibilidade explícita do ACBr."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
    ) -> GenerationResult:
        """Ative O somente com um perfil e parâmetros explícitos do respectivo convênio."""
        if concession_profile == _ACBR_CONCESSION_COMPATIBILITY_PROFILE:
            options = _resolve_acbr_concession_compatibility(
                concession_profile=concession_profile, concession_service=concession_service,
                concession_form=concession_form, concession_debit_indicator=concession_debit_indicator,
                default_debit_indicator="",
            )
            if isinstance(options, Diagnostic):
                return GenerationResult(errors=(options,))
            assert isinstance(options, _AcbrConcessionCompatibilityOptions)
            return replace(
                _ACBR_CONCESSION_GENERATOR,
                concession_service=options.service,
                concession_form=options.form,
            ).generate(remittance, dda=dda)
        if concession_profile is None:
            options = _resolve_acbr_concession_compatibility(
                concession_profile=concession_profile, concession_service=concession_service,
                concession_form=concession_form, concession_debit_indicator=concession_debit_indicator,
                default_debit_indicator="",
            )
            if isinstance(options, Diagnostic):
                return GenerationResult(errors=(options,))
            return _GENERATOR.generate(remittance, dda=dda)
        if concession_profile != _UNIMED_LAVRAS_CONCESSION_PROFILE:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe concession_profile como unimed_lavras_2023 ou acbr_compatibility.",
                "concession_profile",
            ),))
        if concession_form is not None:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "O perfil Unimed Lavras não usa concession_form.", "concession_form",
            ),))
        if concession_debit_indicator is not None:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "O perfil Unimed Lavras não usa concession_debit_indicator.",
                "concession_debit_indicator",
            ),))
        if concession_service not in ("20", "22"):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe concession_service como 20 ou 22.", "concession_service",
            ),))
        return _UNIMED_LAVRAS_CONCESSION_GENERATORS[concession_service].generate(remittance, dda=dda)
