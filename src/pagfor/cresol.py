"""Remessa Cresol CNAB 240 para pagamentos em conta e boletos."""

from functools import partial

from ._cnab240 import _InvalidField, _digits, _registration_alphanumeric, _require_account_representation, _tax_id_alphanumeric
from ._cnab240_unit_batches import _generate_unit_batches
from ._cnab240_boleto import _conventional_boleto
from ._cnab240_supplier import _SupplierBatch, _account_fields, _generate_acbr_supplier_compatibility
from .diagnostics import GenerationResult
from .models import AcbrSupplierSegmentB, BankAccount, PaymentRemittance


class _CresolBatch(_SupplierBatch):
    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        _require_account_representation(account, allowed_types=(None, "01"))
        return _account_fields(account)

    @staticmethod
    def acbr_supplier_segment_b_tail(
        segment: AcbrSupplierSegmentB, form: str, government_unit: str,
    ) -> str:
        if segment.ispb is not None:
            raise _InvalidField("ispb", "O segmento B Cresol não usa ISPB.")
        return _digits(segment.beneficiary_notice, 1, "beneficiary_notice", exact=True) + government_unit + " " * 8

    def batch_fields(self, form: str) -> tuple[str, str]:
        if form in ("11", "16", "17", "18", "19", "21", "22", "23", "24", "25", "26", "27", "91"):
            return "012", self.debit_indicator
        if form == "31":
            return "040", "  "
        if form in ("01", "02", "03", "10", "20", "40", "41", "43"):
            return "045", self.debit_indicator
        return "000", self.debit_indicator


_LAYOUT = _CresolBatch(
    bank="133", name="Cresol", file_version="087", batch_version="045", debit_indicator="01", ted_form="41",
    boleto_segments=partial(_conventional_boleto, bank="133", j52_movement="00", tax_id_formatter=_tax_id_alphanumeric),
    compatibility_debit_indicators=("01", "02", "03"), acbr_supplier_segment_b=True,
    acbr_supplier_segment_c=True, registration_fn=_registration_alphanumeric,
)


class CresolPagForGenerator:
    """Gera A/B e J/J52 Cresol ou O de compatibilidade explícita do ACBr."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
        tax_profile: str | None = None, darj_profile: str | None = None,
    ) -> GenerationResult:
        return _generate_acbr_supplier_compatibility(
            _LAYOUT, remittance, dda=dda, concession_profile=concession_profile,
            concession_service=concession_service, concession_form=concession_form,
            concession_debit_indicator=concession_debit_indicator, tax_profile=tax_profile, darj_profile=darj_profile,
        )

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        batch_options: tuple[dict[str, object], ...] | None = None,
    ) -> GenerationResult:
        """Reúne lotes Cresol validados individualmente em um arquivo CNAB 240."""
        return _generate_unit_batches(
            remittances, batch_options, generate=self.generate, bank="133", name="Cresol",
            allowed=frozenset({
                "dda", "concession_profile", "concession_service", "concession_form",
                "concession_debit_indicator", "tax_profile", "darj_profile",
            }),
        )
