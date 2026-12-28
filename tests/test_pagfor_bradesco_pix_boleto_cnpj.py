"""CNPJ alfanumérico no cabeçalho e J52 Pix Bradesco, perfil ACBr."""

from dataclasses import replace

import pytest

from pagfor import IdentifiedParty
from test_pagfor_bradesco import boleto, generate, remittance


@pytest.mark.parametrize("key, txid", [("pix@example.com", None), ("pix.example.com/cob/42", "TX42")])
def test_qr_pix_preserves_cnpj_in_header_and_j52(remittance, boleto, key, txid):
    company_id, payer_id, beneficiary_id = "12ABC34501DE35", "23DEF45602FG42", "34GHI56703JK53"
    company = replace(remittance.company, tax_id=company_id)
    payment = replace(
        boleto, pix_key=key, pix_txid=txid,
        payer=IdentifiedParty("Pagador", payer_id),
        beneficiary=IdentifiedParty("Beneficiario", beneficiary_id),
    )
    result = generate(replace(remittance, company=company, payments=(payment,)))
    assert not result.errors
    header, batch, _, j52, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == "2" + company_id
    assert batch[17:32] == "2" + company_id
    assert j52[19:35] == "20" + payer_id
    assert j52[75:91] == "20" + beneficiary_id
    assert j52[131:] == key.ljust(79) + (txid or "").ljust(30)


@pytest.mark.parametrize("document", ["12abc34501DE35", "12ABC34501DE3X", "12ABC34501DÉ35"])
def test_qr_pix_rejects_invalid_cnpj_format(remittance, boleto, document):
    payment = replace(boleto, pix_key="pix@example.com", payer=IdentifiedParty("Pagador", document))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "payer.tax_id"
