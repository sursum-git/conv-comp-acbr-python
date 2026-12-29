"""Manutenção estrutural de N5–N7 no perfil FEBRABAN Bradesco."""

from dataclasses import replace
from datetime import date

import pytest

from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction
from test_pagfor_bradesco_vehicle_taxes import _remittance, ipva, dpvat, licensing  # noqa: F401


@pytest.mark.parametrize("name", ["ipva", "dpvat", "licensing"])
@pytest.mark.parametrize("action,movement", [("cancel", "999"), ("reschedule", "519")])
def test_vehicle_tax_maintenance_preserves_original_fields(request, name, action, movement):
    guide = request.getfixturevalue(name)
    new_date = date(2027, 1, 4) if action == "reschedule" else None
    command = BradescoScheduleInstruction(guide, "RET-001", action, new_date)
    generator = BradescoPagForGenerator()
    original = generator.generate(_remittance(guide), tax_profile="febraban_compatibility")
    request_file = _remittance(command)
    assert generator.generate(request_file, tax_profile="febraban_compatibility").errors
    result = generator.generate(request_file, tax_profile="febraban_compatibility",
                                tax_reschedule_profile="acbr_compatibility")
    assert not original.errors and not result.errors
    old = original.content.decode("ascii").splitlines()
    new = result.content.decode("ascii").splitlines()
    expected = old[2][:14] + movement + old[2][17:37] + "RET-001".ljust(20) + old[2][57:]
    if new_date:
        expected = expected[:87] + "04012027" + expected[95:]
    assert new[2] == expected
    assert new[3:] == old[3:]


def test_rejects_invalid_commands_and_duplicate_numbers_across_batches(ipva):
    generator = BradescoPagForGenerator()
    opts = {"tax_profile": "febraban_compatibility", "tax_reschedule_profile": "acbr_compatibility"}
    command = BradescoScheduleInstruction(ipva, "RET-001", "reschedule", date(2027, 1, 4))
    for change in ({"our_number": ""}, {"new_payment_date": None}, {"action": "block"}):
        result = generator.generate(_remittance(replace(command, **change)), **opts)
        assert result.content is None and result.errors
        assert result.errors[0].reference == ipva.payer_reference
    duplicate = (_remittance(command), _remittance(replace(command, action="cancel", new_payment_date=None)))
    result = generator.generate_batches(duplicate, **opts)
    assert result.content is None and result.errors[0].field == "our_number"


def test_mixed_vehicle_forms_keep_independent_batches(ipva, dpvat):
    first = BradescoScheduleInstruction(ipva, "RET-001", "reschedule", date(2027, 1, 4))
    second = BradescoScheduleInstruction(dpvat, "RET-002", "cancel")
    result = BradescoPagForGenerator().generate_batches(
        (_remittance(first), _remittance(second)), tax_profile="febraban_compatibility",
        tax_reschedule_profile="acbr_compatibility",
    )
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[11:13] for row in rows if row[7] == "1"] == ["25", "27"]
    assert [row[14:17] for row in rows if row[7] == "3"] == ["519", "999"]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


def test_maintenance_rejects_existing_number_in_original(ipva):
    command = BradescoScheduleInstruction(replace(ipva, our_number="OLD"), "RET-001", "cancel")
    result = BradescoPagForGenerator().generate(_remittance(command), tax_profile="febraban_compatibility",
                                                 tax_reschedule_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "our_number"
