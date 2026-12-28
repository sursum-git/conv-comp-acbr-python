"""Complementos B tributários BB em compatibilidade com o escritor ACBr."""

from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import contents, record, w, z
from test_pagfor_banco_do_brasil import darf, darf_simples, darj, dpvat, gare_sp, gps, ipva, licensing, remittance
from test_pagfor_bb_boleto_tax_return import lot, tax


@pytest.fixture
def segment():
    address = pagfor.PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP")
    return pagfor.AcbrSupplierSegmentB("11222333000181", address, document_code="GUIA-1")


@pytest.mark.parametrize("name", ("gps", "darf", "darf_simples", "gare_sp", "darj", "ipva", "dpvat", "licensing"))
def test_tax_b_supports_each_converted_n(remittance, segment, name, request):
    guide = request.getfixturevalue(name)
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(pagfor.BBTaxSegmentBPayment(guide, (segment,)),)))
    assert not result.errors
    assert [row[13:14] for row in result.content.splitlines()[2:-2]] == [b"N", b"B"]


def test_tax_b_and_w_preserve_sequence_and_amount(remittance, darf, segment):
    generator = pagfor.PagForGenerator()
    entry = pagfor.BBTaxSegmentBPayment(darf, (segment, replace(segment, document_code="GUIA-2")))
    entry = pagfor.BBPaymentWithComplementaryInformation(entry, (pagfor.BBComplementaryInformation("1", "Info"),))
    result = generator.generate(replace(remittance, payments=(entry, darf)))
    baseline = generator.generate(replace(remittance, payments=(darf, darf)))
    assert not result.errors and not baseline.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001N", "00002B", "00003B", "00004W", "00005N"]
    assert rows[3][17:32] == "2" + segment.tax_id
    assert rows[3][210:225] == "GUIA-1".ljust(15)
    assert rows[-2][23:41] == baseline.content.decode("ascii").splitlines()[-2][23:41]
    assert rows[-2][17:23] == "000007" and rows[-1][17:29] == "000001000009"


def test_tax_b_multilot_and_existing_return_stays_for_review(remittance, gps, segment):
    generator = pagfor.PagForGenerator()
    plain = replace(remittance, payments=(gps,))
    wrapped = replace(remittance, payments=(pagfor.BBTaxSegmentBPayment(gps, (segment,)),))
    result = generator.generate_batches((plain, wrapped))
    assert not result.errors
    assert any(row.startswith(b"00100023") and row[13:14] == b"B" for row in result.content.splitlines())
    b = record((1, "0010001300002B"), (18, "211222333000181"))
    source = contents(lot(tax(form="16"), b, w(sequence=3), z(sequence=4), form="16"), stage="PROCESSAMEN")
    payment = pagfor.parse_bb_tax_return(source).batches[0].payments[0]
    assert payment.raw_b_complements == (b.decode("ascii"),)
    assert not payment.is_settled


@pytest.mark.parametrize("segments", [(), [], (object(),)])
def test_tax_b_rejects_invalid_complements(remittance, darf, segments):
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(pagfor.BBTaxSegmentBPayment(darf, segments),)))
    assert result.content is None and result.errors[0].field == "segments_b"


def test_tax_b_rejects_account_and_maintenance(remittance, darf, segment):
    generator = pagfor.PagForGenerator()
    wrong = pagfor.BBTaxSegmentBPayment(remittance.payments[0], (segment,))
    result = generator.generate(replace(remittance, payments=(wrong,)))
    assert result.content is None and result.errors[0].field == "payment"
    entry = pagfor.BBTaxSegmentBPayment(darf, (segment,))
    result = generator.generate(replace(remittance, payments=(entry,)), cancel_scheduled=True)
    assert result.content is None and result.errors[0].field == "segments_b"
