from dataclasses import replace

import pagfor
import pytest

from test_pagfor_bradesco import darf, darf_simples, gps, remittance, segment5
from test_pagfor_bradesco_tax_return import n, read, z
from test_pagfor_bradesco_tax_segment_b import tax_segment_b


CNPJ_ALFANUMERICO = "12ABC34501DE35"


@pytest.mark.parametrize("fixture,field,form", [
    ("gps", "contributor_id", "17"),
    ("darf", "taxpayer_tax_id", "16"),
    ("darf_simples", "taxpayer_tax_id", "18"),
])
def test_cnpj_alfanumerico_em_n1_n2_n3(request, remittance, fixture, field, form):
    payment = replace(request.getfixturevalue(fixture), **{field: CNPJ_ALFANUMERICO})
    batch = replace(remittance, payments=(payment,))
    generator = pagfor.BradescoPagForGenerator()
    assert generator.generate(batch).errors
    result = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not result.errors
    records = result.content.decode("ascii").splitlines()
    assert records[1][9:16] == "22" + form + "012"
    assert records[2][116:134] == "01" + CNPJ_ALFANUMERICO + form
    returned = read(n(form, (117, "01"), (119, CNPJ_ALFANUMERICO)), z(), form=form)
    assert returned.guide.registration_number == CNPJ_ALFANUMERICO
    assert not returned.is_settled


@pytest.mark.parametrize("fixture", ["gps", "darf", "darf_simples"])
def test_perfil_nao_altera_guia_numerica(request, remittance, fixture):
    batch = replace(remittance, payments=(request.getfixturevalue(fixture),))
    generator = pagfor.BradescoPagForGenerator()
    normal = generator.generate(batch)
    compat = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not normal.errors and not compat.errors
    assert normal.content == compat.content


def test_cancelamento_multilote_e_opcoes_invalidas(remittance, gps, darf, darf_simples):
    generator = pagfor.BradescoPagForGenerator()
    payments = (replace(gps, contributor_id=CNPJ_ALFANUMERICO),
                replace(darf, taxpayer_tax_id=CNPJ_ALFANUMERICO),
                replace(darf_simples, taxpayer_tax_id=CNPJ_ALFANUMERICO))
    lots = tuple(replace(remittance, payments=(p,)) for p in payments)
    result = generator.generate_batches(lots, tax_profile="acbr_compatibility")
    assert not result.errors
    details = [r for r in result.content.decode("ascii").splitlines() if r[7] == "3"]
    assert [r[118:132] for r in details] == [CNPJ_ALFANUMERICO] * 3
    for p in payments:
        instruction = pagfor.BradescoScheduleInstruction(p, "123456", "cancel")
        result = generator.generate(replace(remittance, payments=(instruction,)), tax_profile="acbr_compatibility")
        assert not result.errors
        detail = result.content.decode("ascii").splitlines()[2]
        assert detail[14:17] == "999" and detail[118:132] == CNPJ_ALFANUMERICO
    malformed = replace(gps, contributor_id="12abc34501DE35")
    assert generator.generate(replace(remittance, payments=(malformed,)), tax_profile="acbr_compatibility").errors
    assert generator.generate(lots[0], tax_profile="unknown").errors[0].field == "tax_profile"
    assert generator.generate(lots[0], tax_profile="acbr_compatibility", darj_profile="acbr_compatibility").errors[0].field == "tax_profile"


def test_complementos_de_guia_e_w(remittance, darf, segment5):
    payment = replace(darf, taxpayer_tax_id=CNPJ_ALFANUMERICO)
    generator = pagfor.BradescoPagForGenerator()
    for wrapped, expected in ((pagfor.BradescoTaxSegmentBPayment(payment, (tax_segment_b(),)), "B"),
                              (pagfor.BradescoSegment5Payment(payment, segment5), "5")):
        result = generator.generate(replace(remittance, payments=(wrapped,)), tax_profile="acbr_compatibility")
        assert not result.errors
        details = [r for r in result.content.decode("ascii").splitlines() if r[7] == "3"]
        assert [r[13] for r in details] == ["N", expected]
        assert details[0][118:132] == CNPJ_ALFANUMERICO
    adapter = pagfor.AcbrInformativeWGenerator(generator)
    result = adapter.generate(replace(remittance, payments=(payment,)),
                              information=((pagfor.AcbrInformativeW(1, "1", "Complemento"),),),
                              tax_profile="acbr_compatibility")
    assert not result.errors
    assert [r[13] for r in result.content.decode("ascii").splitlines() if r[7] == "3"] == ["N", "W"]
