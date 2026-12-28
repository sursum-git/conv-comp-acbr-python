"""Retornos estruturais Inter 103/000 produzidos a partir de remessas fictícias."""

from dataclasses import replace
from decimal import Decimal

import pagfor
import pytest

from pagfor import parse_inter_legacy_account_return, parse_inter_legacy_boleto_return
from test_pagfor_inter import ACCOUNT, BOLETO, generate, remittance


def as_return(result):
    assert not result.errors, result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return b"\r\n".join(rows) + b"\r\n"


def test_legacy_account_retains_c_and_rejects_current_profile():
    payment = pagfor.AcbrSupplierSegmentCPayment(
        ACCOUNT, (pagfor.Cnab240Retention(income_tax=Decimal("1.23")),),
    )
    data = as_return(generate(remittance(payment)))
    returned = parse_inter_legacy_account_return(data)
    assert (returned.bank_code, returned.file_version, returned.batches[0].version) == ("077", "103", "000")
    item, = returned.batches[0].payments
    assert [c.kind for c in item.complements] == ["B", "C"]
    assert item.retentions[0].income_tax == Decimal("1.23")
    assert not item.is_settled
    with pytest.raises(ValueError):
        pagfor.parse_inter_account_return(data)
    rows = data.splitlines()
    rows[0] = rows[0][:163] + b"107" + rows[0][166:]
    with pytest.raises(ValueError):
        parse_inter_legacy_account_return(b"\r\n".join(rows) + b"\r\n")


@pytest.mark.parametrize("form, barcode", [("30", "077"), ("31", "341")])
def test_legacy_conventional_boleto(form, barcode):
    payment = replace(BOLETO, barcode=barcode + BOLETO.barcode[3:])
    data = as_return(generate(remittance(payment)))
    batch, = parse_inter_legacy_boleto_return(data).batches
    assert (batch.form, batch.version) == (form, "000")
    item, = batch.payments
    assert item.payer_reference == "FAT-01" and len(item.j52s) == 1
    assert not item.is_settled
    with pytest.raises(ValueError):
        pagfor.parse_inter_boleto_return(data)


def test_legacy_pix_j52_keeps_full_txid_without_interpreting_its_tail_as_occurrences():
    txid = "A" * 20 + "AB-CD12345"
    payment = replace(BOLETO, pix_key="pix.exemplo.com/cobranca/123", pix_txid=txid)
    data = as_return(generate(remittance(payment)))
    batch, = parse_inter_legacy_boleto_return(data).batches
    item, = batch.payments
    assert batch.form == "47" and len(item.j52s) == len(item.pix_j52s) == 1
    assert item.pix_j52s[0].pix_txid == txid
    assert item.complements[1].occurrences == ()
    assert item.complements[1].raw_occurrences == txid[-10:]
    assert not item.is_settled


def test_legacy_return_rejects_bad_record_count():
    rows = as_return(generate(remittance(BOLETO))).splitlines()
    rows[-1] = rows[-1][:23] + b"000001" + rows[-1][29:]
    with pytest.raises(ValueError):
        parse_inter_legacy_boleto_return(b"\r\n".join(rows) + b"\r\n")
