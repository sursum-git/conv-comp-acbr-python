from dataclasses import replace

import pytest

from pagfor import SantanderPagForGenerator, SantanderScheduleInstruction
from test_pagfor_santander import remittance as account_remittance
from test_pagfor_santander_oct import remittance


@pytest.mark.parametrize("action,movement", (("block", "510"), ("unblock", "511")))
def test_oct_maintenance_preserves_original_and_physical_totals(remittance, action, movement):
    generator = SantanderPagForGenerator()
    original = generator.generate(remittance)
    assert not original.errors
    entry = SantanderScheduleInstruction(remittance.payments[0], "OCT-BANK-1", action,
                                         oct_maintenance_profile="structural")
    result = generator.generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    before, after = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert after[2] == before[2][:14] + movement + before[2][17:155] + "OCT-BANK-1".ljust(20) + before[2][175:]
    assert after[:2] + after[3:] == before[:2] + before[3:]


def test_oct_maintenance_rejects_unconfirmed_requests(remittance):
    generator = SantanderPagForGenerator()
    payment = remittance.payments[0]
    entry = SantanderScheduleInstruction(payment, "OCT-BANK-1", "block")
    for entries, field in (
        ((entry,), "original_payment"),
        ((replace(entry, oct_maintenance_profile="other"),), "oct_maintenance_profile"),
        ((replace(entry, oct_maintenance_profile="structural", action="cancel"),), "action"),
        ((replace(entry, oct_maintenance_profile="structural", our_number=""),), "our_number"),
        ((replace(entry, oct_maintenance_profile="structural"),) * 2, "our_number"),
        ((replace(entry, oct_maintenance_profile="structural"), payment), "payments"),
    ):
        result = generator.generate(replace(remittance, payments=entries))
        assert result.content is None and result.errors[0].field == field


def test_oct_maintenance_multilote_is_atomic_and_renumbers_lots(remittance):
    generator = SantanderPagForGenerator()
    first = SantanderScheduleInstruction(remittance.payments[0], "BANK-1", "block",
                                         oct_maintenance_profile="structural")
    second = replace(first, our_number="BANK-2", action="unblock")
    first_lot = replace(remittance, payments=(first,))
    second_lot = replace(remittance, payments=(second,))
    result = generator.generate_batches((first_lot, second_lot))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    details = [row for row in rows if row[7] == "3" and row[13] == "I"]
    assert [(row[3:7], row[8:13], row[14:17]) for row in details] == [
        ("0001", "00001", "510"), ("0002", "00001", "511"),
    ]
    assert rows[-1][17:29] == "000002000008"
    invalid = replace(second_lot, payments=(replace(second, action="cancel"),))
    assert generator.generate_batches((first_lot, invalid)).content is None


def test_oct_profile_is_rejected_for_non_oct(account_remittance):
    generator = SantanderPagForGenerator()
    entry = SantanderScheduleInstruction(account_remittance.payments[0], "BANK-1", "block",
                                         oct_maintenance_profile="structural")
    ordinary = generator.generate(replace(account_remittance, payments=(entry,)))
    payroll = generator.generate_payroll_maintenance(replace(account_remittance, payments=(entry,)))
    assert ordinary.errors[0].field == payroll.errors[0].field == "oct_maintenance_profile"
