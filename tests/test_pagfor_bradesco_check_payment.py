from dataclasses import fields, replace
from datetime import date

import pytest

import pagfor
from pagfor.models import BradescoCheckPayment
from test_pagfor_bradesco_account_return import a, b, batch, content, z
from test_pagfor_bradesco_order_payment import order_payment, remittance


@pytest.fixture
def check(order_payment):
    values = {field.name: getattr(order_payment, field.name) for field in fields(order_payment)}
    return BradescoCheckPayment(**values)


def test_check_inclusion_reuses_order_segments_with_own_form(remittance, order_payment, check):
    generator = pagfor.BradescoPagForGenerator()
    check_result = generator.generate(replace(remittance, payments=(check,)))
    order_result = generator.generate(replace(remittance, payments=(order_payment,)))
    assert not check_result.errors and not order_result.errors
    check_rows, order_rows = check_result.content.splitlines(), order_result.content.splitlines()
    assert check_rows[1][7:16] == b"1C2002045"
    assert check_rows[2:] == order_rows[2:]
    assert check_rows[-2][17:41] == b"000004000000000000002513"


@pytest.mark.parametrize(("action", "movement", "new_date"), [
    ("cancel", "999", None), ("reschedule", "519", date(2026, 12, 19)),
    ("block", "510", None), ("unblock", "511", None),
])
def test_check_maintenance_uses_a_and_bank_number(remittance, check, action, movement, new_date):
    generator = pagfor.BradescoPagForGenerator()
    instruction = pagfor.BradescoScheduleInstruction(check, "BANCO-1", action, new_date)
    result = generator.generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    _, header, detail, trailer, _ = result.content.decode("ascii").splitlines()
    assert header[9:16] == "2002045"
    assert detail[14:17] == movement and detail[134:154] == "BANCO-1".ljust(20)
    assert detail[93:101] == ("19122026" if new_date else "15122026")
    assert trailer[17:41] == "000003000000000000002513"


@pytest.mark.parametrize("maintenance", [False, True])
def test_check_and_order_must_use_distinct_lots(remittance, order_payment, check, maintenance):
    generator = pagfor.BradescoPagForGenerator()
    if maintenance:
        check = pagfor.BradescoScheduleInstruction(check, "NUM-1", "cancel")
        order_payment = pagfor.BradescoScheduleInstruction(order_payment, "NUM-2", "cancel")
    for payments in ((check, order_payment), (order_payment, check)):
        result = generator.generate(replace(remittance, payments=payments))
        assert result.content is None and result.errors[0].field == "payments"


def test_check_rejects_nonzero_clearing_house(remittance, check):
    result = pagfor.BradescoPagForGenerator().generate(
        replace(remittance, payments=(replace(check, clearing_house_code="018"),)))
    assert result.content is None and result.errors[0].field == "clearing_house_code"


def test_check_composes_multilot_and_return_is_manual(remittance, check):
    generator = pagfor.BradescoPagForGenerator()
    second = replace(check, reference="CHK-2")
    result = generator.generate_batches((replace(remittance, payments=(check,)),
                                         replace(remittance, payments=(second,))))
    assert not result.errors
    rows = result.content.splitlines()
    assert rows[1][11:13] == rows[5][11:13] == b"02"
    response = content(batch(a(), b(), z(3), form="02"))
    for parser in (pagfor.parse_bradesco_account_return, pagfor.parse_bradesco_return):
        item = parser(response, production=True).batches[0].payments[0]
        assert item.authentication is not None and not item.is_settled


@pytest.mark.parametrize(("kind", "form"), [("check", "02"), ("order_payment", "10")])
def test_check_and_order_can_include_segment_5(remittance, request, kind, form):
    payment = request.getfixturevalue(kind)
    segment = pagfor.BradescoSegment5(debit_list="123", company_usage="MENSAGEM")
    wrapped = pagfor.BradescoSegment5Payment(payment, segment)
    result = pagfor.BradescoPagForGenerator().generate(replace(remittance, payments=(wrapped, payment)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:13] == form
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "000035", "00004A", "00005B"]
    assert rows[4][17:26] == "000000123" and rows[4][42:92] == "MENSAGEM".ljust(50)
    assert rows[4][190:205] == "0" * 15
    assert rows[-2][17:41] == "000007000000000000005026"


def test_check_segment_5_rejects_judicial_data_and_atomic_mix(remittance, check):
    generator = pagfor.BradescoPagForGenerator()
    wrapped = pagfor.BradescoSegment5Payment(
        check, pagfor.BradescoSegment5(judicial_claimant_name="AUTOR"))
    result = generator.generate(replace(remittance, payments=(check, wrapped)))
    assert result.content is None and result.errors[0].field == "judicial_claimant_name"
