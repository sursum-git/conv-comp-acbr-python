"""Remessa Safra CNAB 240, versões de arquivo 103 e lote 000."""

from dataclasses import replace

from ._cnab240 import _digits
from ._cnab240_supplier import _SupplierBatch, _account_fields
from .diagnostics import GenerationResult
from .models import AccountPayment, BankAccount, PaymentRemittance


class _SafraBatch(_SupplierBatch):
    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        kind = _digits(account.account_type, 6, "account_type")
        number = _digits(account.account_number, 6, "account_number")
        return _account_fields(replace(account, account_number=kind + number))

    @staticmethod
    def segment_b_tail(payment: AccountPayment, form: str) -> str:
        if form == "03":
            ispb = " " * 8
        elif payment.ispb is None:
            ispb = "0" * 8
        else:
            ispb = _digits(payment.ispb, 8, "ispb")
        return " " + "000000" + ispb


_LAYOUT = _SafraBatch(
    bank="422", name="Banco Safra S.A", file_version="103", batch_version="000", debit_indicator="  ", ted_form="03",
)


class SafraPagForGenerator:
    """Gera um lote Safra de pagamentos a fornecedores em conta."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _LAYOUT.generate(remittance)
