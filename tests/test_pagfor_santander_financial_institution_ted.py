from dataclasses import replace

import pagfor
import pytest

from pagfor import BankAccount, Beneficiary, SantanderFinancialInstitutionTedPayment
from pagfor_bb_return_fixtures import record
from test_pagfor_santander import remittance
from test_pagfor_santander_account_return import detail, make_batch, make_file


def institution_payment(remittance, *, with_account=False):
    original, = remittance.payments
    account = (BankAccount("001", "1234", " ", "56789", "1") if with_account
               else BankAccount("001", "", "", "", ""))
    beneficiary = Beneficiary("Instituicao Financeira", "12345678000195", account)
    payment = replace(original, beneficiary=beneficiary, clearing_house_code="810",
                      transfer_method="TED", transfer_code="00010")
    return SantanderFinancialInstitutionTedPayment(payment)


@pytest.mark.parametrize("with_account", [False, True])
def test_institution_ted_serializes_a_b_and_totals(remittance, with_account):
    entry = institution_payment(remittance, with_account=with_account)
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2003031"
    assert a[13:23] == "A000810001"
    assert a[219:224] == "00010"
    assert b[13] == "B" and b[17:32] == "2" + entry.payment.beneficiary.tax_id
    assert b[231:240] == "S" + " " * 8
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"
    if not with_account:
        assert a[23:43] == "00000 " + "0" * 12 + "  "


def test_institution_ted_can_share_lot_with_other_ted(remittance):
    entry = institution_payment(remittance)
    ordinary = replace(entry.payment, reference="TED-2", clearing_house_code="018",
                       beneficiary=replace(entry.payment.beneficiary,
                                           bank_account=BankAccount("001", "1234", " ", "56789", "1")))
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(entry, ordinary)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[3][231] == "S" and rows[5][231] == "N"
    assert rows[-1][17:29] == "000001000008"


@pytest.mark.parametrize("with_account", [False, True])
def test_institution_ted_maintenance_is_rejected_without_dropping_indicator(remittance, with_account):
    entry = institution_payment(remittance, with_account=with_account)
    instruction = pagfor.SantanderScheduleInstruction(entry, "123456789", "cancel")
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(instruction,)))
    assert result.content is None and result.errors[0].field == "original_payment"


@pytest.mark.parametrize(("payment_changes", "account_changes", "field"), [
    ({"clearing_house_code": "018"}, {}, "clearing_house_code"),
    ({"clearing_house_code": "888", "ispb": "12345678"}, {"bank_code": "000"}, "clearing_house_code"),
    ({"ispb": "12345678"}, {}, "ispb"),
    ({"transfer_method": "DOC"}, {}, "clearing_house_code"),
    ({"bb_conventional_b": True}, {}, "bb_conventional_b"),
    ({}, {"bank_code": "000"}, "bank_code"),
    ({}, {"bank_code": "033"}, "bank_code"),
    ({}, {"account_type": "02"}, "account_type"),
    ({}, {"branch_number": "1234"}, "account_number"),
    ({}, {"branch_number": "0", "account_number": "12", "account_digit": "1"}, "bank_account"),
])
def test_institution_ted_rejects_ambiguous_or_incomplete_data(remittance, payment_changes, account_changes, field):
    entry = institution_payment(remittance)
    beneficiary = entry.payment.beneficiary
    account = replace(beneficiary.bank_account, **account_changes)
    payment = replace(entry.payment, beneficiary=replace(beneficiary, bank_account=account), **payment_changes)
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(replace(entry, payment=payment),)))
    assert result.content is None and result.errors[0].field == field


def test_institution_return_exposes_indicator_and_never_settles():
    a = detail(p18="810001")
    b = record((1, "0330001300002B"), (18, "212345678000195"), (232, "S"))
    content = make_file(make_batch(a, b, form="03"))
    for parsed in (pagfor.parse_santander_account_return(content, production=True),
                   pagfor.parse_santander_return(content, production=True)):
        payment = parsed.batches[0].payments[0]
        assert payment.beneficiary_indicator == "S"
        assert not payment.is_settled
