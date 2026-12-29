from dataclasses import replace

import pagfor
import pytest

from test_pagfor_caixa import darf, darf_simples, gps, remittance, vehicle_tax
from test_pagfor_caixa_gare_sp import gare_sp
from test_pagfor_caixa_tax_return import file, n, z


ALPHA = "12ABC34501DE35"
PROFILE = "acbr_compatibility"


@pytest.fixture
def generator():
    return pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T"))


@pytest.mark.parametrize("fixture,field,form", [
    ("gps", "contributor_id", "17"),
    ("darf", "taxpayer_tax_id", "16"),
    ("darf_simples", "taxpayer_tax_id", "18"),
])
def test_federal_alpha_requires_profile_and_preserves_numeric_bytes(request, generator, remittance, fixture, field, form):
    original = request.getfixturevalue(fixture)
    numeric = replace(remittance, payments=(original,))
    assert generator.generate(numeric).content == generator.generate(numeric, tax_profile=PROFILE).content
    alpha = replace(original, **{field: ALPHA})
    batch = replace(remittance, payments=(alpha,))
    assert generator.generate(batch).errors
    result = generator.generate(batch, tax_profile=PROFILE)
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert lines[1][11:16] == form + "041"
    assert lines[2][116:134] == "01" + ALPHA + form


@pytest.mark.parametrize("form", ["16", "17"])
def test_federal_alpha_return_is_for_review(form):
    result = pagfor.parse_caixa_tax_return(file(n(form=form, p119=ALPHA), z(), form=form), production=True)
    item, = result.batches[0].payments
    assert item.guide.registration_number == ALPHA
    assert not item.is_settled


def test_wrappers_print_and_linked_funds_preserve_other_fields(generator, remittance, darf):
    guide = replace(darf, taxpayer_tax_id=ALPHA, payer_reference="28")
    linked = pagfor.CaixaLinkedFundsPayment(guide, "52998224725")
    address = pagfor.PostalAddress("Rua", "12", "Cidade", "12345678", "SP")
    printed = pagfor.CaixaTaxPrintPayment(linked, address, "6133334444")
    batch = replace(remittance, payments=(printed,))
    result = generator.generate(batch, tax_profile=PROFILE)
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert lines[2][118:132] == ALPHA and lines[2][216:230] == "00052998224725"
    assert lines[3][13] == "B" and lines[3][127:138] == "6133334444 "
    assert generator.generate(batch).errors


def test_cancellation_and_multilot_retain_identifiers(generator, remittance, gps, darf):
    first = replace(gps, contributor_id=ALPHA, payer_reference="28")
    second = replace(darf, taxpayer_tax_id=ALPHA, payer_reference="29")
    lots = (replace(remittance, payments=(first,)), replace(remittance, payments=(second,)))
    generated = generator.generate_batches(lots, tax_profile=PROFILE)
    assert not generated.errors
    details = [line for line in generated.content.decode("ascii").splitlines() if line[7] == "3"]
    assert [line[118:132] for line in details] == [ALPHA, ALPHA]
    options = {"original_agreement_code": "001234010098", "last_file_sequence": 6, "tax_profile": PROFILE}
    single = generator.generate_tax_cancellation(lots[0], **options)
    multi = generator.generate_cancellation_batches(lots, operations=("tax", "tax"), **options)
    assert not single.errors and not multi.errors
    cancelled = [line for line in multi.content.decode("ascii").splitlines() if line[7] == "3"]
    assert [(line[14:17], line[118:132]) for line in cancelled] == [("900", ALPHA)] * 2
    assert generator.generate_tax_cancellation(lots[0], original_agreement_code="001234010098", last_file_sequence=6).errors


def test_compatibility_profile_can_coexist_with_vehicle_and_gare(generator, remittance, gps, gare_sp):
    alpha = replace(gps, contributor_id=ALPHA, payer_reference="28")
    vehicle = replace(vehicle_tax("ipva"), payer_reference="29")
    federal_lot, vehicle_lot = (replace(remittance, payments=(entry,)) for entry in (alpha, vehicle))
    generated = generator.generate_batches((federal_lot, vehicle_lot), tax_profile=PROFILE)
    assert not generated.errors
    details = [line for line in generated.content.decode("ascii").splitlines() if line[7] == "3"]
    assert [line[132:134] for line in details] == ["17", "25"]

    gare = replace(gare_sp, payer_reference="29", our_number="")
    result = generator.generate_cancellation_batches(
        (federal_lot, replace(remittance, payments=(gare,))), operations=("tax", "tax"),
        original_agreement_code="001234010098", last_file_sequence=6, tax_profile=PROFILE,
    )
    assert not result.errors
    details = [line for line in result.content.decode("ascii").splitlines() if line[7] == "3"]
    assert [line[132:134] for line in details] == ["17", "22"]


@pytest.mark.parametrize("identifier", ["12abc34501DE35", "12ABC34501DE3A", "12ABC34501DE3"])
def test_malformed_alpha_rejected(generator, remittance, gps, identifier):
    result = generator.generate(replace(remittance, payments=(replace(gps, contributor_id=identifier),)), tax_profile=PROFILE)
    assert result.errors and result.content is None
