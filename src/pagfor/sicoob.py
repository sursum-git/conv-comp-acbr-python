"""Remessa Sicoob CNAB 240 para pagamentos em conta, boletos e arrecadação."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _account_or_boleto_details, _conventional_boleto
from ._pix import _INTERNATIONAL_STATIC_KEY, _transfer_b_fields
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, PaymentRemittance,
    PixTransferPayment,
)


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


def _pix_b(payment: PixTransferPayment, account: BankAccount, sequence: int) -> str:
    for field in ("bank_code", "branch_number", "account_number"):
        if int(getattr(account, field)) == 0:
            raise _InvalidField(field, "Informe os dados bancários do favorecido.")
    _digits(account.account_digit, 1, "account_digit", exact=True)
    if account.account_type not in ("01", "02", "03"):
        raise _InvalidField("account_type", "Informe conta corrente (01), de pagamento (02) ou poupança (03).")
    registration = _registration(payment.beneficiary.tax_id)
    if not registration[1:].strip("0"):
        raise _InvalidField("tax_id", "Informe o CPF ou CNPJ do favorecido.")
    if payment.pix_key == payment.beneficiary.tax_id:
        raise _InvalidField("pix_key", "A iniciação por CPF/CNPJ no Sicoob aguarda confirmação do leiaute.")
    if payment.message != "":
        raise _InvalidField("message", "O Sicoob reserva a área de mensagem em branco no Pix.")
    fields = _transfer_b_fields(payment, registration, static_keys=_INTERNATIONAL_STATIC_KEY,
                                reserved_width=35, message_width=60, key_width=99, allow_txid=True)
    return _record(_BANK, "00013", f"{sequence:05d}", fields, "000000", " " * 8)


def _segments(payment: AccountPayment | PixTransferPayment, sequence: int) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        if isinstance(payment, PixTransferPayment):
            raise _InvalidField("bank_account", "Informe o favorecido com os dados da conta para o Pix Sicoob.")
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = _account_fields(beneficiary.bank_account, allow_blank_branch_digit=True)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    if isinstance(payment, PixTransferPayment):
        identification = _pix_b(payment, beneficiary.bank_account, sequence + 1)
        form, chamber, doc, ted = "45", "009", "  ", "00000"
        information = " " * 38 + beneficiary.bank_account.account_type
    else:
        form, doc, ted = _transfer(payment, destination, _BANK)
        chamber = payment.clearing_house_code
        if form == "01" and chamber != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
        if payment.transfer_method == "TED":
            form = "41"
        information = " " * 40
    cents = _cents(payment.amount)
    detail = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", chamber, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, information, doc, ted, " " * 5, "0", " " * 10,
    )
    if isinstance(payment, AccountPayment):
        identification = _record(
            _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
            " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 83, " " * 15, "0" * 7, " " * 8,
        )
    return detail, identification, form, cents


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    return _conventional_boleto(payment, sequence, _BANK, j52_movement="00")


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
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    limit = 99999 if isinstance(payments[0], ConcessionPayment) else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote comporta até {limit} pagamentos desta modalidade.")
    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "SICOOB".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08701600", " " * 69,
    )
    details, batch_form, total = _account_or_boleto_details(
        payments, _segments, _boleto, concession_bank=_BANK, pix_segments=_segments,
    )
    if batch_form == "11":
        service, version = "22", "012"
    else:
        service, version = "20", "040" if isinstance(payments[0], BoletoPayment) else "045"
    debit = "  " if batch_form == "31" else "01"
    batch = _record(
        _BANK, "00011C", service, batch_form, version, " ", company,
        " " * 70, "00000", " " * 35, "00000000", "  ", debit, " " * 16,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


class SicoobPagForGenerator:
    """Gera um lote Sicoob de pagamentos em conta (A/B), boletos (J/J52) ou arrecadação (O)."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
