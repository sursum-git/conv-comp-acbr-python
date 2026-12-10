"""Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

from ._cnab240_supplier import _SupplierBatch
from .diagnostics import GenerationResult
from .models import PaymentRemittance


_LAYOUT = _SupplierBatch(
    bank="077", name="Banco Inter", file_version="103", batch_version="000", debit_indicator="  ",
    ted_form="03", ted_chambers=("000", "018"), allow_boleto=True, allow_empty_agreement=True,
    allow_concession=True,
)


class InterPagForGenerator:
    """Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _LAYOUT.generate(remittance)
