"""Remessa Bradesco Multipag CNAB 240, arquivo 089 e lotes 045 ou 040."""

from datetime import datetime
import re

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _boleto_segments, _conventional_boleto
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, PaymentRemittance


_DNS_LABEL = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
# Formatos das chaves DICT usadas no QR estático (CPF, CNPJ, telefone, EVP e e-mail).
_STATIC_KEY = re.compile(
    r"[0-9]{11}|[A-Z0-9]{12}[0-9]{2}|\+[1-9][0-9]{1,14}|"
    r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}|"
    rf"[a-zA-Z0-9.!#$'*+/=?^_`{{|}}~-]+@{_DNS_LABEL}(?:\.{_DNS_LABEL})*"
)
# A location do BR Code contém o domínio do PSP e o caminho da cobrança.
_DNS_TLD = rf"(?=[0-9-]*[a-zA-Z]){_DNS_LABEL}"
_URL_SEGMENT = r"(?:[a-zA-Z0-9._~!$&'()*+,;=:@-]|%[a-fA-F0-9]{2})+"
_DYNAMIC_LOCATION = re.compile(rf"(?i:https://)?(?:{_DNS_LABEL}\.)+{_DNS_TLD}(?:/{_URL_SEGMENT})+")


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


def _our_number(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _bradesco_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(
            payment, sequence, "237", payer_reference_formatter=_text,
            our_number_formatter=_our_number, j52_movement="00",
        )
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "A identificação do sacador ocupa o mesmo campo da chave Pix.")
    # O G102 permite omitir o TXID do QR estático. O QR dinâmico contém a URL da cobrança.
    key = payment.pix_key
    static_key = isinstance(key, str) and _STATIC_KEY.fullmatch(key) is not None
    if not static_key and (not isinstance(key, str) or not _DYNAMIC_LOCATION.fullmatch(key)):
        raise _InvalidField("pix_key", "Informe uma chave Pix ou o endereço da cobrança com domínio e caminho.")
    records, cents = _boleto_segments(
        payment, sequence, "237", our_number_formatter=_our_number, optional_txid=static_key,
    )
    return records, "47", cents


def _build(remittance: PaymentRemittance) -> bytes:
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 49999:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 49999 pagamentos.")
    company = _company_fields(remittance.company)
    details = []
    batch_method = None
    first = payments[0]
    total = 0
    for payment in payments:
        reference = None
        try:
            if isinstance(payment, AccountPayment):
                reference = payment.reference
                if not isinstance(first, AccountPayment):
                    raise _InvalidField("payments", "Separe pagamentos em conta e boletos em lotes distintos.")
                a, b, cents, method = _segments(payment, len(details) + 1)
                records = (a, b)
                if payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
            elif isinstance(payment, BoletoPayment):
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", "Separe pagamentos em conta e boletos em lotes distintos.")
                records, method, cents = _bradesco_boleto(payment, len(details) + 1)
                if batch_method is not None and method != batch_method:
                    raise _InvalidField("barcode", "Separe os títulos próprios, de outros bancos e Pix em lotes distintos.")
            else:
                raise _InvalidField("payments", "Informe um pagamento em conta ou boleto.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        batch_method = method
        total += cents
    pix = batch_method == "47"
    account_batch = isinstance(first, AccountPayment)
    header = _record(
        "23700000", " " * 9, company, "BANCO BRADESCO S.A".ljust(30), " " * 10,
        "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "089", "01600", "PIX" if pix else "   ", " " * 66,
    )
    batch = _record(
        "23700011C20", batch_method, "045 " if account_batch else "040 ", company, " " * 70, "00000", " " * 35,
        "0" * 8, " " * 2, "01" if pix or account_batch else "  ", " " * 16,
    )
    return _finish_transfer_file("237", header, batch, details, total)


class BradescoPagForGenerator:
    """Gera um lote Multipag de pagamentos em conta, boletos ou cobranças Pix QR."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            if not isinstance(remittance, PaymentRemittance):
                raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
