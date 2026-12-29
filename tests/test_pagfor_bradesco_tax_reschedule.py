"""Reagendamento estrutural N1 a N4 por compatibilidade ACBr."""

from dataclasses import replace
from datetime import date

import pytest

from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction
from test_pagfor_bradesco import remittance, gps, darf, darf_simples, gare_sp  # noqa: F401


@pytest.mark.parametrize("name", ["gps", "darf", "darf_simples", "gare_sp"])
def test_tax_reschedule_preserves_the_original_guide_and_requires_explicit_profile(remittance, request, name):
    generator = BradescoPagForGenerator()
    payment = request.getfixturevalue(name)
    original = replace(remittance, payments=(payment,))
    instruction = BradescoScheduleInstruction(payment, "RET-001", "reschedule", date(2027, 1, 4))
    command = replace(remittance, payments=(instruction,))
    assert generator.generate(command).errors[0].field == "action"
    before = generator.generate(original)
    result = generator.generate(command, tax_reschedule_profile="acbr_compatibility")
    assert not before.errors and not result.errors
    old = before.content.decode("ascii").splitlines()
    new = result.content.decode("ascii").splitlines()
    assert new[2] == old[2][:14] + "519" + old[2][17:37] + "RET-001".ljust(20) + old[2][57:87] + "04012027" + old[2][95:]
    assert new[3:] == old[3:]


def test_tax_reschedule_rejects_invalid_identity_date_and_duplicate_atomically(remittance, gps):
    generator = BradescoPagForGenerator()
    command = BradescoScheduleInstruction(gps, "RET-001", "reschedule", date(2027, 1, 4))
    for changes, field in (({"our_number": ""}, "our_number"), ({"new_payment_date": None}, "new_payment_date")):
        result = generator.generate(replace(remittance, payments=(replace(command, **changes),)),
                                    tax_reschedule_profile="acbr_compatibility")
        assert result.content is None and result.errors[0].field == field
    repeated = generator.generate(replace(remittance, payments=(command, command)),
                                  tax_reschedule_profile="acbr_compatibility")
    assert repeated.content is None and repeated.errors[0].field == "our_number"
    invalid = generator.generate(replace(remittance, payments=(command,)), tax_reschedule_profile="other")
    assert invalid.content is None and invalid.errors[0].field == "tax_reschedule_profile"


@pytest.mark.parametrize("name", ["gps", "darf", "darf_simples", "gare_sp"])
def test_tax_reschedule_does_not_discard_a_number_in_the_original_guide(remittance, request, name):
    payment = replace(request.getfixturevalue(name), our_number="ORIGINAL")
    command = BradescoScheduleInstruction(payment, "RET-001", "reschedule", date(2027, 1, 4))
    result = BradescoPagForGenerator().generate(replace(remittance, payments=(command,)),
                                                 tax_reschedule_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "our_number"


def test_tax_reschedule_multibatch_uses_each_tax_form(remittance, gps, darf):
    generator = BradescoPagForGenerator()
    commands = tuple(replace(remittance, payments=(BradescoScheduleInstruction(
        payment, number, "reschedule", date(2027, 1, 4)),))
        for payment, number in ((gps, "MESMO"), (darf, "MESMO")))
    result = generator.generate_batches(commands, tax_reschedule_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[11:13] for row in rows if row[7] == "1"] == ["17", "16"]
    assert [row[14:17] for row in rows if row[7] == "3"] == ["519", "519"]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


def test_tax_reschedule_rejects_duplicate_instruction_in_same_tax_form_across_batches(remittance, gps):
    generator = BradescoPagForGenerator()
    first = BradescoScheduleInstruction(gps, "RET-001", "reschedule", date(2027, 1, 4))
    second = BradescoScheduleInstruction(gps, "RET-001", "cancel")
    batches = (replace(remittance, payments=(first,)), replace(remittance, payments=(second,)))
    result = generator.generate_batches(batches, tax_reschedule_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "our_number"
