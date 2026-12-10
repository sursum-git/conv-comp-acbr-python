"""Remessa Bradesco Multipag CNAB 240, arquivo 089 e lotes 045, 040 ou 012."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _boleto_segments, _conventional_boleto
from ._cnab240_supplier import _concession_segment
from ._pix import _pix_address_kind
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, PaymentRemittance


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
    static_key = _pix_address_kind(payment.pix_key, allow_https=True) == "static"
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
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe uma tupla com pelo menos um pagamento.")
    first = payments[0]
    concession_batch = isinstance(first, ConcessionPayment)
    limit = 99999 if concession_batch else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote admite até {limit} pagamentos desta modalidade.")
    company = _company_fields(remittance.company)
    details = []
    batch_method = None
    mixed_batch = "Separe pagamentos em conta, boletos e concessionárias em lotes distintos."
    total = 0
    for payment in payments:
        reference = None
        try:
            if isinstance(payment, AccountPayment):
                reference = payment.reference
                if not isinstance(first, AccountPayment):
                    raise _InvalidField("payments", mixed_batch)
                a, b, cents, method = _segments(payment, len(details) + 1)
                records = (a, b)
                if payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
            elif isinstance(payment, BoletoPayment):
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", mixed_batch)
                records, method, cents = _bradesco_boleto(payment, len(details) + 1)
                if batch_method is not None and method != batch_method:
                    raise _InvalidField("barcode", "Separe os títulos próprios, de outros bancos e Pix em lotes distintos.")
            elif isinstance(payment, ConcessionPayment):
                reference = payment.payer_reference
                if not concession_batch:
                    raise _InvalidField("payments", mixed_batch)
                detail, cents = _concession_segment(payment, len(details) + 1, "237")
                records, method = (detail,), "11"
            else:
                raise _InvalidField("payments", "Informe um pagamento em conta, boleto ou concessionária.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        batch_method = method
        total += cents
    pix = batch_method == "47"
    account_batch = isinstance(first, AccountPayment)
    if concession_batch:
        service, layout = "22", "012"
    else:
        service, layout = "20", "045" if account_batch else "040"
    header = _record(
        "23700000", " " * 9, company, "BANCO BRADESCO S.A".ljust(30), " " * 10,
        "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "089", "01600", "PIX" if pix else "   ", " " * 66,
    )
    batch = _record(
        "23700011C", service, batch_method, layout, " ", company, " " * 70, "00000", " " * 35,
        "0" * 8, " " * 2, "01" if pix or account_batch or concession_batch else "  ", " " * 16,
    )
    return _finish_transfer_file("237", header, batch, details, total)


class BradescoPagForGenerator:
    """Gera um lote Multipag de pagamentos em conta, boletos, cobranças Pix QR ou concessionárias."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        try:
            if not isinstance(remittance, PaymentRemittance):
                raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
            return GenerationResult(content=_build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
