"""Retornos estruturais fictícios do Sicredi legado."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_sicredi import boleto, generate, pix_transfer, remittance


def as_return(result, *, boleto=False):
    assert not result.errors, result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    if boleto:
        rows[1] = rows[1][:9] + b"01" + rows[1][11:]
    return b"\r\n".join(rows) + b"\r\n"


def test_account_return_preserves_name_and_pix_b_without_inventing_occurrences(remittance):
    original = remittance.payments[0]
    name = "FAVORECIDO NOME COMPLETO LONGO"
    payment = replace(original, beneficiary=replace(original.beneficiary, name=name))
    data = as_return(generate(replace(remittance, payments=(payment,))))
    batch, = pagfor.parse_sicredi_legacy_account_return(data).batches
    item, = batch.payments
    assert (batch.form, batch.version, item.beneficiary_name) == ("01", "042", name)
    assert not item.is_settled
    data = as_return(generate(replace(remittance, payments=(pix_transfer(),))))
    batch, = pagfor.parse_sicredi_legacy_account_return(data).batches
    item, = batch.payments
    assert batch.form == "45"
    assert item.complements[0].kind == "B" and item.complements[0].occurrences == ()
    assert "contato@example.com" in item.complements[0].raw_fields
    assert not item.is_settled


@pytest.mark.parametrize("bank,form", [("748", "30"), ("001", "31")])
def test_boleto_return_uses_service_01(remittance, boleto, bank, form):
    payment = replace(boleto, barcode=bank + boleto.barcode[3:])
    data = as_return(generate(replace(remittance, payments=(payment,))), boleto=True)
    batch, = pagfor.parse_sicredi_legacy_boleto_return(data).batches
    item, = batch.payments
    assert (batch.form, batch.version, item.payer_reference) == (form, "042", "REF-A")
    assert len(item.j52s) == 1 and item.j52s[0].occurrences == ()
    assert not item.is_settled


def test_pix_qr_return_preserves_complete_txid(remittance, boleto):
    txid = "a" * 20 + "ABCD123456"
    payment = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123", pix_txid=txid)
    data = as_return(generate(replace(remittance, payments=(payment,))), boleto=True)
    batch, = pagfor.parse_sicredi_legacy_boleto_return(data).batches
    item, = batch.payments
    assert batch.form == "47" and item.j52s == ()
    assert item.pix_j52s[0].pix_txid == txid
    assert item.complements[0].raw_occurrences == txid[-10:]
    assert item.complements[0].occurrences == () and not item.is_settled
    rows = data.splitlines()
    rows[1] = rows[1][:9] + b"03" + rows[1][11:]
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_legacy_boleto_return(b"\r\n".join(rows) + b"\r\n")
