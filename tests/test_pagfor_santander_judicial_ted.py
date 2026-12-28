from dataclasses import replace

import pagfor
import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, SantanderJudicialTedPayment
from pagfor_bb_return_fixtures import record
from test_pagfor_santander import remittance
from test_pagfor_santander_account_return import detail, make_batch, make_file


def judicial_payment(remittance):
    original, = remittance.payments
    beneficiary = Beneficiary("Tribunal", "12345678000195", BankAccount("001", "1234", " ", "56789", "1"))
    payment = replace(original, beneficiary=beneficiary, clearing_house_code="018", transfer_method="TED", transfer_code="00012")
    return SantanderJudicialTedPayment(payment, "123456789012345678", "52998224725")


def test_judicial_ted_uses_required_a_b_fields_and_totals(remittance):
    entry = judicial_payment(remittance)
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2003031"
    assert a[13:23] == "A000018001"
    assert a[177:217] == "JUD" + entry.process_number + entry.defendant_tax_id.ljust(14) + "0" * 5
    assert a[219:224] == "00012"
    assert b[13] == "B" and b[17:32] == "2" + entry.payment.beneficiary.tax_id
    assert b[231] == "J"
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"
    assert all(len(row) == 240 for row in (batch, a, b, subtotal, trailer))


def test_judicial_ted_accepts_cnpj_executado_and_mixes_same_ted_lot(remittance):
    entry = judicial_payment(remittance)
    second = replace(entry.payment, reference="TED-2")
    entry = replace(entry, defendant_tax_id="AB345678000195")
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry, second)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][198:212] == "AB345678000195"
    assert rows[3][231] == "J" and rows[5][231] == "N"
    assert rows[-1][17:29] == "000001000008"


@pytest.mark.parametrize("chamber", ["018", "810"])
def test_judicial_ted_can_omit_destination_account(remittance, chamber):
    entry = judicial_payment(remittance)
    beneficiary = replace(entry.payment.beneficiary, bank_account=BankAccount("001", "", "", "", ""))
    entry = replace(entry, payment=replace(entry.payment, beneficiary=beneficiary, clearing_house_code=chamber))
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    a, b = result.content.decode("ascii").splitlines()[2:4]
    assert a[17:23] == chamber + "001"
    assert a[23:43] == "00000 " + "0" * 12 + "  "
    assert b[231] == "J" and b[232:240] == " " * 8


def test_judicial_ted_by_ispb_uses_888_and_b_ispb(remittance):
    entry = judicial_payment(remittance)
    beneficiary = replace(entry.payment.beneficiary, bank_account=BankAccount("000", "", "", "", ""))
    entry = replace(entry, payment=replace(entry.payment, beneficiary=beneficiary,
                                          clearing_house_code="888", ispb="12345678"))
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    a, b = result.content.decode("ascii").splitlines()[2:4]
    assert a[17:23] == "888000" and b[231:240] == "J12345678"


@pytest.mark.parametrize(("bank", "chamber", "ispb", "field"), [
    ("001", "888", "12345678", "bank_code"),
    ("000", "888", None, "ispb"),
    ("000", "888", "00000000", "ispb"),
    ("000", "018", None, "bank_code"),
])
def test_judicial_ted_requires_consistent_bank_route(remittance, bank, chamber, ispb, field):
    entry = judicial_payment(remittance)
    beneficiary = replace(entry.payment.beneficiary, bank_account=BankAccount(bank, "", "", "", ""))
    entry = replace(entry, payment=replace(entry.payment, beneficiary=beneficiary, clearing_house_code=chamber, ispb=ispb))
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize(("change", "field"), [
    ({"process_number": "123"}, "process_number"),
    ({"process_number": "A" * 18}, "process_number"),
    ({"defendant_tax_id": "123"}, "defendant_tax_id"),
    ({"defendant_tax_id": "ab345678000195"}, "defendant_tax_id"),
])
def test_judicial_ted_rejects_invalid_judicial_fields(remittance, change, field):
    entry = replace(judicial_payment(remittance), **change)
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("changes", [
    {"transfer_method": "DOC", "clearing_house_code": "700", "transfer_code": "01"},
    {"transfer_code": "00010"},
    {"ispb": "12345678"},
    {"bb_conventional_b": True},
])
def test_judicial_ted_rejects_unrepresented_routes(remittance, changes):
    entry = judicial_payment(remittance)
    entry = replace(entry, payment=replace(entry.payment, **changes))
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors


def test_judicial_return_preserves_process_and_never_settles():
    information = "JUD" + "123456789012345678" + "52998224725".ljust(14) + "0" * 5
    a = detail(p18="018001", p178=information, p220="00012")
    b = record((1, "0330001300002B"), (18, "212345678000195"), (232, "J"))
    content = make_file(make_batch(a, b, form="03"))
    for parsed in (pagfor.parse_santander_account_return(content, production=True),
                   pagfor.parse_santander_return(content, production=True)):
        payment = parsed.batches[0].payments[0]
        assert not payment.is_settled
        assert payment.judicial.process_number == "123456789012345678"
        assert payment.judicial.defendant_tax_id == "52998224725"
        assert payment.judicial.beneficiary_indicator == "J"
        assert payment.judicial.raw_information == information
