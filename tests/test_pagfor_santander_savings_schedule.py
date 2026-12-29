"""Manutenção do crédito em poupança Santander."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_santander import generate, remittance  # noqa: F401


@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511"), ("cancel", "999")])
@pytest.mark.parametrize("with_b", [True, False])
def test_savings_maintenance_preserves_original_data(remittance, action, movement, with_b):
    payment, = remittance.payments
    account = replace(payment.beneficiary.bank_account, account_type="03")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    if not with_b:
        payment = pagfor.SantanderConventionalSegmentBPayment(payment, ())
    original = generate(replace(remittance, payments=(payment,)))
    instruction = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", action)
    result = generate(replace(remittance, payments=(instruction,)))
    assert not original.errors and not result.errors
    before = original.content.decode("ascii").splitlines()
    after = result.content.decode("ascii").splitlines()
    assert after[1][9:13] == "2005"
    assert after[2] == before[2][:14] + movement + before[2][17:134] + "BANCO-123".ljust(20) + before[2][154:]
    assert after[3:] == before[3:]


def test_savings_maintenance_rejects_duplicate_number(remittance):
    payment, = remittance.payments
    account = replace(payment.beneficiary.bank_account, account_type="03")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    instructions = (pagfor.SantanderScheduleInstruction(payment, "BANCO-123", "block"),
                    pagfor.SantanderScheduleInstruction(payment, "BANCO-123", "unblock"))
    result = generate(replace(remittance, payments=instructions))
    assert result.content is None and result.errors[0].field == "our_number"


def test_savings_maintenance_without_b_requires_identifiable_account(remittance):
    payment, = remittance.payments
    account = replace(payment.beneficiary.bank_account, account_type="03", account_number="0")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    wrapped = pagfor.SantanderConventionalSegmentBPayment(payment, ())
    instruction = pagfor.SantanderScheduleInstruction(wrapped, "BANCO-123", "block")
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None and result.errors[0].field == "original_payment"
