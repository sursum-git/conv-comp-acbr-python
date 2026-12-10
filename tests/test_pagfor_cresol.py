from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio Exemplo", "12345678000195", BankAccount("133", "1234", " ", "547", "6", "X"), "A-42")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("133", "4321", "1", "123", "8"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-1234567890123456", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.CresolPagForGenerator().generate(remittance)


def test_cresol_layout_and_physical_totals(remittance):
    first, = remittance.payments
    second = replace(
        first, reference="NF-22", amount=Decimal("0.07"),
        beneficiary=replace(first.beneficiary, tax_id="01234567000189"),
    )
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(record) for record in records] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = records
    assert header[:17] == "13300000" + " " * 9
    assert batch[:17] == "13300011C2001045 "
    for record in (header, batch):
        assert record[17:52] == "212345678000195" + "A-42".ljust(20)
        assert record[52:102] == "01234 0000000005476X" + "COMERCIO EXEMPLO".ljust(30)
    assert header[102:] == "CRESOL".ljust(40) + "11012202609050300007808701600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000  01" + " " * 16
    assert a[:43] == "1330001300001A0000001330432110000000001238 "
    assert a[43:93] == "JOSE".ljust(30) + "Ref-1234567890123456"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert a2[8:14] == "00003A"
    assert a2[119:134] == "000000000000007"
    b_filler = " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0" * 7 + " " * 8
    assert b == "1330001300002B   100001234567890" + b_filler
    assert b2 == "1330001300004B   201234567000189" + b_filler
    assert subtotal == "13300015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "13399999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit="X")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        clearing_house_code=chamber, transfer_method=method, transfer_code=purpose,
    )


@pytest.mark.parametrize("method,chamber,purpose,form,wire,amount", [
    ("TED", "018", "00010", "41", "  00010", Decimal("5000")),
    ("DOC", "700", "07", "03", "07     ", Decimal("4999.99")),
])
def test_external_transfer(remittance, method, chamber, purpose, form, wire, amount):
    payment = replace(external(remittance.payments[0], method, chamber, purpose), amount=amount)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "045"
    assert a[17:43] == chamber + "34104321 0000000001238X"
    assert a[217:224] == wire


@pytest.mark.parametrize("method,changed_fields,field", [
    (None, {"reference": "X" * 21}, "reference"),
    (None, {"amount": Decimal("2.001")}, "amount"),
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"transfer_method": "PIX"}, "transfer_method"),
    (None, {"transfer_code": "01"}, "transfer_code"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("TED", {"transfer_code": "01"}, "transfer_code"),
    ("TED", {"transfer_method": None}, "transfer_method"),
    ("DOC", {"transfer_code": "00010"}, "transfer_code"),
    ("DOC", {"amount": Decimal("5000")}, "amount"),
])
def test_invalid_second_payment_is_atomic(remittance, method, changed_fields, field):
    first, = remittance.payments
    if method == "TED":
        first = external(first, method, "018", "00010")
    elif method == "DOC":
        first = external(first, method, "700", "07")
    second = replace(first, **{"reference": "NF-2", **changed_fields})
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.reference)


@pytest.mark.parametrize("first_method,second_method", [(None, "TED"), ("TED", "DOC"), ("DOC", None)])
def test_mixed_modalities_are_rejected_atomically(remittance, first_method, second_method):
    payment, = remittance.payments
    ted = external(payment, "TED", "018", "00010")
    doc = external(payment, "DOC", "700", "07")
    by_method = {None: payment, "TED": ted, "DOC": doc}
    first = by_method[first_method]
    second = replace(by_method[second_method], reference="NF-2")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", "NF-2")


def test_invalid_beneficiary_document_is_atomic(remittance):
    first, = remittance.payments
    second = replace(first, beneficiary=replace(first.beneficiary, tax_id="12"), reference="NF-2")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "tax_id", "NF-2")


def test_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=1000000), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, company=replace(company, agreement_code="X" * 21)), "agreement_code"),
        (replace(remittance, company=replace(company, agreement_code="A\n42")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="756"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field) == ("invalid_field", field)
