"""Remessa de transferência Pix por arquivo para Ailos, leiaute 046/103."""

from dataclasses import replace
from datetime import datetime

from ._cnab240 import (
    _InvalidField, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _require_batch_remittances, _text,
)
from ._pix import _INTERNATIONAL_STATIC_KEY, _transfer_b_fields, _transfer_txid_message_fields
from .models import BankAccount, Beneficiary, Company, PaymentRemittance, PixTransferPayment


def _company(company: Company) -> tuple[str, str]:
    if not isinstance(company, Company) or not isinstance(company.bank_account, BankAccount):
        raise _InvalidField("company", "Informe a empresa e sua conta Ailos.")
    account = company.bank_account
    if account.bank_code != "085":
        raise _InvalidField("bank_code", "Informe uma conta de origem Ailos 085.")
    if account.account_type not in (None, "01") or account.payment_account_number is not None:
        raise _InvalidField("account_type", "Informe uma conta corrente para a origem Ailos.")
    combined = account.branch_account_digit if account.branch_account_digit not in (None, "", " ") else None
    account_fields = _account(account, combined, allow_blank_branch_digit=True)
    agreement = " " * 20 if company.agreement_code == "" else _identifier(company.agreement_code, 20, "agreement_code")
    registration = _registration(company.tax_id)
    name = _text(company.name, 30, "name")
    return registration + agreement + account_fields + name, registration + " " * 20 + account_fields + name


def _segments(payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], int]:
    if not isinstance(payment.beneficiary, Beneficiary) or not isinstance(payment.beneficiary.bank_account, BankAccount):
        raise _InvalidField("beneficiary", "Informe o favorecido com os dados bancários.")
    if payment.message != "":
        raise _InvalidField("message", "O quadro Ailos reserva a mensagem em branco.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "O quadro Ailos reserva o ISPB em branco; confirme o leiaute do convênio.")
    account = payment.beneficiary.bank_account
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    if not bank.strip("0"):
        raise _InvalidField("bank_code", "Informe o banco do favorecido.")
    if account.branch_digit not in (None, "", " "):
        raise _InvalidField("branch_digit", "O quadro Ailos reserva o dígito da agência em branco.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "Informe o número da conta nos campos bancários usuais.")
    branch = _digits(account.branch_number, 5, "branch_number")
    number = _digits(account.account_number, 12, "account_number")
    if not branch.strip("0") or not number.strip("0"):
        raise _InvalidField("bank_account", "Informe agência e conta identificáveis.")
    combined = account.branch_account_digit if account.branch_account_digit not in (None, "", " ") else None
    account_fields = _account(replace(account, branch_digit=" "), combined, allow_blank_branch_digit=True)
    registration = _registration(payment.beneficiary.tax_id)
    if payment.pix_key is None:
        if account.account_type not in ("01", "02", "03"):
            raise _InvalidField("account_type", "Informe o tipo de conta 01, 02 ou 03.")
        txid = _transfer_txid_message_fields(payment, txid_width=35, message_width=60, allow_txid=True)
        b_fields = "B05 " + registration + txid + account.account_type + " " * 97
    else:
        if account.account_type is not None:
            raise _InvalidField("account_type", "O quadro Ailos não representa o tipo de conta na iniciação por chave.")
        b_fields = _transfer_b_fields(payment, registration, static_keys=_INTERNATIONAL_STATIC_KEY,
                                      reserved_width=35, message_width=60, key_width=99,
                                      allow_txid=True, document_in_registration_only=True)
    cents = _cents(payment.amount)
    detail = _record(
        "08500013", f"{sequence:05d}", "A000009", bank, account_fields,
        _text(payment.beneficiary.name, 30, "beneficiary.name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, _date_field(payment.payment_date, "payment_date"),
        "0" * 15, " " * 52, "0", " " * 10,
    )
    complement = _record("08500013", f"{sequence + 1:05d}", b_fields, " " * 14)
    return (detail, complement), cents


def build_pix(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute Ailos não identifica ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    if not isinstance(remittance.payments, tuple) or not 1 <= len(remittance.payments) <= 49999:
        raise _InvalidField("payments", "Informe de 1 a 49999 transferências Pix.")
    file_company, batch_company = _company(remittance.company)
    generated = remittance.generated_at
    header = _record("08500000", " " * 9, file_company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
                     _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
                     f"{remittance.sequence:06d}", "04601600", " " * 69)
    batch = _record("08500011C2045103 ", batch_company, " " * 70, "00000", " " * 35,
                    "0" * 8, " " * 20)
    details = []
    total = 0
    for payment in remittance.payments:
        if not isinstance(payment, PixTransferPayment):
            raise _InvalidField("payments", "Envie somente transferências Pix no lote Ailos.")
        try:
            records, cents = _segments(payment, len(details) + 1)
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        details.extend(records)
        total += cents
    return _finish_transfer_file("085", header, batch, details, total,
                                 batch_reserved="0" * 18 + " " * 181)


def build_pix_batches(remittances: tuple[PaymentRemittance, ...]) -> bytes:
    remittances = _require_batch_remittances(remittances)
    files = [build_pix(remittance).decode("ascii").splitlines() for remittance in remittances]
    if any(rows[0] != files[0][0] for rows in files[1:]):
        raise _InvalidField("remittances", "Os lotes Pix devem compartilhar o cabeçalho.")
    return _assemble_batches("085", files[0][0], [rows[1:-1] for rows in files], "0" * 6 + " " * 205)
