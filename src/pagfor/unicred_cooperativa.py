"""Remessa Unicred Cooperativa CNAB 240 e perfis explícitos de compatibilidade."""

from dataclasses import dataclass, replace
from functools import partial

from ._cnab240 import (
    _InvalidField, _account, _cents, _digits, _record, _registration, _registration_alphanumeric,
    _require_account_representation, _tax_id_alphanumeric,
)
from ._cnab240_unit_batches import _generate_unit_batches
from ._cnab240_boleto import _conventional_boleto
from ._cnab240_federal_tax import (
    _acbr_tax_batch_details, _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_supplier import (
    _ACBR_CONCESSION_COMPATIBILITY_PROFILE, _AcbrConcessionCompatibilityOptions, _concession_segment,
    _resolve_acbr_concession_compatibility,
)
from ._cnab240_transfer_042 import _TransferBatch042
from .diagnostics import Diagnostic, GenerationResult
from ._pix import _SISPAG_STATIC_KEY, _transfer_b_fields, _transfer_txid_message_fields
from .models import (
    AccountPayment, BankAccount, Beneficiary, Company, ConcessionPayment, IdentifiedParty, PaymentRemittance, PixTransferPayment,
)


class _UnicredBatch(_TransferBatch042):
    def _registration_field(self, tax_id: str) -> str:
        return _registration_alphanumeric(tax_id)

    def _company_fields(self, company: Company) -> str:
        fields = super()._company_fields(company)
        _require_account_representation(company.bank_account, allowed_types=(None, "01"))
        return fields


class _UnicredTransferBatch(_UnicredBatch):
    def _segments(self, payment: AccountPayment, sequence: int, company_tax_id: str) -> tuple[str, str, str, int]:
        if isinstance(payment.beneficiary, Beneficiary) and isinstance(payment.beneficiary.bank_account, BankAccount):
            _require_account_representation(payment.beneficiary.bank_account, allowed_types=(None, "01"))
        return super()._segments(payment, sequence, company_tax_id)


_GENERATOR = _UnicredTransferBatch(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    boleto_segments=partial(_conventional_boleto, bank="136", j52_movement="01", tax_id_formatter=_tax_id_alphanumeric), acbr_supplier_segment_c=True,
)

_UNIMED_LAVRAS_CONCESSION_PROFILE = "unimed_lavras_2023"
_ACBR_PIX_COMPATIBILITY_PROFILE = "acbr_compatibility"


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


def _pix_destination(account: BankAccount) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    _require_account_representation(account, allowed_types=(None,))
    combined = None if account.branch_account_digit == " " else account.branch_account_digit
    return _digits(account.bank_code, 3, "bank_code", exact=True) + _account(
        account, combined, allow_blank_branch_digit=True,
    )


def _pix_ispb(value: str | None) -> str:
    if value is None:
        return " " * 8
    ispb = _digits(value, 8, "ispb", exact=True)
    return " " * 8 if ispb == "00000000" else ispb


def _acbr_pix_segments(
    batch: _TransferBatch042, payment: PixTransferPayment, sequence: int,
) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if payment.pix_key is None:
        if not isinstance(beneficiary, Beneficiary):
            raise _InvalidField("beneficiary", "Informe um favorecido com conta bancária para o Pix por dados bancários.")
        registration = batch._registration_field(beneficiary.tax_id)
        destination = _pix_destination(beneficiary.bank_account)
        fields = "B05 " + registration + _transfer_txid_message_fields(
            payment, txid_width=30, message_width=65, allow_txid=True,
        ) + " " * 99
    else:
        if not isinstance(beneficiary, (IdentifiedParty, Beneficiary)):
            raise _InvalidField("beneficiary", "Informe o favorecido da chave Pix.")
        registration = batch._registration_field(beneficiary.tax_id)
        destination = "0" * 8 + " " + "0" * 13 + " "
        if isinstance(beneficiary, Beneficiary):
            destination = _pix_destination(beneficiary.bank_account)
        fields = _transfer_b_fields(
            payment, registration, static_keys=_SISPAG_STATIC_KEY, reserved_width=30,
            message_width=65, key_width=99, allow_txid=True, allow_ispb=True,
        )
    cents = _cents(payment.amount)
    a = batch._segment_a(payment, sequence, cents, "009", destination, " " * 7)
    b = _record(batch.bank_code, "00013", f"{sequence + 1:05d}", fields, " " * 6, _pix_ispb(payment.ispb))
    return a, b, "45", cents


@dataclass(frozen=True, slots=True)
class _UnimedLavrasConcessionBatch(_UnicredBatch):
    """Envelope Unicred 103/046 exclusivo do convênio Unimed Lavras."""

    concession_service: str = "20"

    def _registration_field(self, tax_id: str) -> str:
        # O contrato 046 tem especificação própria, anterior ao perfil ACBr 042.
        return _registration(tax_id)

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        return _concession_details(
            self, remittance, profile_name="Unimed Lavras", service=self.concession_service,
            form="11", require_blank_our_number=True,
        )


@dataclass(frozen=True, slots=True)
class _AcbrConcessionBatch(_UnicredBatch):
    """Envelope 042 do segmento O herdado pelo ACBr."""

    concession_service: str = "20"
    concession_form: str = "11"

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        return _concession_details(
            self, remittance, profile_name="Unicred de compatibilidade ACBr", service=self.concession_service,
            form=self.concession_form, require_blank_our_number=False,
        )


@dataclass(frozen=True, slots=True)
class _AcbrPixBatch(_UnicredBatch):
    """Envelope 042 da transferência Pix herdado pelo ACBr."""

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        for payment in remittance.payments:
            reference = getattr(payment, "reference", None)
            if not isinstance(payment, PixTransferPayment):
                error = _InvalidField("payments", "O perfil Pix de compatibilidade ACBr aceita somente transferências Pix.")
                error.reference = reference
                raise error
        return _TransferBatch042._batch_details(self, remittance, dda)


@dataclass(frozen=True, slots=True)
class _AcbrTaxBatch(_UnicredBatch):
    """Envelope 042 dos segmentos N de compatibilidade herdados pelo ACBr."""

    def _build(self, remittance: PaymentRemittance | None, dda: bool) -> bytes:
        if dda:
            raise _InvalidField("dda", "O perfil tributário de compatibilidade ACBr não usa DDA.")
        return _TransferBatch042._build(self, remittance, dda)

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        payments = _require_acbr_tax_payments(
            remittance.payments, mixed_message="Separe os tributos de compatibilidade ACBr em um lote próprio.",
        )
        details, form, total = _acbr_tax_batch_details(
            payments, self.bank_code,
            mixed_message="Informe um único tipo de tributo por lote Unicred Cooperativa.",
        )
        return details, "22", form, total


@dataclass(frozen=True, slots=True)
class _AcbrDarjBatch(_UnicredBatch):
    """Envelope 042 do segmento N8 herdado pelo ACBr."""

    def _build(self, remittance: PaymentRemittance | None, dda: bool) -> bytes:
        if dda:
            raise _InvalidField("dda", "O perfil DARJ de compatibilidade ACBr não usa DDA.")
        return _TransferBatch042._build(self, remittance, dda)

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        payments = _require_acbr_darj_payments(
            remittance.payments, mixed_message="Informe DARJ exclusivamente no lote Unicred Cooperativa.",
            limit=self.payment_limit,
        )
        details, form, total = _acbr_darj_batch_details(
            payments, self.bank_code, mixed_message="Informe DARJ exclusivamente no lote Unicred Cooperativa.",
        )
        return details, "22", form, total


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

_ACBR_PIX_GENERATOR = _AcbrPixBatch(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    pix_segments=_acbr_pix_segments,
)

_ACBR_TAX_GENERATOR = _AcbrTaxBatch(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    payment_limit=99999,
)

_ACBR_DARJ_GENERATOR = _AcbrDarjBatch(
    bank_code="136", bank_name="Unicred Cooperativa", file_layout="103", reject_same_holder_ted=True,
    payment_limit=99999, batch_layout="042", batch_tail=" " * 20,
)


class UnicredCooperativaPagForGenerator:
    """Gera A/B, J/J52, O, N8 DARJ e Pix de perfis explícitos do ACBr."""

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        batch_options: tuple[dict[str, object], ...] | None = None,
    ) -> GenerationResult:
        """Reúne lotes Unicred validados individualmente em um arquivo."""
        return _generate_unit_batches(
            remittances, batch_options, generate=self.generate, bank="136", name="Unicred",
            allowed=frozenset({
                "dda", "concession_profile", "concession_service", "concession_form",
                "concession_debit_indicator", "pix_profile", "tax_profile", "darj_profile",
            }),
        )

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
        pix_profile: str | None = None, tax_profile: str | None = None, darj_profile: str | None = None,
    ) -> GenerationResult:
        """Ative O, Pix ou DARJ somente com o perfil explícito do respectivo convênio."""
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if tax:
            if darj or pix_profile is not None or any(value is not None for value in (
                concession_profile, concession_service, concession_form, concession_debit_indicator,
            )):
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Não combine tax_profile com Pix, DARJ ou opções de arrecadação.", "tax_profile",
                ),))
            return _ACBR_TAX_GENERATOR.generate(remittance, dda=dda)
        if darj:
            if pix_profile is not None or any(value is not None for value in (
                concession_profile, concession_service, concession_form, concession_debit_indicator,
            )):
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Não combine darj_profile com Pix ou opções de arrecadação.", "darj_profile",
                ),))
            return _ACBR_DARJ_GENERATOR.generate(remittance, dda=dda)
        if pix_profile is not None:
            if pix_profile != _ACBR_PIX_COMPATIBILITY_PROFILE:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Informe pix_profile como acbr_compatibility.", "pix_profile",
                ),))
            if any(value is not None for value in (
                concession_profile, concession_service, concession_form, concession_debit_indicator,
            )):
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Não combine pix_profile com opções de arrecadação.", "concession_profile",
                ),))
            return _ACBR_PIX_GENERATOR.generate(remittance, dda=dda)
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
