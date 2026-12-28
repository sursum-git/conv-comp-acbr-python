from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, Company, ItauAccountSegmentBPayment,
    ItauInvoice, ItauInvoicePayment, ItauPagForGenerator, PaymentRemittance, PostalAddress,
)


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("341", "1234", " ", "78901", "5"), "")
    beneficiary = Beneficiary("Jose", "01234567890", BankAccount("341", "4321", " ", "112233", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("150.09"), "nf-32", "000")
    return PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), (payment,))


@pytest.fixture
def address():
    return PostalAddress("Rua Principal", "12", "Sao Paulo", "01001000", "SP", "Sala 2", "Centro")


def test_account_segment_b_serializes_address_email_notice_and_totals(remittance, address):
    payment = remittance.payments[0]
    wrapped = ItauAccountSegmentBPayment(payment, address, "financeiro@exemplo.com", "3")
    result = ItauPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert a[13] == "A" and a[229] == "3"
    assert b[8:14] == "00001B" and b[17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert b[32:62] == "RUA PRINCIPAL".ljust(30)
    assert b[62:67] == "00012" and b[117:127] == "01001000SP"
    assert b[127:227] == "financeiro@exemplo.com".ljust(100)
    assert subtotal[17:41] == "000004" + f"{15009:018d}"
    assert trailer[17:29] == "000001000006"


def test_account_segment_b_preserves_invoice_c_and_logical_sequence(remittance, address):
    payment = remittance.payments[0]
    invoice = ItauInvoice("fatura", date(2026, 12, 18), Decimal("150.09"))
    wrapped = ItauAccountSegmentBPayment(ItauInvoicePayment(payment, (invoice,)), address)
    second = replace(payment, reference="nf-33", amount=Decimal("1"))
    result = ItauPagForGenerator().generate(replace(remittance, payments=(wrapped, second)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [(row[8:13], row[13]) for row in rows[2:-2]] == [
        ("00001", "A"), ("00001", "B"), ("00001", "C"), ("00002", "A"), ("00002", "B")]
    assert rows[-2][17:23] == "000007"
    assert rows[-2][23:41] == f"{15109:018d}"


@pytest.mark.parametrize("notice", ["1", "8", "", None])
def test_invalid_notice_is_diagnostic_and_atomic(remittance, address, notice):
    wrapped = ItauAccountSegmentBPayment(remittance.payments[0], address, notice=notice)
    result = ItauPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert result.errors[0].field == "notice"
    assert result.errors[0].reference == "nf-32"


def test_rejects_after_payment_notice_for_savings(remittance, address):
    payment = remittance.payments[0]
    savings = replace(payment.beneficiary.bank_account, account_type="03")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=savings))
    result = ItauPagForGenerator().generate(replace(remittance, payments=(ItauAccountSegmentBPayment(payment, address, notice="5"),)))
    assert result.content is None
    assert result.errors[0].field == "notice"


def test_account_segment_b_supports_multi_batch_and_plain_unchanged(remittance, address):
    generator = ItauPagForGenerator()
    plain = generator.generate(remittance)
    wrapped = replace(remittance, payments=(ItauAccountSegmentBPayment(remittance.payments[0], address),))
    multi = generator.generate_batches((remittance, wrapped))
    assert not plain.errors and not multi.errors
    single_rows, multi_rows = plain.content.splitlines(), multi.content.splitlines()
    assert multi_rows[1:5] == single_rows[1:5]
    assert multi_rows[6][3:7] == b"0002"
