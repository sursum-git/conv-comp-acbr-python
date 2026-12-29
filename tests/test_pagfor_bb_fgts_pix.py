from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import IdentifiedParty, PagForGenerator, parse_bb_boleto_return, parse_bb_return
from pagfor_bb_return_fixtures import contents
from test_pagfor_banco_do_brasil import boleto, remittance
from test_pagfor_bb_boleto_tax_return import boleto as retorno_j, j52, lot


@pytest.fixture
def fgts_pix(remittance, boleto):
    return replace(
        boleto, barcode="", beneficiary_name="Caixa Economica Federal",
        beneficiary=IdentifiedParty("Caixa Economica Federal", "00360305000104"),
        payer=IdentifiedParty(remittance.company.name, remittance.company.tax_id),
        pix_key="pix.example.com/fgts/guia-123", pix_txid=None,
    )


@pytest.mark.parametrize("barcode", ["", " " * 44, "0" * 44])
@pytest.mark.parametrize("cancel", [False, True])
def test_bb_fgts_pix_j_and_j52(remittance, fgts_pix, barcode, cancel):
    payment = replace(fgts_pix, barcode=barcode)
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)), cancel_scheduled=cancel)
    assert result.errors == ()
    header, batch, j, j52_row, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, j, j52_row, subtotal, trailer))
    assert batch[:17] == "00100011C9847003 "
    assert j[8:17] == "00001J" + ("999" if cancel else "000")
    assert j[17:61] == "0" * 44
    assert j52_row[8:19] == "00002J " + ("99" if cancel else "00") + "52"
    assert j52_row[76:91] == "000360305000104"
    assert j52_row[131:210] == payment.pix_key.ljust(79)
    assert j52_row[210:240] == " " * 30
    assert subtotal[17:41] == "000004000000000000009623"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("cancel", [False, True])
def test_bb_fgts_pix_accepts_alphanumeric_company_cnpj(remittance, fgts_pix, cancel):
    document = "12ABC34501DE35"
    company = replace(remittance.company, tax_id=document)
    payment = replace(fgts_pix, payer=replace(fgts_pix.payer, tax_id=document))

    result = PagForGenerator().generate(replace(remittance, company=company, payments=(payment,)),
                                        cancel_scheduled=cancel)

    assert result.errors == ()
    header, batch, j, j52_row, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "2" + document
    assert j[14:17] == ("999" if cancel else "000")
    assert j52_row[19:35] == "20" + document
    assert j52_row[76:91] == "000360305000104"


@pytest.mark.parametrize("field,value,expected", [
    ("pix_txid", "X123", "pix_txid"),
    ("pix_key", "destino@example.com", "pix_key"),
    ("pix_key", "https://pix.example.com/fgts/123", "pix_key"),
    ("payment_amount", Decimal("0.01"), "payment_amount"),
    ("beneficiary", IdentifiedParty("Outra empresa", "12345678000195"), "beneficiary.tax_id"),
    ("payer", IdentifiedParty("Outro pagador", "12345678000195"), "payer.tax_id"),
    ("sacador_avalista", IdentifiedParty("Avalista", "12345678000195"), "sacador_avalista"),
])
def test_bb_fgts_pix_rejects_unsupported_data(remittance, fgts_pix, field, value, expected):
    result = PagForGenerator().generate(replace(remittance, payments=(replace(fgts_pix, **{field: value}),)))
    assert result.content is None
    assert result.errors[0].field == expected


@pytest.mark.parametrize("reverse", [False, True])
def test_bb_fgts_pix_cannot_share_batch_with_boleto(remittance, fgts_pix, boleto, reverse):
    entries = (boleto, fgts_pix) if reverse else (fgts_pix, boleto)
    result = PagForGenerator().generate(replace(remittance, payments=entries))
    assert result.content is None
    assert result.errors[0].field == "barcode"


@pytest.mark.parametrize("reader", [parse_bb_boleto_return, parse_bb_return])
def test_bb_fgts_pix_return_is_for_review(reader):
    j = bytearray(retorno_j())
    j[17:61] = b"0" * 44
    complement = j52(extra="pix.example.com/fgts/guia-123".ljust(79) + " " * 30)
    payment = reader(contents(lot(bytes(j), complement, form="47"), stage="PROCESSAMEJ")).batches[0].payments[0]
    assert payment.is_settled is False
    assert payment.j52.pix_location == "pix.example.com/fgts/guia-123"
    assert payment.j52.pix_txid == ""
    assert payment.j52.sacador_avalista is None


@pytest.mark.parametrize("reader", [parse_bb_boleto_return, parse_bb_return])
@pytest.mark.parametrize("form", ["31", "47"])
def test_bb_pix_return_with_alphanumeric_payer_stays_for_review(reader, form):
    j = bytearray(retorno_j())
    if form == "47":
        j[17:61] = b"0" * 44
    complement = bytearray(j52(extra="pix.example.com/fgts/guia-123".ljust(79) + " " * 30))
    complement[19:35] = b"2012ABC34501DE35"
    rows = contents(lot(bytes(j), bytes(complement), form=form), stage="PROCESSAMEJ").splitlines()
    for index in (0, 1):
        rows[index] = rows[index][:17] + b"212ABC34501DE35" + rows[index][32:]

    payment = reader(b"\r\n".join(rows) + b"\r\n").batches[0].payments[0]

    assert payment.j52.payer.registration_number == "012ABC34501DE35"
    assert payment.is_settled is False
