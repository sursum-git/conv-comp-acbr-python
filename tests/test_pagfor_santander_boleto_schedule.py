from dataclasses import replace

import pytest

import pagfor
from test_pagfor_santander import boleto, generate, qr, remittance


@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511"), ("cancel", "999")])
@pytest.mark.parametrize("bank,form", [("033", "30"), ("341", "31")])
def test_boleto_schedule_preserves_original_and_j52(remittance, boleto, action, movement, bank, form):
    payment = replace(boleto, barcode=bank + boleto.barcode[3:])
    original = generate(replace(remittance, payments=(payment,))).content.decode("ascii").splitlines()
    entry = pagfor.SantanderScheduleInstruction(payment, "RET-42", action)
    result = generate(replace(remittance, payments=(entry,)))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 6 and all(len(row) == 240 for row in rows)
    assert rows[1][8:16] == f"C20{form}030"
    assert rows[2] == original[2][:14] + movement + original[2][17:202] + "RET-42".ljust(20) + original[2][222:]
    assert rows[3:] == original[3:]
    assert rows[3][13:19] == "J 0052"


def test_boleto_schedule_rejects_mixed_duplicate_and_unsupported(remittance, boleto, qr):
    entry = pagfor.SantanderScheduleInstruction(boleto, "RET-42", "block")
    for entries, field in (
        ((entry, boleto), "payments"),
        ((entry, replace(entry, original_payment=replace(boleto, payer_reference="outro"))), "our_number"),
        ((replace(entry, our_number=""),), "our_number"),
        ((replace(entry, action="authorize"),), "action"),
        ((replace(entry, original_payment=qr),), "original_payment"),
        ((replace(entry, original_payment=replace(boleto, our_number="OTHER")),), "our_number"),
    ):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert result.errors[0].field == field
