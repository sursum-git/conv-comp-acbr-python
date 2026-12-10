from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, ItauPagForGenerator, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio Ceará", "01234567000189", BankAccount("341", "1234", " ", "78901", "5"), "")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("341", "4321", " ", "112233", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("150.09"), "nf-32", "000")
    return PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance):
    return ItauPagForGenerator().generate(remittance)


def external(payment, method):
    beneficiary = replace(payment.beneficiary, bank_account=BankAccount("001", "321", "X", "1234567890", "1"))
    return replace(payment, beneficiary=beneficiary, transfer_method=method,
                   transfer_code="00005" if method == "TED" else "07")


def test_records_match_the_itau_acbr_account_payment_layout(remittance):
    first = remittance.payments[0]
    second = replace(first, reference="nf-33", amount=Decimal("5.92"),
                     beneficiary=replace(first.beneficiary, tax_id="98765432000101"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 8
    header, batch, a1, b1, a2, b2, subtotal, trailer = records
    company = ("201234567000189" + " " * 20 + "01234 000000078901 5" + "COMERCIO CEARA".ljust(30))
    assert header == ("34100000" + " " * 6 + "081" + company + "BANCO ITAU S.A.".ljust(40)
                      + "110122026090302" + "0" * 14 + " " * 69)
    assert batch == ("34100011C2001040 " + company + " " * 70 + "00000" + " " * 35 + "0" * 8 + " " * 20)
    assert a1 == ("3410001300001A00000034104321 000000112233 7" + "JOSE".ljust(30) + "nf-32".ljust(20)
                  + "18122026REA" + "0" * 15 + "000000000015009" + " " * 20 + "0" * 23 + " " * 20
                  + "00000000001234567890" + " " * 12 + "0" + " " * 10)
    assert b1 == ("3410001300001B   100001234567890" + " " * 30 + "00000" + " " * 50 + "0" * 8 + " " * 115)
    assert a2[:14] == "3410001300002A"
    assert b2[:32] == "3410001300002B   298765432000101"
    assert subtotal == "34100015" + " " * 9 + "000006000000000000015601" + "0" * 18 + " " * 181
    assert trailer == "34199999" + " " * 9 + "000001000008" + " " * 211


@pytest.mark.parametrize("method,form,purpose", [("TED", "41", "  00005"), ("DOC", "03", "07     ")])
def test_external_current_account_transfers(remittance, method, form, purpose):
    item = external(remittance.payments[0], method)
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "040"
    assert detail[17:43] == "00000100321 001234567890X1"
    assert detail[217:224] == purpose
    assert identification[8:14] == "00001B"


@pytest.mark.parametrize("method,changes,field", [
    (None, {"amount": Decimal("0.001")}, "amount"),
    (None, {"reference": "a" * 21}, "reference"),
    (None, {"clearing_house_code": "009"}, "clearing_house_code"),
    (None, {"transfer_code": "07"}, "transfer_code"),
    (None, {"transfer_method": "TED"}, "transfer_method"),
    ("TED", {"clearing_house_code": "018"}, "clearing_house_code"),
    ("DOC", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("DOC", {"transfer_code": "7"}, "transfer_code"),
    ("TED", {"transfer_code": "123456"}, "transfer_code"),
    ("TED", {"transfer_method": None}, "transfer_method"),
])
def test_invalid_payment_rejects_the_whole_file(remittance, method, changes, field):
    first = remittance.payments[0]
    if method:
        first = external(first, method)
    invalid = replace(replace(first, reference="nf-34"), **changes)
    result = generate(replace(remittance, payments=(first, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


@pytest.mark.parametrize("first,second", [(None, "TED"), ("DOC", "TED")])
def test_each_batch_has_one_modality(remittance, first, second):
    original = remittance.payments[0]
    first = external(original, first) if first else original
    second = replace(external(original, second), reference="nf-35")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("transfer_method", "nf-35")


def test_invalid_envelope_is_rejected(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, company=None), "company"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=False), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 100000), "payments"),
        (replace(remittance, payments=(object(),)), "payments"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="104"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field


def test_rejects_overflow_of_the_batch_amount(remittance):
    item = replace(remittance.payments[0], amount=Decimal("9999999999999.99"))
    result = generate(replace(remittance, payments=(item,) * 1001))
    assert result.content is None
    assert result.errors[0].field == "total"


def test_company_can_supply_its_dac_in_the_combined_field(remittance):
    account = replace(remittance.company.bank_account, account_digit=" ", branch_account_digit="9")
    company = replace(remittance.company, bank_account=account)
    result = generate(replace(remittance, company=company))
    assert result.errors == ()
    header, batch, *_ = result.content.decode("ascii").splitlines()
    assert header[70:72] == batch[70:72] == " 9"


@pytest.mark.parametrize("changes,field", [
    ({"account_number": "1234567"}, "account_number"),
    ({"branch_number": "12345"}, "branch_number"),
    ({"branch_digit": "1"}, "branch_digit"),
    ({"account_digit": "X"}, "account_digit"),
    ({"branch_account_digit": "2"}, "branch_account_digit"),
])
def test_invalid_internal_account_returns_the_payment_reference(remittance, changes, field):
    item = remittance.payments[0]
    account = replace(item.beneficiary.bank_account, **changes)
    invalid = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(invalid,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, item.reference)


def test_same_holder_payment_is_outside_the_supplier_batch(remittance):
    item = remittance.payments[0]
    invalid = replace(item, beneficiary=replace(item.beneficiary, tax_id=remittance.company.tax_id))
    result = generate(replace(remittance, payments=(invalid,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("tax_id", item.reference)
