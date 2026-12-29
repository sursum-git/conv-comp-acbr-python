from dataclasses import replace

import pytest

from pagfor import SantanderPagForGenerator, SantanderScheduleInstruction, parse_santander_concession_return, parse_santander_return
from test_pagfor_santander import fgts, remittance


@pytest.mark.parametrize("revenue", ("418", "604"))
@pytest.mark.parametrize("action,movement", (("block", "510"), ("unblock", "511")))
def test_fgts_maintenance_preserves_w1_and_totals(remittance, fgts, revenue, action, movement):
    payment = replace(fgts, revenue_code=revenue)
    generator = SantanderPagForGenerator()
    original = generator.generate(replace(remittance, payments=(payment,)))
    assert not original.errors
    instruction = SantanderScheduleInstruction(payment, "BANK-FGTS-1", action,
                                               fgts_maintenance_profile="structural")
    result = generator.generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    before, after = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert after[2] == before[2][:14] + movement + before[2][17:142] + "BANK-FGTS-1".ljust(20) + before[2][162:]
    assert after[:2] + after[3:] == before[:2] + before[3:]
    assert after[3][13:16] == "W19" and len(after[3]) == 240

    # Synthetic structural return: the original W1 remains available for review.
    after[0] = after[0][:142] + "2" + after[0][143:]
    returned = ("\r\n".join(after) + "\r\n").encode("ascii")
    for reader in (parse_santander_concession_return, parse_santander_return):
        item = reader(returned, production=True).batches[0].payments[0]
        assert item.raw_w_complements == (before[3],)
        assert item.our_number == "BANK-FGTS-1"
        assert not item.is_settled


def test_fgts_maintenance_requires_explicit_profile_and_rejects_duplicates(remittance, fgts):
    generator = SantanderPagForGenerator()
    entry = SantanderScheduleInstruction(fgts, "BANK-FGTS-1", "block")
    structural = replace(entry, fgts_maintenance_profile="structural")
    for entries, field in (
        ((entry,), "original_payment"),
        ((replace(entry, fgts_maintenance_profile="other"),), "fgts_maintenance_profile"),
        ((replace(structural, action="cancel"),), "action"),
        ((replace(structural, our_number=""),), "our_number"),
        ((structural, structural), "our_number"),
        ((structural, fgts), "payments"),
    ):
        result = generator.generate(replace(remittance, payments=entries))
        assert result.content is None and result.errors[0].field == field


def test_fgts_maintenance_multilote_atomic_and_physical_sequence(remittance, fgts):
    generator = SantanderPagForGenerator()
    first = SantanderScheduleInstruction(fgts, "BANK-1", "block", fgts_maintenance_profile="structural")
    second = replace(first, our_number="BANK-2", action="unblock")
    lot1, lot2 = replace(remittance, payments=(first,)), replace(remittance, payments=(second,))
    result = generator.generate_batches((lot1, lot2))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    details = [row for row in rows if row[7] == "3"]
    assert [(row[3:7], row[8:14]) for row in details] == [
        ("0001", "00001O"), ("0001", "00002W"), ("0002", "00001O"), ("0002", "00002W"),
    ]
    assert rows[-1][17:29] == "000002000010"
    invalid = replace(lot2, payments=(replace(second, action="cancel"),))
    assert generator.generate_batches((lot1, invalid)).content is None


def test_fgts_profile_is_rejected_for_non_fgts(remittance):
    payment = remittance.payments[0]
    entry = SantanderScheduleInstruction(payment, "BANK-1", "block", fgts_maintenance_profile="structural")
    generator = SantanderPagForGenerator()
    ordinary = generator.generate(replace(remittance, payments=(entry,)))
    payroll = generator.generate_payroll_maintenance(replace(remittance, payments=(entry,)))
    assert ordinary.errors[0].field == payroll.errors[0].field == "fgts_maintenance_profile"
