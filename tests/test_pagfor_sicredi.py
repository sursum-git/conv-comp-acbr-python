from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("748", "4321", "5", "123", "8", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "ref-123456789012", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.SicrediPagForGenerator().generate(remittance)


def test_sicredi_cnab240_two_payments(remittance):
    first, = remittance.payments
    second = replace(first, reference="NF-22", amount=Decimal("0.07"),
                     beneficiary=replace(first.beneficiary, tax_id="01234567000189"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = records
    assert header[:17] == "74800000" + " " * 9
    assert batch[:17] == "74800011C2001042 "
    for line in (header, batch):
        assert line[17:52] == "212345678000195" + "0a42".ljust(20)
        assert line[52:72] == "01234 0000000005476 "
        assert line[72:102] == "COMERCIO SUL".ljust(30)
    assert header[102:] == "SICREDI".ljust(40) + "11012202609050300007808201600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "7480001300001A0000007480432150000000001238X"
    assert a[43:93] == "JOSE".ljust(30) + "ref-123456789012" + " " * 4
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "7480001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83
                      + " " * 15 + "0" + " " * 14)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   201234567000189"
    assert subtotal == "74800015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "74899999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit=None)
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account),
                   clearing_house_code=chamber, transfer_method=method, transfer_code=purpose)


@pytest.mark.parametrize("method,chamber,purpose,form,wire", [
    ("TED", "018", "00010", "41", "  00010"),
    ("DOC", "700", "07", "03", "07     "),
])
def test_sicredi_external_transfer(remittance, method, chamber, purpose, form, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "042"
    assert a[17:43] == chamber + "34104321 0000000001238 "
    assert a[217:224] == wire


def test_sicredi_invalid_second_payment_is_atomic(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, reference="X" * 17), "reference"),
        (first, replace(first, amount=Decimal("2.001")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (first, replace(first, transfer_method="PIX"), "transfer_method"),
        (first, replace(first, transfer_code="01"), "transfer_code"),
        (first, replace(first, beneficiary=replace(first.beneficiary, tax_id="12")), "tax_id"),
        (ted, replace(ted, clearing_house_code="700"), "clearing_house_code"),
        (ted, replace(ted, transfer_code="01"), "transfer_code"),
        (ted, replace(ted, transfer_method=None), "transfer_method"),
        (doc, replace(doc, transfer_code="00010"), "transfer_code"),
        (doc, replace(doc, amount=Decimal("5000.00")), "amount"),
        (first, ted, "transfer_method"),
        (ted, doc, "transfer_method"),
    ]:
        if field != "reference":
            invalid = replace(invalid, reference="p-2")
        result = generate(replace(remittance, payments=(valid, invalid)))
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_sicredi_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=1000000), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, company=replace(company, agreement_code="A"*21)), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="756"))), "bank_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, branch_account_digit="X"))), "branch_account_digit"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
