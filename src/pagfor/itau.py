"""Remessa Itaú SISPAG do ACBr, arquivo 081 e lote de fornecedores 040."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _cents, _check_digit, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text,
)
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


def _account_fields(account: BankAccount) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    branch = _digits(account.branch_number, 5, "branch_number")
    number = _digits(account.account_number, 12, "account_number")
    branch_digit = _check_digit(account.branch_digit, "branch_digit", allow_blank=True)
    digit = _check_digit(account.account_digit, "account_digit", allow_blank=True)
    if account.branch_account_digit not in (None, " "):
        combined = _check_digit(account.branch_account_digit, "branch_account_digit")
        if digit not in (" ", combined):
            raise _InvalidField("branch_account_digit", "O DAC combinado deve coincidir com o DAC da conta.")
        digit = combined
    if bank == "341":
        if branch[0] != "0":
            raise _InvalidField("branch_number", "A agência Itaú tem até quatro dígitos.")
        if number[:6] != "000000":
            raise _InvalidField("account_number", "A conta Itaú tem até seis dígitos.")
        if branch_digit not in (" ", "0"):
            raise _InvalidField("branch_digit", "Use espaço ou zero para a agência Itaú.")
        _digits(digit, 1, "account_digit", exact=True)
    # O ACBr escreve o primeiro caractere do DAC à direita da conta somente para DAC duplo.
    first_digit = branch_digit if branch_digit not in (" ", "0") and digit not in (" ", "0") else " "
    return branch + " " + number + first_digit + digit


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    if company.bank_account.bank_code != "341":
        raise _InvalidField("bank_code", "A conta da empresa deve pertencer ao Itaú (341).")
    return _registration(company.tax_id) + " " * 20 + account + _text(company.name, 30, "name")


def _transfer_fields(payment: AccountPayment, destination: str) -> tuple[str, str, str]:
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para pagamento em conta corrente.")
    if destination == "341":
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Para crédito interno, omita a modalidade.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Para crédito interno, omita a finalidade.")
        return "01", "  ", "     "
    if payment.transfer_method == "DOC":
        purpose = _digits(payment.transfer_code, 2, "transfer_code", exact=True)
        if not ("01" <= purpose <= "13" or purpose == "99"):
            raise _InvalidField("transfer_code", "Informe uma finalidade DOC de 01 a 13 ou 99.")
        return "03", purpose, "     "
    if payment.transfer_method == "TED":
        return "41", "  ", _digits(payment.transfer_code, 5, "transfer_code", exact=True)
    raise _InvalidField("transfer_method", "Para outro banco, informe TED ou DOC.")


def _segments(payment: AccountPayment, index: int, company_tax_id: str) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    registration = _registration(beneficiary.tax_id)
    if beneficiary.tax_id == company_tax_id:
        raise _InvalidField("tax_id", "Informe uma conta de fornecedor de outra titularidade.")
    account = _account_fields(beneficiary.bank_account)
    destination = beneficiary.bank_account.bank_code
    form, doc, ted = _transfer_fields(payment, destination)
    cents = _cents(payment.amount)
    prefix = f"34100013{index:05d}"
    detail = _record(
        prefix, "A000", payment.clearing_house_code, destination, account, _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "REA", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 20, "000000", registration[1:],
        doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        prefix, "B   ", registration, " " * 30, "00000", " " * 50, "0" * 8, " " * 115,
    )
    return detail, identification, form, cents


def _build(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O ambiente de teste Itaú é selecionado no canal de transmissão.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 99999:
        raise _InvalidField("payments", "Informe um lote com 1 a 99999 pagamentos em conta.")
    company = _company_fields(remittance.company)
    header = _record(
        "34100000", " " * 6, "081", company, "BANCO ITAU S.A.".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), "0" * 14, " " * 69,
    )
    details = []
    total = 0
    batch_form = None
    for index, payment in enumerate(payments, start=1):
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payments", "O lote Itaú aceita somente pagamentos em conta.")
        try:
            a, b, form, cents = _segments(payment, index, remittance.company.tax_id)
            if batch_form is not None and form != batch_form:
                raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        details.extend((a, b))
        total += cents
        batch_form = form
    batch = _record(
        "34100011C20", batch_form, "040 ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file(
        "341", header, batch, details, total, batch_reserved="0" * 18 + " " * 181, file_reserved=" " * 211,
    )


class ItauPagForGenerator:
    """Gera um único lote de crédito em conta, TED ou DOC para fornecedores."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
