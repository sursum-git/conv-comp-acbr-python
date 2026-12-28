from dataclasses import replace
from datetime import date

import pytest

import pagfor
from test_pagfor_bradesco_order_payment import order_payment, remittance


@pytest.mark.parametrize(("action", "movement", "new_date"), [
    ("cancel", "999", None),
    ("reschedule", "519", date(2026, 12, 19)),
    ("block", "510", None),
    ("unblock", "511", None),
])
def test_order_maintenance_writes_only_original_a_with_command(remittance, order_payment, action, movement, new_date):
    generator = pagfor.BradescoPagForGenerator()
    inclusion = generator.generate(replace(remittance, payments=(order_payment,)))
    entry = pagfor.BradescoScheduleInstruction(order_payment, "BANCO-123", action, new_date)
    result = generator.generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    header, batch, a, trailer_batch, trailer_file = result.content.decode("ascii").splitlines()
    old_a = inclusion.content.decode("ascii").splitlines()[2]
    assert batch[:17] == "23700011C2010045 "
    assert a[:14] == old_a[:14] and a[14:17] == movement
    assert a[17:93] == old_a[17:93]
    assert a[93:101] == ("19122026" if new_date else old_a[93:101])
    assert a[101:134] == old_a[101:134]
    assert a[134:154] == "BANCO-123".ljust(20)
    assert a[154:] == old_a[154:]
    assert trailer_batch[17:41] == "000003000000000000002513"
    assert trailer_file[17:29] == "000001000005"


def test_order_maintenance_checks_identifiers_and_keeps_failure_atomic(remittance, order_payment):
    generator = pagfor.BradescoPagForGenerator()
    first = pagfor.BradescoScheduleInstruction(order_payment, "BANCO-1", "cancel")
    second = pagfor.BradescoScheduleInstruction(replace(order_payment, reference="SEGUNDA"), "BANCO-1", "block")
    result = generator.generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert result.errors[0].field == "our_number" and result.errors[0].reference == "SEGUNDA"
    invalid = generator.generate(replace(remittance, payments=(replace(first, action="block", new_payment_date=date(2026, 12, 18)),)))
    assert invalid.content is None and invalid.errors[0].field == "new_payment_date"


def test_order_maintenance_rejects_inclusions_or_other_modalities_in_same_lot(remittance, order_payment):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("Joao", "52998224725", pagfor.BankAccount("237", "123", "4", "4567", "8")),
        date(2026, 12, 15), order_payment.amount, "CONTA", "000",
    )
    op = pagfor.BradescoScheduleInstruction(order_payment, "OP-1", "cancel")
    transfer = pagfor.BradescoScheduleInstruction(account, "CONTA-1", "cancel")
    generator = pagfor.BradescoPagForGenerator()
    for payments in ((op, transfer), (transfer, op), (op, order_payment), (order_payment, op)):
        result = generator.generate(replace(remittance, payments=payments))
        assert result.content is None
        assert result.errors[0].field == "payments"
