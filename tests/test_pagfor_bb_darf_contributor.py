from dataclasses import replace

import pagfor
import pytest

from test_pagfor_banco_do_brasil import darf, darf_simples, remittance
from test_pagfor_bb_tax_segment_b import segment


def wrap(payment, kind="CEI", identifier="123456789012"):
    return pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), kind, identifier)


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
@pytest.mark.parametrize("name,form", [("darf", "16"), ("darf_simples", "18")])
def test_contributor_types_in_darf(remittance, request, kind, code, name, form):
    payment = request.getfixturevalue(name)
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(wrap(payment, kind),)))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[2][116:134] == code + "00123456789012" + form


@pytest.mark.parametrize("name", ["darf", "darf_simples"])
def test_contributor_maintenance_and_multilot(remittance, request, name):
    payment = wrap(request.getfixturevalue(name))
    generator = pagfor.PagForGenerator()
    batch = replace(remittance, payments=(payment,))
    normal = generator.generate(batch)
    cancel = generator.generate(batch, cancel_scheduled=True)
    multiple = generator.generate_batches((batch, batch))
    assert not normal.errors and not cancel.errors and not multiple.errors
    initial, cancelled = normal.content.splitlines()[2], cancel.content.splitlines()[2]
    assert cancelled[14:17] == b"999" and cancelled[110:230] == initial[110:230]
    assert [row[116:132] for row in multiple.content.splitlines() if row[7:8] == b"3"] == [initial[116:132]] * 2


def test_contributor_with_b_and_w(remittance, darf, segment):
    wrapped = pagfor.BBTaxSegmentBPayment(wrap(darf), (segment,))
    wrapped = pagfor.BBPaymentWithComplementaryInformation(wrapped, (pagfor.BBComplementaryInformation("1", "Info"),))
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors
    assert [row[13:14] for row in result.content.splitlines()[2:-2]] == [b"N", b"B", b"W"]
    assert result.content.splitlines()[2][116:132] == b"0400123456789012"


def test_contributor_invalid_input(remittance, darf):
    payment = wrap(darf)
    for invalid, field in [
        (replace(payment, payment=replace(payment.payment, taxpayer_tax_id="52998224725")), "taxpayer_tax_id"),
        (replace(payment, contributor_type="CPF"), "contributor_type"),
        (replace(payment, contributor_id="0"), "contributor_id"),
        (replace(payment, contributor_id="A1"), "contributor_id"),
    ]:
        result = pagfor.PagForGenerator().generate(replace(remittance, payments=(invalid,)))
        assert result.content is None and result.errors[0].field == field
        assert result.errors[0].reference == darf.payer_reference
