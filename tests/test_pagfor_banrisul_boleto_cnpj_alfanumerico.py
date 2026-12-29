from dataclasses import replace

import pytest

import pagfor
from pagfor import BanrisulPagForGenerator, IdentifiedParty
from test_pagfor_banrisul import boleto, remittance
from test_pagfor_banrisul_account_return import a, b, batch, content
from test_pagfor_banrisul_boleto_cancellation import BARCODES, cancel
from test_pagfor_banrisul_boleto_return import j, read, supplement, z


@pytest.mark.parametrize("qr", [False, True])
def test_inclusion_accepts_alphanumeric_company_and_boleto_parties(remittance, boleto, qr):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    payer = replace(boleto.payer, tax_id="12ABC34501DE35")
    beneficiary = replace(boleto.beneficiary, tax_id="12DEF34501AB35")
    payment = replace(boleto, payer=payer, beneficiary=beneficiary)
    if qr:
        payment = replace(payment, barcode="", pix_key="financeiro@exemplo.com", pix_txid="TXID-AB1")
    else:
        payment = replace(payment, sacador_avalista=IdentifiedParty("Emissor", "12GHI34501JK35"))

    result = BanrisulPagForGenerator().generate(replace(remittance, company=company, payments=(payment,)))

    assert result.errors == ()
    header, batch, _, j52, *_ = result.content.decode("ascii").splitlines()
    assert header[18:32] == batch[18:32] == company.tax_id
    assert j52[19:35] == "20" + payer.tax_id
    assert j52[75:91] == "20" + beneficiary.tax_id
    if not qr:
        assert j52[131:147] == "20" + payment.sacador_avalista.tax_id


def test_conventional_cancellation_preserves_alphanumeric_j52(remittance, boleto):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    payer = replace(boleto.payer, tax_id=company.tax_id)
    beneficiary = replace(boleto.beneficiary, tax_id="12DEF34501AB35")
    payment = replace(boleto, barcode=BARCODES["041"][0], payer=payer, beneficiary=beneficiary)
    batch = replace(remittance, company=company, payments=(payment,))

    original = BanrisulPagForGenerator().generate(batch)
    cancellation = cancel(batch)

    assert original.errors == cancellation.errors == ()
    assert cancellation.content.decode("ascii").splitlines()[3] == original.content.decode("ascii").splitlines()[3]


@pytest.mark.parametrize("form", ["30", "47"])
def test_alphanumeric_return_remains_for_manual_review(form):
    pix_tail = ((132, "pix.exemplo.com/cobranca/123"),) if form == "47" else ()
    j52 = supplement((20, "2012ABC34501DE35"), (76, "2012DEF34501AB35"), *pix_tail)

    item = read(j(), j52, z(3), form=form)

    data = item.pix_j52 if form == "47" else item.j52
    assert data.payer.registration_number == "012ABC34501DE35"
    assert data.beneficiary.registration_number == "012DEF34501AB35"
    assert not item.is_settled


def _with_alphanumeric_origin(data):
    rows = data.split(b"\r\n")
    for index in (0, 1):
        row = bytearray(rows[index])
        row[18:32] = b"12ABC34501DE35"
        rows[index] = bytes(row)
    return b"\r\n".join(rows)


@pytest.mark.parametrize("reader", [pagfor.parse_banrisul_boleto_return, pagfor.parse_banrisul_return])
def test_alphanumeric_company_prevents_automatic_settlement_in_direct_and_mixed_boleto_returns(reader):
    ordinary = content(batch(j(), supplement(), z(3), form="30"))
    assert reader(ordinary, production=True, payment_file=True).batches[0].payments[0].is_settled

    parsed = reader(_with_alphanumeric_origin(ordinary), production=True, payment_file=True)

    assert parsed.batches[0].company_tax_id == "12ABC34501DE35"
    assert not parsed.batches[0].payments[0].is_settled


@pytest.mark.parametrize("reader", [pagfor.parse_banrisul_account_return, pagfor.parse_banrisul_return])
def test_alphanumeric_origin_or_beneficiary_prevents_automatic_settlement_in_account_returns(reader):
    ordinary = content(batch(a(), b(), z(3)))
    assert reader(ordinary, production=True, payment_file=True).batches[0].payments[0].is_settled

    origin = reader(_with_alphanumeric_origin(ordinary), production=True, payment_file=True)
    assert origin.batches[0].company_tax_id == "12ABC34501DE35"
    assert not origin.batches[0].payments[0].is_settled

    beneficiary_b = bytearray(b())
    beneficiary_b[17:32] = b"212DEF34501AB35"
    beneficiary = reader(content(batch(a(), bytes(beneficiary_b), z(3))), production=True, payment_file=True)
    assert beneficiary.batches[0].payments[0].beneficiary_document == "12DEF34501AB35"
    assert not beneficiary.batches[0].payments[0].is_settled
