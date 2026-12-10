"""Remessa Santander CNAB 240 para fornecedores, arquivo 060 e lote 031."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _cents, _check_digit, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


def _account_fields(account: BankAccount, *, beneficiary: bool) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado deve ficar em branco.")
    branch_digit = _check_digit(account.branch_digit, "branch_digit", allow_blank=True)
    return "".join((
        _digits(account.branch_number, 5, "branch_number"), " " if beneficiary else branch_digit,
        _digits(account.account_number, 12, "account_number"), _check_digit(account.account_digit, "account_digit"), " ",
    ))


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account, beneficiary=False)
    if company.bank_account.bank_code != "033":
        raise _InvalidField("bank_code", "Informe uma conta de origem Santander (033).")
    agreement = _digits(company.agreement_code, 20, "agreement_code", exact=True)
    if not agreement.startswith("0033"):
        raise _InvalidField("agreement_code", "Informe o convênio completo com prefixo bancário 0033.")
    return _registration(company.tax_id) + agreement + account + _text(company.name, 30, "name")


def _segments(payment: AccountPayment, sequence: int) -> tuple[str, str, int, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = _account_fields(beneficiary.bank_account, beneficiary=True)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, "033")
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    cents = _cents(payment.amount)
    detail = _record(
        "03300013", f"{sequence:05d}", "A000", payment.clearing_house_code, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        "03300013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 8, "0" * 75,
        "0000", " " * 11, "00000", " N", " " * 8,
    )
    return detail, identification, cents, form


def _build(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O processamento em teste depende do convênio Santander.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 49999:
        raise _InvalidField("payments", "Informe um lote com 1 a 49999 pagamentos em conta.")
    company = _company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    details = []
    total = 0
    for payment in payments:
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payments", "O lote Santander aceita somente pagamentos em conta.")
        try:
            a, b, cents, form = _segments(payment, len(details) + 1)
            if details and payment.transfer_method != payments[0].transfer_method:
                raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        details.extend((a, b))
        total += cents
    batch = _record(
        "03300011C20", form, "031 ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)


class SantanderPagForGenerator:
    """Gera um único lote Santander de pagamentos em conta com segmentos A e B."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
