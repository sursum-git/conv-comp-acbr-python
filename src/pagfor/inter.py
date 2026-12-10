"""Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

from ._cnab240_boleto import _boleto_segments
from ._cnab240_supplier import _SupplierBatch
from .diagnostics import GenerationResult
from .models import BoletoPayment, PaymentRemittance


def _inter_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    records, cents = _boleto_segments(payment, sequence, "077", additional_pix_j52=True, optional_txid=True)
    form = "30" if payment.barcode.startswith("077") else "31"
    return records, "47" if payment.pix_key is not None else form, cents


_LAYOUT = _SupplierBatch(
    bank="077", name="Banco Inter", file_version="103", batch_version="000", debit_indicator="  ",
    ted_form="03", ted_chambers=("000", "018"), boleto_segments=_inter_boleto, allow_empty_agreement=True,
    allow_concession=True, pix_detail_count=3,
)


class InterPagForGenerator:
    """Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _LAYOUT.generate(remittance)
