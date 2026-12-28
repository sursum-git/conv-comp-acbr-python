"""Manutenção estrutural N3/N4 Santander, com guias fictícias."""

from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import darf_simples, remittance
from test_pagfor_santander_gare_sp import gare_sp


@pytest.mark.parametrize(("fixture", "form", "action", "movement"), [
    ("darf_simples", "18", "block", "510"),
    ("gare_sp", "22", "unblock", "511"),
    ("gare_sp", "22", "cancel", "999"),
])
def test_historical_schedule_preserves_original_guide(remittance, request, fixture, form, action, movement):
    payment = replace(request.getfixturevalue(fixture), our_number="")
    generator = pagfor.SantanderPagForGenerator()
    original = generator.generate(replace(remittance, payments=(payment,)))
    instruction = pagfor.SantanderTaxScheduleInstruction(payment, "RET-123", action, acbr_compatibility=True)
    result = generator.generate(replace(remittance, payments=(instruction,)))

    assert not original.errors and not result.errors
    old, new = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert new[1][8:16] == "C22" + form + "030"
    assert new[2] == old[2][:14] + movement + old[2][17:37] + "RET-123".ljust(20) + old[2][57:]
    assert new[-2:] == old[-2:]
    assert all(len(row) == 240 for row in new)


def test_historical_profile_requires_opt_in_and_matching_bank_number(remittance, gare_sp):
    payment = replace(gare_sp, our_number="OUTRO")
    generator = pagfor.SantanderPagForGenerator()
    without_opt_in = pagfor.SantanderTaxScheduleInstruction(payment, "RET-123", "cancel")
    mismatch = replace(without_opt_in, acbr_compatibility=True)
    assert generator.generate(replace(remittance, payments=(without_opt_in,))).errors[0].field == "original_payment"
    result = generator.generate(replace(remittance, payments=(mismatch,)))
    assert result.content is None and result.errors[0].field == "our_number"


def test_historical_schedule_can_compose_batches_without_mixing_forms(remittance, gare_sp, darf_simples):
    generator = pagfor.SantanderPagForGenerator()
    gare = pagfor.SantanderTaxScheduleInstruction(replace(gare_sp, our_number=""), "RET-GARE", "cancel", True)
    simples = pagfor.SantanderTaxScheduleInstruction(replace(darf_simples, our_number=""), "RET-SIMP", "cancel", True)
    result = generator.generate_batches((replace(remittance, payments=(gare,)), replace(remittance, payments=(simples,))))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert (rows[1][11:16], rows[4][11:16], rows[-1][17:29]) == ("22030", "18030", "000002000008")
    mixed = generator.generate(replace(remittance, payments=(gare, simples)))
    assert mixed.content is None and mixed.errors[0].field == "payments"
