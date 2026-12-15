"""Remessa Cresol CNAB 240 para pagamentos em conta e boletos."""

from functools import partial

from ._cnab240_boleto import _conventional_boleto
from ._cnab240_supplier import _SupplierBatch
from .diagnostics import GenerationResult
from .models import PaymentRemittance


class _CresolBatch(_SupplierBatch):
    def batch_fields(self, form: str) -> tuple[str, str]:
        if form == "31":
            return "040", "  "
        if form == "30":
            return "000", self.debit_indicator
        return super().batch_fields(form)


_LAYOUT = _CresolBatch(
    bank="133", name="Cresol", file_version="087", batch_version="045", debit_indicator="01", ted_form="41",
    boleto_segments=partial(_conventional_boleto, bank="133", j52_movement="00"),
)


class CresolPagForGenerator:
    """Gera um lote Cresol de pagamentos em conta (A/B) ou de boletos (J/J52)."""

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False) -> GenerationResult:
        return _LAYOUT.generate(remittance, dda=dda)
