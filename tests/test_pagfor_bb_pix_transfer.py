from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import IdentifiedParty, PagForGenerator, PixTransferPayment
from test_pagfor_banco_do_brasil import remittance


def pix(key, document="12345678901", **options):
    return PixTransferPayment(IdentifiedParty("Comércio Sul", document), date(2026, 12, 8), Decimal("123.45"),
                              "12345678901200001234", key, **options)


@pytest.mark.parametrize("key,doc,code", [
    ("+5511998765432", "12345678901", "001"), ("PagTo@Empresa.COM", "AB345678000195", "002"),
    ("Grupo@Empresa", "12345678901", "002"), ("grupo@Empresa.123", "12345678901", "002"),
    ("a"*69 + "@EMPRESA", "12345678901", "002"),
    ("12345678901", "12345678901", "003"), ("AB345678000195", "AB345678000195", "003"),
    ("123E4567-E89B-12D3-A456-426614174000", "12345678000195", "004"),
])
def test_bb_pix_ab_offsets(remittance, key, doc, code):
    item = pix(key, doc, pix_txid="Pedido42", ispb="12345678")
    result = PagForGenerator().generate(replace(remittance, payments=(item,)))
    assert not result.errors
    head, lot, a, b, tail, end = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (head, lot, a, b, tail, end))
    assert head[102:132] == "BANCO DO BRASIL SA".ljust(30) and head[163:166] == "003"
    assert lot[:17] == "00100011C2045003 " and lot[212:222] == "00000     "
    assert a[:43] == "0010001300001A000009" + "0"*8 + " " + "0"*12 + "  "
    assert a[43:93] == "COMERCIO SUL".ljust(30) + item.reference
    assert a[93:134] == "08122026BRL" + "0"*15 + f"{12345:015}"
    assert a[134:] == " "*20 + "0"*23 + " "*52 + "0"*11
    assert b[:32] == "0010001300002B" + code + ("1" if len(doc)==11 else "2") + doc.zfill(14)
    assert b[32:127] == "Pedido42".ljust(35) + " "*60
    assert b[127:226] == ("" if code == "003" else key.lower()).ljust(99)
    assert b[226:] == "00000012345678" and tail[17:41] == "000004" + f"{12345:018}"
    assert end[17:29] == "000001000006"


def test_bb_pix_group_controls(remittance):
    one = pix("+5511998765432")
    two = replace(one, reference="00000278901200009876", amount=Decimal("0.55"))
    data = replace(remittance, company=replace(remittance.company, tax_id="AB345678000195"),
                   payments=(one, two), test_mode=True)
    result = PagForGenerator().generate(data)
    assert not result.errors
    head, lot, a, b, a2, b2, tail, end = result.content.decode("ascii").splitlines()
    assert head[17:32] == lot[17:32] == "2AB345678000195" and head[50:52] == lot[50:52] == "TS"
    assert (a2[8:14], b2[8:14], b2[232:]) == ("00003A", "00004B", "00000000")
    assert tail[17:41] == "000006" + f"{12400:018}" and end[17:29] == "000001000008"
    bad = replace(two, reference="00000285432100000000")
    result = PagForGenerator().generate(replace(data, payments=(one, bad)))
    assert result.content is None and result.errors[0].field == "reference"


def test_bb_pix_uses_key_even_when_party_has_an_account(remittance):
    party = remittance.payments[0].beneficiary
    item = replace(pix("Chave@Exemplo.Com"), beneficiary=party)
    result = PagForGenerator().generate(replace(remittance, payments=(item,)))
    assert not result.errors
    a, b = result.content.decode("ascii").splitlines()[2:4]
    assert a[20:43] == "0"*8 + " " + "0"*12 + "  "
    assert b[17:32] == "1" + party.tax_id.zfill(14) and b[127:226] == "chave@exemplo.com".ljust(99)


@pytest.mark.parametrize("changes,field", [
    ({"pix_key":"https://example.com/a"}, "pix_key"), ({"pix_key":"12345678902"}, "pix_key"),
    ({"pix_key":"grupo@empresa..com"}, "pix_key"), ({"pix_key":"grupo@-empresa"}, "pix_key"),
    ({"pix_key":"a"*70 + "@empresa"}, "pix_key"),
    ({"reference":"FATURA-1"}, "reference"), ({"ispb":"1234"}, "ispb"),
    ({"pix_txid":"X"*36}, "pix_txid"), ({"message":"RECADO"}, "message"),
])
def test_bb_pix_reports_invalid_item(remittance, changes, field):
    invalid = replace(pix("pix@exemplo.com"), **changes)
    result = PagForGenerator().generate(replace(remittance, payments=(invalid,)))
    assert result.content is None and result.errors[0].field == field and result.errors[0].reference == invalid.reference


def test_bb_pix_separate_batch_and_schedule_limits(remittance):
    one = pix("+5511998765432")
    for mixed in ((one, remittance.payments[0]), (remittance.payments[0], one)):
        assert PagForGenerator().generate(replace(remittance, payments=mixed)).errors[0].field == "payments"
    for options in ({"cancel_scheduled":True}, {"cancel_concessions":True}):
        assert PagForGenerator().generate(replace(remittance, payments=(one,)), **options).content is None
    assert PagForGenerator().generate(replace(remittance, payments=(one,)*50000)).errors[0].field == "payments"
