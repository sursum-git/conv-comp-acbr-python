from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio CE", "01234567000189", BankAccount("033", "1234", "5", "318", "9"),
                      "00331234000000003984")
    beneficiary = Beneficiary("João", "01234567890", BankAccount("033", "123", "4", "4567", "8"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "NF-a", "000")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,), False)


def generate(remittance):
    return pagfor.SantanderPagForGenerator().generate(remittance)


def test_two_payments_fill_santander_records_and_trailers(remittance):
    first, = remittance.payments
    second = replace(first, amount=Decimal("14.99"), reference="NF-b",
                     beneficiary=replace(first.beneficiary, tax_id="12345678000195"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    h, lot, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (h, lot, a, b, a2, b2, subtotal, trailer))
    assert h[:17] == "03300000" + " " * 9
    assert lot[:17] == "03300011C2001031 "
    for line in (h, lot):
        assert line[17:52] == "20123456700018900331234000000003984"
        assert line[52:72] == "0123450000000003189 "
        assert line[72:102] == "COMERCIO CE".ljust(30)
    assert h[102:142] == "BANCO SANTANDER BRASIL S.A".ljust(40)
    assert h[142:] == "11012202609030200001206001600" + " " * 69
    assert lot[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "0330001300001A00000003300123 0000000045678 "
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "0330001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "0" * 8 + "  " + "0" * 87
                       + " " * 11 + "00000 N" + " " * 8)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   212345678000195"
    assert subtotal == "03300015" + " " * 9 + "000006000000000000004012" + "0" * 24 + " " * 175
    assert trailer == "03399999" + " " * 9 + "000001000008" + " " * 211


def external(payment, method, chamber, purpose):
    beneficiary = payment.beneficiary
    return replace(payment, beneficiary=replace(beneficiary, bank_account=replace(beneficiary.bank_account,
                   bank_code="001")), transfer_method=method, clearing_house_code=chamber, transfer_code=purpose)


@pytest.mark.parametrize("method,chamber,purpose,wire", [
    ("DOC", "700", "07", "07     "), ("TED", "018", "00010", "  00010"),
])
def test_external_transfer(remittance, method, chamber, purpose, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, lot, a, *_ = result.content.decode("ascii").splitlines()
    assert lot[11:16] == "03031"
    assert a[17:23] == chamber + "001"
    assert a[217:224] == wire


def test_invalid_second_payment_rejects_whole_file(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, amount=Decimal("1.234")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (ted, replace(ted, transfer_code=None), "transfer_code"),
        (doc, replace(doc, clearing_house_code="018"), "clearing_house_code"),
        (first, ted, "transfer_method"), (ted, doc, "transfer_method"),
    ]:
        result = generate(replace(remittance, payments=(valid, replace(invalid, reference="INV-2"))))
        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.code, diagnostic.field, diagnostic.reference) == ("invalid_field", field, "INV-2")


def test_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"), (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=0), "sequence"), (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"), (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, company=replace(company, agreement_code="X")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="001"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
