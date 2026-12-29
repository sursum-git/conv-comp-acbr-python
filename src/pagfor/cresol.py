"""Remessa Cresol CNAB 240 para pagamentos em conta e boletos."""

from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _assemble_batches, _digits, _require_batch_remittances,
    _tax_id_alphanumeric,
)
from ._cnab240_boleto import _conventional_boleto
from ._cnab240_supplier import _SupplierBatch, _generate_acbr_supplier_compatibility
from .diagnostics import Diagnostic, GenerationResult
from .models import AcbrSupplierSegmentB, PaymentRemittance


class _CresolBatch(_SupplierBatch):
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
    acbr_supplier_segment_c=True,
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
        try:
            remittances = _require_batch_remittances(remittances)
            if batch_options is None:
                batch_options = ({},) * len(remittances)
            if not isinstance(batch_options, tuple) or len(batch_options) != len(remittances):
                raise _InvalidField("batch_options", "Informe uma opção para cada lote.")
            allowed = {
                "dda", "concession_profile", "concession_service", "concession_form",
                "concession_debit_indicator", "tax_profile", "darj_profile",
            }
            files = []
            for remittance, options in zip(remittances, batch_options):
                if not isinstance(options, dict) or any(key not in allowed for key in options):
                    raise _InvalidField("batch_options", "Informe apenas opções de lote Cresol reconhecidas.")
                result = self.generate(remittance, **options)
                if result.errors:
                    return result
                files.append(result.content.decode("ascii").splitlines())
            header, reserved = files[0][0], files[0][-1][29:]
            if any(rows[0] != header or rows[-1][29:] != reserved for rows in files[1:]):
                raise _InvalidField("remittances", "Os lotes Cresol devem usar o mesmo cabeçalho e perfil de arquivo.")
            if sum(len(rows) - 2 for rows in files) + 2 > 999999:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            return GenerationResult(content=_assemble_batches("133", header, [rows[1:-1] for rows in files], reserved))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
