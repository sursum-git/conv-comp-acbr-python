from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company(
        "Serviços do Ceará", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    beneficiary = Beneficiary("Comércio Azul", "01234567890", BankAccount("237", "12", "3", "456", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "NF-a01", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance):
    from pagfor import BradescoPagForGenerator

    return BradescoPagForGenerator().generate(remittance)


def external(payment, method):
    account = replace(payment.beneficiary.bank_account, bank_code="001")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code="018" if method == "TED" else "700",
        transfer_code="00010" if method == "TED" else "07",
    )


def test_internal_credit_has_bradesco_headers_paired_details_and_exact_totals(remittance):
    first = remittance.payments[0]
    second = replace(first, reference="NF-b02", amount=Decimal("1.01"),
                     beneficiary=replace(first.beneficiary, tax_id="12345678000195"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, a1, b1, a2, b2, subtotal, trailer))
    assert header[:17] == "23700000" + " " * 9
    assert batch[:17] == "23700011C2001045 "
    for line in header, batch:
        assert line[17:32] == "201234567000189"
        assert line[32:52] == "Cv-123".ljust(20)
        assert line[52:72] == "00123X00000004567892"
        assert line[72:102] == "SERVICOS DO CEARA".ljust(30)
    assert header[102:132] == "BANCO BRADESCO S.A".ljust(30)
    assert header[142:166] == "110122026090302000007089"
    assert header[171:] == " " * 69
    assert batch[222:] == "01" + " " * 16
    assert a1[:43] == "2370001300001A000000237000123000000000456X "
    assert a1[43:73] == "COMERCIO AZUL".ljust(30)
    assert a1[73:93] == "NF-a01".ljust(20)
    assert a1[93:134] == "15122026BRL" + "0" * 15 + "000000000012345"
    assert a1[217:] == " " * 12 + "0" + " " * 10
    assert a2[:14] == "2370001300003A"
    assert b1[:32] == "2370001300002B   100001234567890"
    assert b2[:32] == "2370001300004B   212345678000195"
    assert b1[32:67] == " " * 30 + "00000"
    assert b1[210:] == " " * 15 + "0000000" + " " * 8
    assert subtotal[:41] == "23700015" + " " * 9 + "000006000000000000012446"
    assert subtotal[41:] == "0" * 24 + " " * 175
    assert trailer[:35] == "23799999" + " " * 9 + "000001000008000000"


@pytest.mark.parametrize("method,expected", [("TED", "  00010"), ("DOC", "07     ")])
def test_external_transfer_encodes_clearing_house_bank_and_purpose(remittance, method, expected):
    payment = external(remittance.payments[0], method)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert lines[1][9:16] == "2003045"
    assert lines[2][17:23] == payment.clearing_house_code + "001"
    assert lines[2][217:224] == expected
    assert lines[3][13:32] == "B   100001234567890"
    assert lines[4][17:23] == "000004"
    assert lines[5][23:29] == "000006"


@pytest.mark.parametrize("method", [None, "DOC"])
def test_mixed_modalities_fail_atomically(remittance, method):
    first = remittance.payments[0]
    if method:
        first = external(first, method)
    second = replace(external(first, "TED"), reference="outro")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("transfer_method", "outro")


@pytest.mark.parametrize("method,changes,field", [
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"transfer_method": "TED"}, "transfer_method"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("DOC", {"transfer_code": "00010"}, "transfer_code"),
    ("TED", {"amount": Decimal("0.001")}, "amount"),
])
def test_invalid_detail_reports_field_and_reference(remittance, method, changes, field):
    first = remittance.payments[0]
    payment = external(first, method) if method else first
    result = generate(replace(remittance, payments=(replace(payment, **changes),)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "NF-a01")


def test_rejects_bb_origin_and_unsupported_test_mode(remittance):
    account = replace(remittance.company.bank_account, bank_code="001")
    for invalid, field in [
        (replace(remittance, company=replace(remittance.company, bank_account=account)), "bank_code"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, sequence=0), "sequence"),
        (None, "remittance"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
