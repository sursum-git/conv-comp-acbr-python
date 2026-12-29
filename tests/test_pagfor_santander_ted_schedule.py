"""Manutenção de TED Santander por ISPB e para conta de pagamento."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_santander_ted_ispb import generate, remittance, ted  # noqa: F401


@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511"), ("cancel", "999")])
@pytest.mark.parametrize("account_type,chamber", [(None, "888"), ("03", "888"), ("02", "888"), ("02", "018")])
def test_maintenance_preserves_every_segment(remittance, account_type, chamber, action, movement):
    payment = ted(remittance, account_type=account_type)
    account = payment.beneficiary.bank_account
    if account_type == "02":
        account = replace(account, branch_number="", branch_digit="", account_number="", account_digit="",
                          payment_account_number="00000000000000004567")
    if chamber == "018":
        account = replace(account, bank_code="341")
        payment = replace(payment, clearing_house_code="018", ispb=None)
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    original = generate(remittance, payment)
    instruction = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", action)
    result = generate(remittance, instruction)
    assert not original.errors and not result.errors
    before = original.content.decode("ascii").splitlines()
    after = result.content.decode("ascii").splitlines()
    assert after[2] == before[2][:14] + movement + before[2][17:134] + "BANCO-123".ljust(20) + before[2][154:]
    assert after[3:] == before[3:]
    assert after[3][232:240] == ("12345678" if chamber == "888" else " " * 8)
    if account_type == "02":
        assert after[1][9:11] == "23" and after[4][13] == "C"
        assert after[4][127:147] == "00000000000000004567"


def test_maintenance_rejects_invalid_payment_account_atomically(remittance):
    payment = ted(remittance, account_type="02")
    account = replace(payment.beneficiary.bank_account, branch_number="", branch_digit="", account_number="",
                      account_digit="", payment_account_number="0" * 20)
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    instruction = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", "cancel")
    result = generate(remittance, instruction)
    assert result.content is None and result.errors


def test_maintenance_preserves_alphanumeric_cnpj(remittance):
    payment = ted(remittance)
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="12ABC34501DE35"))
    instruction = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", "cancel")
    result = generate(remittance, instruction)
    assert not result.errors
    b = result.content.decode("ascii").splitlines()[3]
    assert b[17:32] == "212ABC34501DE35" and b[232:240] == "12345678"
