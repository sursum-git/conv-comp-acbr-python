"""Remessa Cresol CNAB 240 para pagamentos em conta."""

from ._cnab240_supplier import _SupplierBatch
from .diagnostics import GenerationResult
from .models import PaymentRemittance


_LAYOUT = _SupplierBatch(
    bank="133", name="Cresol", file_version="087", batch_version="045", debit_indicator="01", ted_form="41",
)


class CresolPagForGenerator:
    """Remessa Cresol CNAB 240 para pagamentos em conta."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _LAYOUT.generate(remittance)
