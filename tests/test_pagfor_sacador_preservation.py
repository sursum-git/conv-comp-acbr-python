from dataclasses import replace

import pytest

import pagfor
from pagfor import IdentifiedParty
from test_pagfor_banco_do_brasil import boleto, remittance
from test_pagfor_hsbc import BOLETO as HSBC_BOLETO, remittance as hsbc_remittance
from test_pagfor_inter import BOLETO as INTER_BOLETO, remittance as inter_remittance


SACADOR = IdentifiedParty("Sacador Teste", "11222333000181")
EXPECTED = "2011222333000181" + "SACADOR TESTE".ljust(40)


@pytest.mark.parametrize("pix", [False, True])
def test_inter_preserves_sacador_in_the_conventional_j52(pix):
    payment = replace(INTER_BOLETO, sacador_avalista=SACADOR,
                      pix_key="pix@teste.com" if pix else None, pix_txid="ABC123" if pix else None)
    result = pagfor.InterPagForGenerator().generate(inter_remittance(payment))
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert lines[3][131:187] == EXPECTED
    if pix:
        assert lines[4][131:210].rstrip() == "pix@teste.com"


def test_hsbc_preserves_sacador_in_inherited_conventional_j52():
    payment = replace(HSBC_BOLETO, sacador_avalista=SACADOR)
    result = pagfor.HsbcPagForGenerator().generate(hsbc_remittance(payment))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[3][131:187] == EXPECTED


@pytest.mark.parametrize("pix_key,pix_txid", [("pix@teste.com", "ABC123"), ("pix@teste.com", None), (None, "ABC123")])
@pytest.mark.parametrize("cancel", [False, True])
def test_bb_rejects_pix_with_sacador_instead_of_dropping_it(remittance, boleto, pix_key, pix_txid, cancel):
    item = replace(boleto, sacador_avalista=SACADOR, pix_key=pix_key, pix_txid=pix_txid)
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(item,)), cancel_scheduled=cancel)
    assert result.content is None
    assert result.errors[0].field == "sacador_avalista"
    assert result.errors[0].reference == item.payer_reference
