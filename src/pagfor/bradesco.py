"""Remessa Bradesco Multipag CNAB 240, arquivo 089 e lote 045."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _record, _tax_id, _text, _transfer,
)
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


def _identifier(value: str, width: int, field: str) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > width
            or not value.isascii() or not value.isprintable()):
        raise _InvalidField(field, f"Informe um identificador ASCII imprimível de até {width} posições.")
    return value.ljust(width)


def _registration(tax_id: str) -> str:
    number = _tax_id(tax_id)
    return ("1" if len(tax_id) == 11 else "2") + number


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Empresa obrigatória.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta da empresa obrigatória.")
    if account.bank_code != "237":
        raise _InvalidField("bank_code", "A conta de origem deve pertencer ao Bradesco (237).")
    return "".join((
        _registration(company.tax_id), _identifier(company.agreement_code, 20, "agreement_code"),
        _account(account, account.branch_account_digit), _text(company.name, 30, "name"),
    ))


def _segments(payment: AccountPayment, index: int) -> tuple[str, str, int, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Favorecido obrigatório.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta do favorecido obrigatória.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    method, doc, ted = _transfer(payment, destination, "237")
    if destination == "237" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    cents = _cents(payment.amount)
    detail = _record(
        "23700013", f"{index:05d}", "A000", payment.clearing_house_code, destination,
        _account(account, account.branch_account_digit), _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 40,
        doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        "23700013", f"{index + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, " " * 2,
        "0" * 8, "0" * 75, " " * 15, "0", "0" * 6, " " * 8,
    )
    return detail, identification, cents, method


def _build(remittance: PaymentRemittance) -> bytes:
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 49999:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 49999 pagamentos em conta.")
    company = _company_fields(remittance.company)
    header = _record(
        "23700000", " " * 9, company, "BANCO BRADESCO S.A".ljust(30), " " * 10,
        "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "089", "01600", " " * 69,
    )

    details = []
    total = 0
    for payment in payments:
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payments", "O lote Bradesco aceita somente pagamentos em conta.")
        try:
            detail, identification, cents, method = _segments(payment, len(details) + 1)
            if details and payment.transfer_method != payments[0].transfer_method:
                raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        details.extend((detail, identification))
        total += cents
    if total >= 10**18:
        raise _InvalidField("total", "Total do lote excede 18 posições em centavos.")
    batch = _record(
        "23700011C20", method, "045 ", company, " " * 70, "00000", " " * 35,
        "0" * 8, " " * 2, "01", " " * 16,
    )
    count = len(details)
    subtotal = _record(
        "23700015", " " * 9, f"{count + 2:06d}", f"{total:018d}", "0" * 24, " " * 175,
    )
    trailer = _record("23799999", " " * 9, "000001", f"{count + 4:06d}", "000000", " " * 205)
    return "\r\n".join((header, batch, *details, subtotal, trailer, "")).encode("ascii")


class BradescoPagForGenerator:
    """Gera um lote de transferências de uma conta Bradesco em segmentos A e B."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            if not isinstance(remittance, PaymentRemittance):
                raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
