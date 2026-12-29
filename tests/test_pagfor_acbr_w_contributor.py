from dataclasses import replace

import pagfor
import pytest

from test_pagfor_banrisul import remittance as banrisul_remittance, darf as banrisul_darf
from test_pagfor_caixa import remittance as caixa_remittance, darf as caixa_darf
from test_pagfor_santander import remittance as santander_remittance, darf as santander_darf


@pytest.mark.parametrize("bank,generator", [
    ("banrisul", pagfor.BanrisulPagForGenerator),
    ("caixa", pagfor.CaixaPagForGenerator),
    ("santander", pagfor.SantanderPagForGenerator),
])
def test_w_with_alternative_contributor_other_banks(request, bank, generator):
    remittance = request.getfixturevalue(bank + "_remittance")
    darf = request.getfixturevalue(bank + "_darf")
    payment = pagfor.DarfContributorPayment(replace(darf, taxpayer_tax_id=""), "CEI", "123")
    remit = replace(remittance, payments=(payment,))
    native = (generator(pagfor.CaixaPagForConfig(transmission_parameter="07", environment="T"))
              if bank == "caixa" else generator())
    adapter = pagfor.AcbrInformativeWGenerator(native)
    result = adapter.generate(remit, information=((pagfor.AcbrInformativeW(1, "1", "Complemento"),),))
    assert result.errors == ()
    details = [row for row in result.content.decode("ascii").splitlines() if row[7] == "3"]
    assert [row[13] for row in details] == ["N", "W"]
