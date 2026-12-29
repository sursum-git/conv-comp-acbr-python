from dataclasses import replace

import pytest

import pagfor
from test_pagfor_caixa import generate, gps, remittance
from test_pagfor_caixa_tax_return import file, n, z


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
def test_caixa_gps_extra_identifiers_are_written_and_returned_for_review(remittance, gps, kind, code):
    payment = replace(gps, contributor_type=kind, contributor_id="12345678901")
    generated = generate(replace(remittance, payments=(payment,)))
    assert not generated.errors
    detail = generated.content.decode("ascii").splitlines()[2]
    assert detail[116:134] == code + "00012345678901" + "17"

    returned = pagfor.parse_caixa_tax_return(
        file(n(form="17", p117=code, p119="00012345678901"), z(), form="17"), production=True,
    )
    result = returned.batches[0].payments[0]
    assert (result.guide.registration_type, result.guide.registration_number) == (code, "00012345678901")
    assert not result.is_settled


@pytest.mark.parametrize("number", ["", "0", "X123", "1" * 15])
def test_caixa_gps_rejects_empty_zero_nonnumeric_or_oversize_identifier(remittance, gps, number):
    payment = replace(gps, contributor_type="NIT_PIS_PASEP", contributor_id=number)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "contributor_id"
