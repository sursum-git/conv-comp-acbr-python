"""Remessa Banco do Brasil CNAB 240, versão 003, para pagamento em conta."""

from datetime import date, datetime
from decimal import Decimal
from unicodedata import combining, normalize

from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


class _InvalidField(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.reference: str | None = None


class _InvalidRecordWidth(ValueError):
    """O registro gerado não possui a largura exigida pelo CNAB 240."""


def _text(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _InvalidField(field, "Texto obrigatório ausente.")
    decomposed = normalize("NFD", value.upper())
    text = "".join(char for char in decomposed if not combining(char))
    if not text.strip() or not text.isascii() or not text.isprintable() or len(text) > width:
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return text.ljust(width)


def _digits(value: str | None, width: int, field: str, *, exact: bool = False) -> str:
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        raise _InvalidField(field, "Informe somente dígitos de 0 a 9.")
    if len(value) > width or (exact and len(value) != width):
        raise _InvalidField(field, f"Tamanho incompatível com campo numérico de {width} posições.")
    return value.zfill(width)


def _tax_id(value: str) -> str:
    padded = _digits(value, 14, "tax_id")
    if len(value) not in (11, 14):
        raise _InvalidField("tax_id", "Informe os 11 dígitos do CPF ou os 14 dígitos do CNPJ.")
    return padded


def _check_digit(value: str, field: str) -> str:
    if not isinstance(value, str) or len(value) != 1 or not value.isascii() or not value.isalnum():
        raise _InvalidField(field, "Informe um dígito verificador alfanumérico.")
    return value.upper()


def _cents(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 < value < 10**13:
        raise _InvalidField("amount", "Informe um Decimal positivo de até 13 posições inteiras.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField("amount", "O valor deve ser expresso em centavos inteiros.")
    return int(fixed.replace(".", ""))


def _record(*fields: str) -> str:
    line = "".join(fields)
    if len(line) != 240:
        raise _InvalidRecordWidth(f"Registro CNAB com {len(line)} posições. Esperadas 240.")
    return line


def _account(account: BankAccount, combined_digit: str | None) -> str:
    return "".join((
        _digits(account.branch_number, 5, "branch_number"),
        _check_digit(account.branch_digit, "branch_digit"),
        _digits(account.account_number, 12, "account_number"),
        _check_digit(account.account_digit, "account_digit"),
        " " if combined_digit is None else _check_digit(combined_digit, "branch_account_digit"),
    ))


def _company_fields(remittance: PaymentRemittance) -> str:
    company = remittance.company
    if not isinstance(company, Company):
        raise _InvalidField("company", "Empresa obrigatória.")
    if not isinstance(company.bank_account, BankAccount):
        raise _InvalidField("bank_account", "Conta da empresa obrigatória.")
    if company.bank_account.bank_code != "001":
        raise _InvalidField("bank_code", "A conta de origem deve pertencer ao Banco do Brasil (001).")
    tax_id = _tax_id(company.tax_id)
    return "".join((
        "2" if len(company.tax_id) == 14 else "1", tax_id,
        _digits(company.agreement_code, 9, "agreement_code"), "0126", " " * 5,
        "TS" if remittance.test_mode else "  ",
        _account(company.bank_account, "0"), _text(company.name, 30, "name"),
    ))


def _transfer(payment: AccountPayment, destination: str) -> tuple[str, str, str]:
    if destination == "001":
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Crédito interno não admite modalidade TED/DOC.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Crédito interno não admite finalidade TED/DOC.")
        return "01", "  ", "     "
    if payment.transfer_method == "DOC":
        if payment.clearing_house_code != "700":
            raise _InvalidField("clearing_house_code", "Informe a câmara 700 para DOC.")
        return "03", _digits(payment.transfer_code, 2, "transfer_code", exact=True), "     "
    if payment.transfer_method == "TED":
        if payment.clearing_house_code != "018":
            raise _InvalidField("clearing_house_code", "Informe a câmara 018 para TED.")
        return "03", "  ", _digits(payment.transfer_code, 5, "transfer_code", exact=True)
    raise _InvalidField("transfer_method", "Para outro banco, informe TED ou DOC.")


def _segment(payment: AccountPayment, index: int) -> tuple[str, int, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Favorecido obrigatório.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta do favorecido obrigatória.")
    _tax_id(beneficiary.tax_id)
    if not isinstance(payment.payment_date, date):
        raise _InvalidField("payment_date", "Data de pagamento obrigatória.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    if destination == "001" and account.branch_account_digit is not None:
        raise _InvalidField("branch_account_digit", "Omitir o DV combinado para favorecido do Banco do Brasil.")
    method, doc, ted = _transfer(payment, destination)
    cents = _cents(payment.amount)
    clearing_house = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    line = _record(
        "00100013", f"{index:05d}", "A000", clearing_house,
        destination, _account(account, account.branch_account_digit),
        _text(beneficiary.name, 30, "name"), _text(payment.reference, 20, "reference"),
        _date_field(payment.payment_date), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted,
        " " * 5, "0" * 11,
    )
    return line, cents, method


def _date_field(value: date) -> str:
    return f"{value.day:02d}{value.month:02d}{value.year:04d}"


def _build(remittance: PaymentRemittance) -> bytes:
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    if not isinstance(remittance.test_mode, bool):
        raise _InvalidField("test_mode", "O modo de teste deve ser booleano.")
    if not isinstance(remittance.payments, tuple) or not 1 <= len(remittance.payments) <= 99999:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 99999 pagamentos.")
    company_fields = _company_fields(remittance)
    header = _record(
        "00100000", " " * 9, company_fields, "BANCO DO BRASIL".ljust(30),
        " " * 10, "1", _date_field(remittance.generated_at), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "003", "0" * 5, " " * 54, "0" * 15,
    )
    details = []
    total = 0
    batch_method = ""
    for index, payment in enumerate(remittance.payments, start=1):
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payments", f"Pagamento {index} ausente ou inválido.")
        try:
            detail, cents, method = _segment(payment, index)
            if batch_method and method != batch_method:
                raise _InvalidField("transfer_method", "Crédito interno e TED/DOC exigem lotes distintos.")
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        batch_method = method
        details.append(detail)
        total += cents
    if total >= 10**18:
        raise _InvalidField("total", "Total do lote excede 18 posições em centavos.")
    count = len(details)
    batch_header = _record(
        "00100011C20", batch_method, "003 ", company_fields,
        " " * 70, "0" * 5, " " * 35, "0" * 8, " " * 10, "0" * 10,
    )
    batch_trailer = _record(
        "00100015", " " * 9, f"{count + 2:06d}", f"{total:018d}",
        "0" * 24, " " * 165, "0" * 10,
    )
    trailer = _record(
        "00199999", " " * 9, "000001", f"{count + 4:06d}", "000000", " " * 205,
    )
    return "\r\n".join((header, batch_header, *details, batch_trailer, trailer, "")).encode("ascii")


def generate(remittance: PaymentRemittance | None) -> GenerationResult:
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
        return GenerationResult(content=_build(remittance))
    except _InvalidField as error:
        return GenerationResult(errors=(
            Diagnostic("invalid_field", str(error), error.field, error.reference),
        ))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
