from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicoob import darf, darf_simples, gps, remittance
from test_pagfor_sicoob_tax_return import batch, contents, n, z


CNPJ_ALFANUMERICO = "12ABC34501DE35"


@pytest.mark.parametrize("fixture,field,form", [
    ("gps", "contributor_id", "17"),
    ("darf", "taxpayer_tax_id", "16"),
    ("darf_simples", "taxpayer_tax_id", "18"),
])
def test_cnpj_alfanumerico_exige_compatibilidade_acbr(request, remittance, fixture, field, form):
    payment = replace(request.getfixturevalue(fixture), **{field: CNPJ_ALFANUMERICO})
    single = replace(remittance, payments=(payment,))
    generator = pagfor.SicoobPagForGenerator()
    assert generator.generate(single).errors
    result = generator.generate(single, tax_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "22" + form + "012"
    assert rows[2][116:132] == "01" + CNPJ_ALFANUMERICO
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((119, CNPJ_ALFANUMERICO), form=form), z(), form=form)), production=True,
    ).batches[0].payments[0]
    assert returned.guide.registration_number == CNPJ_ALFANUMERICO
    assert not returned.is_settled


@pytest.mark.parametrize("fixture", ["gps", "darf", "darf_simples"])
def test_perfil_preserva_bytes_das_guias_numericas(request, remittance, fixture):
    single = replace(remittance, payments=(request.getfixturevalue(fixture),))
    generator = pagfor.SicoobPagForGenerator()
    normal = generator.generate(single)
    compatibility = generator.generate(single, tax_profile="acbr_compatibility")
    assert not normal.errors and not compatibility.errors
    assert normal.content == compatibility.content


def test_cnpj_alfanumerico_multilote_e_formato_invalido(remittance, gps, darf):
    first = replace(remittance, payments=(replace(gps, contributor_id=CNPJ_ALFANUMERICO),))
    second = replace(remittance, payments=(replace(darf, taxpayer_tax_id=CNPJ_ALFANUMERICO),))
    generator = pagfor.SicoobPagForGenerator()
    result = generator.generate_batches((first, second), tax_profile="acbr_compatibility")
    assert not result.errors
    details = [line for line in result.content.decode("ascii").splitlines() if line[7] == "3"]
    assert [line[118:132] for line in details] == [CNPJ_ALFANUMERICO, CNPJ_ALFANUMERICO]

    malformed = replace(gps, contributor_id="12abc34501DE35")
    invalid = generator.generate(replace(remittance, payments=(malformed,)), tax_profile="acbr_compatibility")
    assert invalid.content is None and invalid.errors[0].field == "contributor_id"
