from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicoob import generate, gps, remittance
from test_pagfor_sicoob_tax_return import batch, contents, n, z


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
def test_gps_sicoob_identifiers_are_written_and_retained_for_review(remittance, gps, kind, code):
    payment = replace(gps, contributor_type=kind, contributor_id="12345678901")
    result = generate(replace(remittance, payments=(payment,)))
    assert not result.errors
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[116:134] == code + "00012345678901" + "17"

    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((117, code), (119, "00012345678901")), z())), production=True,
    )
    item, = returned.batches[0].payments
    assert (item.guide.registration_type, item.guide.registration_number) == (code, "00012345678901")
    assert item.is_settled is False


@pytest.mark.parametrize("identifier", ["", "0", "X123", "1" * 15])
def test_gps_sicoob_rejects_invalid_non_cpf_identifiers(remittance, gps, identifier):
    payment = replace(gps, contributor_type="NIT_PIS_PASEP", contributor_id=identifier)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "contributor_id"
