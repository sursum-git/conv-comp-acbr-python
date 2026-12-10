from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company(
        "Comércio CE", "01234567000189", BankAccount("756", "1234", "5", "318", "9"),
        "3984",
    )
    beneficiary = Beneficiary(
        "João", "01234567890", BankAccount("756", "123", "4", "4567", "8", "X"),
    )
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "NF-a", "000")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance):
    return pagfor.SicoobPagForGenerator().generate(remittance)


def test_sicoob_file_records(remittance):
    first, = remittance.payments
    second = replace(
        first, amount=Decimal("14.99"), reference="NF-b",
        beneficiary=replace(first.beneficiary, tax_id="12345678000195"),
    )
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, a2, b2, subtotal, trailer)] == [240] * 8
    assert header[:17] == "75600000" + " " * 9
    assert batch[:17] == "75600011C2001045 "
    for line in (header, batch):
        assert line[17:32] == "201234567000189"
        assert line[32:52] == "00000000000000003984"
        assert line[52:72] == "0123450000000003189 "
        assert line[72:102] == "COMERCIO CE".ljust(30)
    assert header[102:142] == "SICOOB".ljust(40)
    assert header[142:] == "11012202609030200001208701600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000  01" + " " * 16
    assert a[:43] == "7560001300001A0000007560012340000000045678X"
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "7560001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "0" * 8 + "  " + "0" * 83
                       + " " * 15 + "0" * 7 + " " * 8)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   212345678000195"
    assert subtotal == "75600015" + " " * 9 + "000006000000000000004012" + "0" * 24 + " " * 175
    assert trailer == "75699999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code=chamber, transfer_code=purpose,
    )


@pytest.mark.parametrize("method,chamber,purpose,form,wire", [
    ("TED", "018", "00010", "41", "  00010"),
    ("DOC", "700", "07", "03", "07     "),
])
def test_sicoob_external_transfer(remittance, method, chamber, purpose, form, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "045"
    assert a[17:29] == chamber + "34100123 "
    assert a[217:224] == wire


def test_sicoob_rejects_the_entire_file_after_an_invalid_payment(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, amount=Decimal("1.234")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (first, replace(first, transfer_code="00010"), "transfer_code"),
        (first, replace(first, beneficiary=replace(first.beneficiary, tax_id="X")), "tax_id"),
        (first, replace(first, reference="X" * 21), "reference"),
        (ted, replace(ted, transfer_code=None), "transfer_code"),
        (ted, replace(ted, transfer_method=None, transfer_code=None), "transfer_method"),
        (doc, replace(doc, clearing_house_code="018"), "clearing_house_code"),
        (first, ted, "transfer_method"),
        (ted, doc, "transfer_method"),
    ]:
        if field != "reference":
            invalid = replace(invalid, reference="NF-invalid")
        result = generate(replace(remittance, payments=(valid, invalid)))
        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.code, diagnostic.field, diagnostic.reference) == (
            "invalid_field", field, invalid.reference,
        )


def test_sicoob_invalid_envelope(remittance):
    company = remittance.company
    invalid_account = replace(company.bank_account, bank_code="001")
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=0), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, company=replace(company, agreement_code="")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=invalid_account)), "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
