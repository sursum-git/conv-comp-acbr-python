from dataclasses import replace

import pytest

from pagfor import BradescoPagForGenerator, IdentifiedParty, SicoobPagForGenerator
from test_pagfor_bradesco import boleto as bradesco_boleto, remittance as bradesco_remittance
from test_pagfor_sicoob import boleto as sicoob_boleto, remittance as sicoob_remittance


@pytest.mark.parametrize("bank", ("bradesco", "sicoob"))
@pytest.mark.parametrize("global_dda", (False, True))
def test_dda_j53_accepts_alphanumeric_company_and_aggregator(request, bank, global_dda):
    remittance = request.getfixturevalue(bank + "_remittance")
    boleto = request.getfixturevalue(bank + "_boleto")
    company_id = "AB345678000195"
    payer_id = "12ABC34501DE35"
    company = replace(remittance.company, tax_id=company_id)
    boleto = replace(boleto, payer=IdentifiedParty("Agregador", payer_id), dda_linked=not global_dda)
    generator = BradescoPagForGenerator() if bank == "bradesco" else SicoobPagForGenerator()
    result = generator.generate(replace(remittance, company=company, payments=(boleto,)), dda=global_dda)

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in rows)
    j52, j53 = rows[3:5]
    assert j52[17:19] == "52" and j53[17:19] == "53"
    assert j53[19:35] == "20" + company_id
    assert j52[19:35] == j53[75:91] == "20" + payer_id
    assert j53[8:13] == "00003"
