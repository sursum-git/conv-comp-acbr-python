from dataclasses import replace

import pagfor
import pytest

from test_pagfor_bradesco import darf, darf_simples, generate, gps, remittance, segment5
from test_pagfor_bradesco_tax_return import n, read, z
from test_pagfor_bradesco_tax_segment_b import tax_segment_b


KINDS = [("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
         ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09")]


@pytest.mark.parametrize("kind,code", KINDS)
@pytest.mark.parametrize("fixture,form", [("gps", "17"), ("darf", "16"), ("darf_simples", "18")])
def test_alternative_contributor_in_n1_n2_n3(remittance, request, fixture, form, kind, code):
    payment = request.getfixturevalue(fixture)
    if fixture == "gps":
        payment = replace(payment, contributor_type=kind, contributor_id="123456789")
    else:
        payment = pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), kind, "123456789")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[116:134] == code + "00000123456789" + form


@pytest.mark.parametrize("fixture", ["darf", "darf_simples"])
def test_alternative_and_cpf_share_batch_in_both_orders(remittance, request, fixture):
    payment = request.getfixturevalue(fixture)
    alternative = pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), "CEI", "123")
    for entries in ((payment, alternative), (alternative, payment)):
        result = generate(replace(remittance, payments=entries))
        assert result.errors == ()
        assert [row[116:118] for row in result.content.decode("ascii").splitlines()[2:4]] == (
            ["02", "04"] if entries[0] is payment else ["04", "02"])


@pytest.mark.parametrize("kind,identifier,field", [
    ("CPF", "123", "contributor_type"), ("CEI", "0", "contributor_id"),
    ("CEI", "abc", "contributor_id"), ("CEI", "1" * 15, "contributor_id"),
])
def test_invalid_contributor_is_rejected_with_reference(remittance, darf, kind, identifier, field):
    entry = pagfor.DarfContributorPayment(replace(darf, taxpayer_tax_id=""), kind, identifier)
    result = generate(replace(remittance, payments=(entry,)))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, darf.payer_reference)]


def test_original_cpf_must_not_be_silently_discarded(remittance, darf):
    entry = pagfor.DarfContributorPayment(darf, "CEI", "123")
    result = generate(replace(remittance, payments=(entry,)))
    assert result.content is None
    assert result.errors[0].field == "taxpayer_tax_id"


@pytest.mark.parametrize("fixture", ["darf", "darf_simples"])
def test_cancellation_preserves_contributor(remittance, request, fixture):
    payment = request.getfixturevalue(fixture)
    alternative = pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), "CEI", "123")
    entry = pagfor.BradescoScheduleInstruction(alternative, "123456", "cancel")
    result = generate(replace(remittance, payments=(entry,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[13:17] == "N999" and detail[116:132] == "04" + "00000000000123"


@pytest.mark.parametrize("fixture", ["darf", "darf_simples"])
@pytest.mark.parametrize("complement", ["b", "5"])
def test_alternative_works_with_tax_complements(remittance, request, segment5, fixture, complement):
    payment = request.getfixturevalue(fixture)
    alternative = pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), "CEI", "123")
    entry = (pagfor.BradescoTaxSegmentBPayment(alternative, (tax_segment_b(),)) if complement == "b"
             else pagfor.BradescoSegment5Payment(alternative, segment5))
    result = generate(replace(remittance, payments=(entry,)))
    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert records[2][116:132] == "04" + "00000000000123"
    assert [records[2][13], records[3][13]] == ["N", complement.upper()]


@pytest.mark.parametrize("form", ["16", "17", "18"])
@pytest.mark.parametrize("kind,code", KINDS)
def test_return_preserves_alternative_contributor_for_review(form, kind, code):
    item = read(n(form, (117, code), (119, "00000123456789")), z(), form=form)
    assert (item.guide.registration_type, item.guide.registration_number) == (code, "00000123456789")
    assert not item.is_settled


def test_alternative_contributors_in_multiple_batches(remittance, darf, darf_simples):
    payments = [pagfor.DarfContributorPayment(replace(p, taxpayer_tax_id=""), "NB", "123")
                for p in (darf, darf_simples)]
    batches = tuple(replace(remittance, payments=(payment,)) for payment in payments)
    result = pagfor.BradescoPagForGenerator().generate_batches(batches)
    assert result.errors == ()
    details = [row for row in result.content.decode("ascii").splitlines() if row[7] == "3"]
    assert [(r[3:7], r[116:134]) for r in details] == [
        ("0001", "06" + "00000000000123" + "16"), ("0002", "06" + "00000000000123" + "18")]


def test_gps_alternative_cancel_and_invalid_identifier(remittance, gps):
    payment = replace(gps, contributor_type="CEI", contributor_id="123")
    instruction = pagfor.BradescoScheduleInstruction(payment, "123456", "cancel")
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[13:17] == "N999" and detail[116:132] == "04" + "00000000000123"
    result = generate(replace(remittance, payments=(replace(payment, contributor_id="0"),)))
    assert result.content is None and result.errors[0].field == "contributor_id"


def test_informative_w_with_alternative_contributor(remittance, darf):
    payment = pagfor.DarfContributorPayment(replace(darf, taxpayer_tax_id=""), "CEI", "123")
    remit = replace(remittance, payments=(payment,))
    generator = pagfor.AcbrInformativeWGenerator(pagfor.BradescoPagForGenerator())
    result = generator.generate(remit, information=((pagfor.AcbrInformativeW(1, "1", "Complemento"),),))
    assert result.errors == ()
    details = [row for row in result.content.decode("ascii").splitlines() if row[7] == "3"]
    assert [row[13] for row in details] == ["N", "W"]
