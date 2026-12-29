from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import darf, darf_simples, gps, remittance
from test_pagfor_santander_tax_return import n, read, z


ALPHA_CNPJ = "12ABC34501DE35"


@pytest.mark.parametrize("fixture,field,form", [
    ("gps", "contributor_id", "17"),
    ("darf", "taxpayer_tax_id", "16"),
    ("darf_simples", "taxpayer_tax_id", "18"),
])
def test_federal_alpha_cnpj_requires_explicit_compatibility(request, remittance, fixture, field, form):
    payment = replace(request.getfixturevalue(fixture), **{field: ALPHA_CNPJ})
    batch = replace(remittance, payments=(payment,))
    generator = pagfor.SantanderPagForGenerator()
    assert generator.generate(batch).errors
    result = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:16] == form + "030"
    assert rows[2][116:132] == "01" + ALPHA_CNPJ
    returned = read(n((117, "01"), (119, ALPHA_CNPJ), form=form), z(seq=2), form=form)
    assert returned.taxpayer_document == ALPHA_CNPJ
    assert not returned.is_settled


def test_profile_rejects_invalid_and_incompatible_modes(remittance, gps):
    generator = pagfor.SantanderPagForGenerator()
    batch = replace(remittance, payments=(replace(gps, contributor_id=ALPHA_CNPJ),))
    for options in ({"tax_profile": "unknown"},
                    {"tax_profile": "acbr_compatibility", "federal_tax_profile": "santander_010"}):
        assert generator.generate(batch, **options).errors[0].field == "tax_profile"
    malformed = replace(gps, contributor_id="12abc34501DE35")
    assert generator.generate(replace(remittance, payments=(malformed,)), tax_profile="acbr_compatibility").errors


@pytest.mark.parametrize("fixture", ["gps", "darf", "darf_simples"])
def test_compatibility_does_not_change_numeric_documents(request, remittance, fixture):
    batch = replace(remittance, payments=(request.getfixturevalue(fixture),))
    generator = pagfor.SantanderPagForGenerator()
    standard = generator.generate(batch)
    opt_in = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not standard.errors and not opt_in.errors
    assert standard.content == opt_in.content


def test_alpha_cnpj_in_multilot_and_maintenance(remittance, gps, darf):
    generator = pagfor.SantanderPagForGenerator()
    alpha_gps = replace(gps, contributor_id=ALPHA_CNPJ)
    alpha_darf = replace(darf, taxpayer_tax_id=ALPHA_CNPJ)
    lots = (replace(remittance, payments=(alpha_gps,)), replace(remittance, payments=(alpha_darf,)))
    result = generator.generate_batches(lots, tax_profile="acbr_compatibility")
    assert not result.errors
    assert [row[118:132] for row in result.content.decode("ascii").splitlines() if row[7] == "3"] == [ALPHA_CNPJ] * 2
    instruction = pagfor.SantanderTaxScheduleInstruction(alpha_darf, alpha_darf.our_number, "cancel")
    result = generator.generate(replace(remittance, payments=(instruction,)), tax_profile="acbr_compatibility")
    assert not result.errors
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[14:17] == "999" and detail[118:132] == ALPHA_CNPJ
