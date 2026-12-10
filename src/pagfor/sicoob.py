"""Remessa Sicoob CNAB 240 para pagamentos em conta e boletos de fornecedores."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _account_or_boleto_details, _conventional_boleto
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, PaymentRemittance


_BANK = "756"


def _account_fields(account: BankAccount, *, allow_blank_branch_digit: bool = False) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    combined_digit = account.branch_account_digit
    return _account(
        account, None if combined_digit == " " else combined_digit,
        allow_blank_branch_digit=allow_blank_branch_digit,
    )


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    if company.bank_account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem Sicoob (756).")
    return "".join((
        _registration(company.tax_id), _digits(company.agreement_code, 20, "agreement_code"),
        account, _text(company.name, 30, "name"),
    ))


def _segments(payment: AccountPayment, sequence: int) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = _account_fields(beneficiary.bank_account, allow_blank_branch_digit=True)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, _BANK)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    if payment.transfer_method == "TED":
        form = "41"
    cents = _cents(payment.amount)
    detail = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", payment.clearing_house_code, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 83, " " * 15, "0" * 7, " " * 8,
    )
    return detail, identification, form, cents


def _payer_reference(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _our_number(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    return _conventional_boleto(
        payment, sequence, _BANK, j52_movement="00",
        payer_reference_formatter=_payer_reference, our_number_formatter=_our_number,
    )


def _build(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "Selecione o ambiente de teste no canal do Sicoob.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 49999:
        raise _InvalidField("payments", "Informe um lote com 1 a 49999 pagamentos.")
    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "SICOOB".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08701600", " " * 69,
    )
    details, batch_form, total = _account_or_boleto_details(payments, _segments, _boleto)
    version = "040" if isinstance(payments[0], BoletoPayment) else "045"
    debit = "  " if batch_form == "31" else "01"
    batch = _record(
        _BANK, "00011C20", batch_form, version, " ", company,
        " " * 70, "00000", " " * 35, "00000000", "  ", debit, " " * 16,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


class SicoobPagForGenerator:
    """Gera um lote Sicoob de pagamentos em conta (A/B) ou boletos (J/J52)."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
