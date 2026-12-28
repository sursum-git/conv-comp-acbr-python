"""Manutenção de agendamentos O Santander."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_santander import concession, generate, remittance


@pytest.mark.parametrize(("action", "movement"), [("block", "510"), ("unblock", "511"), ("cancel", "999")])
def test_concession_schedule_writes_movement_and_reference(remittance, concession, action, movement):
    original = generate(replace(remittance, payments=(concession,))).content.decode("ascii").splitlines()
    item = pagfor.SantanderScheduleInstruction(concession, "BANCO-42", action)
    result = generate(replace(remittance, payments=(item,)))
    assert not result.errors
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[8:16] == "C2211010"
    assert detail == original[2][:14] + movement + original[2][17:142] + "BANCO-42".ljust(20) + original[2][162:]
    assert subtotal[17:41] == original[-2][17:41]
    assert trailer[17:29] == "000001000005"
    assert all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))


def test_concession_schedule_rejects_unsupported_or_ambiguous_entries(remittance, concession):
    item = pagfor.SantanderScheduleInstruction(concession, "BANCO-42", "block")
    for entries, field in (
        ((replace(item, our_number=""),), "our_number"),
        ((replace(item, action="reschedule"),), "action"),
        ((replace(item, original_payment=replace(concession, our_number="OUTRO")),), "our_number"),
        ((item, replace(item, original_payment=replace(concession, payer_reference="OUTRA"))), "our_number"),
        ((item, concession), "payments"),
    ):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert result.errors[0].field == field


def test_concession_schedule_in_multilot_preserves_other_batch(remittance, concession):
    generator = pagfor.SantanderPagForGenerator()
    item = pagfor.SantanderScheduleInstruction(concession, "BANCO-42", "block")
    account_batch = remittance
    maintenance_batch = replace(remittance, payments=(item,))
    result = generator.generate_batches((account_batch, maintenance_batch))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][8:16] == "C2001031"
    assert rows[5][3:16] == "00021C2211010"
    assert rows[6][3:17] == "0002300001O510"
    assert rows[6][142:162] == "BANCO-42".ljust(20)
    assert rows[-1][17:29] == f"000002{len(rows):06d}"
