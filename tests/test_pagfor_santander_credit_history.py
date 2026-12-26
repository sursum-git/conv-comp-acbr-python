from dataclasses import replace

import pytest
from pagfor import SantanderConventionalSegmentBPayment
from test_pagfor_santander_conventional_segment_b import PAYMENT, conventional_b, generate


@pytest.mark.parametrize("account_type,form", [("01", "01"), ("03", "05")])
@pytest.mark.parametrize("code,expected", [(0, "00000"), (42, "00420"), (183, "01830"), (9999, "99990")])
def test_credit_history_uses_four_positions_and_zero_notice(account_type, form, code, expected):
    account = replace(PAYMENT.beneficiary.bank_account, account_type=account_type)
    payment = replace(PAYMENT, beneficiary=replace(PAYMENT.beneficiary, bank_account=account))
    segment = conventional_b(government_unit_code=0, credit_history_code=code)
    result = generate(SantanderConventionalSegmentBPayment(payment, (segment,)))
    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[11:13] == form
    assert (a[8:14], b[8:14], b[225:230]) == ("00001A", "00002B", expected)
    assert b[230:240] == " " * 10
    assert subtotal[17:41] == "000004000000000000002513" and trailer[17:29] == "000001000006"


@pytest.mark.parametrize("value", [-1, 10000, True, "42"])
def test_credit_history_rejects_out_of_range_or_wrong_type(value):
    segment = conventional_b(government_unit_code=0, credit_history_code=value)
    result = generate(SantanderConventionalSegmentBPayment(PAYMENT, (segment,)))
    assert result.content is None
    assert result.errors[0].field == "credit_history_code"


@pytest.mark.parametrize("code", [0, 12])
def test_credit_history_rejects_simultaneous_nonzero_legacy_code(code):
    segment = conventional_b(government_unit_code=42, credit_history_code=code)
    result = generate(SantanderConventionalSegmentBPayment(PAYMENT, (segment,)))
    assert result.content is None
    assert result.errors[0].field == "credit_history_code"


def test_credit_history_rejects_ted_but_preserves_other_segments():
    destination = replace(PAYMENT.beneficiary.bank_account, bank_code="001")
    payment = replace(PAYMENT, beneficiary=replace(PAYMENT.beneficiary, bank_account=destination),
                      clearing_house_code="018", transfer_method="TED", transfer_code="00010")
    segment = conventional_b(government_unit_code=0, credit_history_code=42)
    result = generate(SantanderConventionalSegmentBPayment(payment, (segment,)))
    assert result.content is None
    assert result.errors[0].field == "credit_history_code"


def test_legacy_government_unit_code_keeps_original_wire_format():
    segment = conventional_b(government_unit_code=42)
    result = generate(SantanderConventionalSegmentBPayment(PAYMENT, (segment,)))
    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[225:230] == "00042" and b[230:240] == " N" + " " * 8


def test_credit_history_is_preserved_in_account_schedule_maintenance():
    from pagfor import SantanderScheduleInstruction

    segment = conventional_b(government_unit_code=0, credit_history_code=42)
    wrapped = SantanderConventionalSegmentBPayment(PAYMENT, (segment,))
    result = generate(SantanderScheduleInstruction(wrapped, "SANT-RET-01", "block"))
    assert result.errors == ()
    _, _, a, b, *_ = result.content.decode("ascii").splitlines()
    assert a[14:17] == "510" and b[225:240] == "00420" + " " * 10
