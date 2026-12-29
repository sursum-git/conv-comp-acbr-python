from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_santander import remittance
from test_pagfor_santander_account_return import detail, make_batch, make_file


def ted(remittance, *, account_type=None):
    original, = remittance.payments
    account = replace(original.beneficiary.bank_account, bank_code="000", account_type=account_type)
    beneficiary = replace(original.beneficiary, bank_account=account)
    return replace(original, beneficiary=beneficiary, transfer_method="TED", transfer_code="00010",
                   clearing_house_code="888", ispb="12345678")


def generate(remittance, payment):
    return pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(payment,)))


def test_ted_ispb_writes_abc_as_appropriate_and_preserves_return_for_review(remittance):
    for account_type in (None, "03"):
        result = generate(remittance, ted(remittance, account_type=account_type))
        assert not result.errors
        _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
        assert batch[:17] == "03300011C2003031 "
        assert a[17:23] == "888000" and b[232:240] == "12345678"
        assert a[224:226] == ("PP" if account_type == "03" else "  ")
        assert subtotal[17:41] == "000004000000000000002513" and trailer[17:29] == "000001000006"
    b = record((1, "0330001300002B"), (18, "1"), (19, "00012345678909"), (232, "N"), (233, "12345678"))
    a = detail(p18="888000", p220="00010", p231="00")
    item = pagfor.parse_santander_account_return(make_file(make_batch(a, b, form="03")), production=True).batches[0].payments[0]
    assert item.clearing_house == "888" and item.raw_b_complement[-8:] == "12345678" and not item.is_settled


def test_ted_ispb_payment_account_uses_service_23_and_c(remittance):
    payment = ted(remittance)
    account = replace(payment.beneficiary.bank_account, account_type="02", branch_number="", branch_digit="", account_number="", account_digit="",
                      payment_account_number="00000000000000004567")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = generate(remittance, payment)
    assert not result.errors
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2303031 " and a[17:23] == "888000"
    assert b[232:240] == "12345678" and c[13] == "C" and c[127:147] == "00000000000000004567"
    assert subtotal[17:41] == "000005000000000000002513" and trailer[17:29] == "000001000007"
    invalid = replace(account, account_number="123")
    bad = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=invalid))
    assert generate(remittance, bad).errors[0].field == "account_number"


@pytest.mark.parametrize("changes,field", [
    ({"ispb": None}, "ispb"), ({"ispb": "00000000"}, "ispb"), ({"ispb": "1234"}, "ispb"),
    ({"clearing_house_code": "018"}, "ispb"),
    ({"clearing_house_code": "018", "ispb": None}, "bank_code"),
])
def test_ted_ispb_rejects_missing_or_conflicting_routing(remittance, changes, field):
    result = generate(remittance, replace(ted(remittance), **changes))
    assert result.content is None and result.errors[0].field == field


def test_ted_ispb_requires_b_and_does_not_discard_explicit_b_data(remittance):
    payment = ted(remittance)
    empty = pagfor.SantanderConventionalSegmentBPayment(payment, ())
    result = generate(remittance, empty)
    assert result.content is None and result.errors[0].field == "segments_b"
    segment = pagfor.SantanderConventionalSegmentB(payment.beneficiary.tax_id, pagfor.PostalAddress("Rua", "12", "Cidade", "12345678", "SP"))
    wrapped = pagfor.SantanderConventionalSegmentBPayment(payment, (segment,))
    result = generate(remittance, wrapped)
    assert not result.errors
    b = result.content.decode("ascii").splitlines()[3]
    assert b[32:62].rstrip() == "RUA" and b[232:240] == "12345678"
