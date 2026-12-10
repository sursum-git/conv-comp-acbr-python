"""Remessa Banrisul CNAB 240, versões 107 de arquivo e 107 de lote."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _boleto_segments
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, PaymentRemittance


_BANK = "041"


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
    if account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem Banrisul (041).")
    if account.branch_digit != "0":
        raise _InvalidField("branch_digit", "Informe zero para o DV da agência da empresa no Banrisul.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado da conta da empresa deve ficar em branco.")
    return "".join((
        _registration(company.tax_id), _digits(company.agreement_code, 6, "agreement_code"), " " * 14,
        _account(account, None), _text(company.name, 30, "name"),
    ))


def _segments(payment: AccountPayment, sequence: int) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, _BANK)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    cents = _cents(payment.amount)
    if payment.transfer_method == "DOC" and cents >= 500000:
        raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
    if account.branch_account_digit not in (None, " ", "0"):
        raise _InvalidField("branch_account_digit", "Informe zero ou branco para o DV combinado do favorecido.")
    combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
    detail = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", payment.clearing_house_code, destination,
        _account(account, combined_digit, allow_blank_branch_digit=True), _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 83, " " * 15, "0", " " * 14,
    )
    return detail, identification, form, cents


def _zero_padded_reference(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.isascii() or (value and not value.isprintable()):
        raise _InvalidField(field, "Informe um identificador ASCII imprimível.")
    value = value.strip(" ")
    if len(value) > width:
        raise _InvalidField(field, f"Informe um identificador de até {width} posições.")
    return value.rjust(width, "0")


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is not None or payment.pix_txid is not None:
        field = "pix_key" if payment.pix_key is not None else "pix_txid"
        raise _InvalidField(field, "O J52 convencional Banrisul não aceita dados PIX.")
    records, cents = _boleto_segments(
        payment, sequence, _BANK, payer_reference_formatter=_zero_padded_reference,
        our_number_formatter=_zero_padded_reference, j52_movement="01",
        j52_sacador_avalista=payment.sacador_avalista,
    )
    if payment.barcode[3] != "9":
        raise _InvalidField("barcode", "Informe um código de barras de boleto em reais.")
    form = "30" if payment.barcode.startswith(_BANK) else "31"
    return records, form, cents


def _build(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute Banrisul não identifica o ambiente de teste.")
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
        _BANK, "00000", " " * 9, company, "BANRISUL".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "10701600", " " * 69,
    )
    details = []
    batch_form = None
    total = 0
    first = payments[0]
    for payment in payments:
        reference = None
        try:
            sequence = len(details) + 1
            if isinstance(payment, BoletoPayment):
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", "Separe boletos e pagamentos em conta em lotes distintos.")
                records, form, cents = _boleto(payment, sequence)
                if batch_form is not None and form != batch_form:
                    raise _InvalidField("barcode", "Separe boletos próprios e de outros bancos em lotes distintos.")
            elif isinstance(payment, AccountPayment):
                reference = payment.reference
                if not isinstance(first, AccountPayment):
                    raise _InvalidField("payments", "Separe boletos e pagamentos em conta em lotes distintos.")
                a, b, form, cents = _segments(payment, sequence)
                records = (a, b)
                if payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
            else:
                raise _InvalidField("payments", "O lote Banrisul aceita pagamentos em conta e boletos.")
        except _InvalidField as error:
            error.reference = reference
            raise
        batch_form = form
        details.extend(records)
        total += cents
    batch = _record(
        _BANK, "00011C20", batch_form, "107 ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


class BanrisulPagForGenerator:
    """Gera um lote Banrisul de pagamentos em conta ou boletos de fornecedores."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
