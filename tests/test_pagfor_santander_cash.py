from dataclasses import replace

import pagfor

from pagfor import SantanderCashPayment
from test_pagfor_santander_order_payment import order_payment, remittance


def cash(order):
    order = replace(order, withdrawal_branch="01234")
    account = pagfor.BankAccount("033", "1234", " ", "321", "9")
    return SantanderCashPayment(order, account, "000")


def test_cash_generates_a_b_and_return_without_automatic_settlement(remittance, order_payment):
    payment = cash(order_payment)
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][:17] == "03300011C2020031 "
    assert rows[2][17:43] == "00003301234 " + "000000000321" + "9 "
    assert rows[3][13] == "B" and rows[4][17:41] == "000004000000000000002513"
    assert all(len(row) == 240 for row in rows)
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    content = ("\r\n".join(rows) + "\r\n").encode("ascii")
    direct = pagfor.parse_santander_account_return(content, production=True)
    mixed = pagfor.parse_santander_return(content, production=True)
    assert direct.batches[0].form == "20" and not direct.batches[0].payments[0].is_settled
    assert mixed.batches[0].form == "20" and not mixed.batches[0].payments[0].is_settled


def test_cash_requires_valid_matching_agency_and_maintains_originals(remittance, order_payment):
    payment = cash(order_payment)
    generator = pagfor.SantanderPagForGenerator()
    bad = replace(payment, destination_account=replace(payment.destination_account, branch_number="0"))
    assert generator.generate(replace(remittance, payments=(bad,))).errors
    bad = replace(payment, destination_account=replace(payment.destination_account, branch_number="4"))
    assert generator.generate(replace(remittance, payments=(bad,))).errors
    assert generator.generate(replace(remittance, payments=(payment, order_payment))).errors
    maintenance = pagfor.SantanderScheduleInstruction(payment, "BANK-NUM", "cancel")
    result = generator.generate(replace(remittance, payments=(maintenance,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:13] == "20" and rows[2][14:17] == "999" and rows[2][134:154] == "BANK-NUM".ljust(20)
