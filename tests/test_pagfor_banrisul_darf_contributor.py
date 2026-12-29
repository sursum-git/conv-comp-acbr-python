from dataclasses import replace

import pagfor
import pytest

from test_pagfor_banrisul import remittance, darf, darf_simples
from test_pagfor_banrisul_tax_return import batch, content, n


def alternate(payment, kind="CEI", number="123456789012"):
    return pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), kind, number)


@pytest.mark.parametrize("fixture_name,form", [("darf", "16"), ("darf_simples", "18")])
def test_alternative_registration_inclusion_cancellation_and_return(remittance, request, fixture_name, form):
    original = request.getfixturevalue(fixture_name)
    entry = alternate(original)
    lot = replace(remittance, payments=(entry,))
    generator = pagfor.BanrisulPagForGenerator()
    result = generator.generate(lot)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == f"22{form}012"
    assert rows[2][116:134] == "04" + "00123456789012" + form
    cancellation = generator.generate_tax_cancellation(lot, original_agreement_code="0042", last_file_sequence=77)
    assert not cancellation.errors
    cancelled = cancellation.content.decode("ascii").splitlines()
    assert cancelled[2][:14] == rows[2][:14] and cancelled[2][14:17] == "999"
    assert cancelled[2][17:] == rows[2][17:] and cancelled[3:] == rows[3:]
    returned = pagfor.parse_banrisul_tax_return(content(batch(n((117, "04"), (119, "00123456789012"), form=form), form=form)))
    payment, = returned.batches[0].payments
    assert (payment.guide.registration_type, payment.guide.registration_number) == ("04", "00123456789012")
    assert not payment.is_settled


def test_mixed_wrapped_darf_and_multilote_respect_identity(remittance, darf, darf_simples):
    generator = pagfor.BanrisulPagForGenerator()
    alternative = alternate(darf)
    ordinary = replace(darf, payer_reference="DARF-101", our_number="BANCO-102")
    for entries in ((alternative, ordinary), (ordinary, alternative)):
        result = generator.generate(replace(remittance, payments=entries))
        assert not result.errors
        rows = result.content.decode("ascii").splitlines()
        assert {rows[2][116:118], rows[3][116:118]} == {"04", "01"}
    other = alternate(darf_simples, "NIT_PIS_PASEP", "12345678901")
    lots = (replace(remittance, payments=(alternative,)), replace(remittance, payments=(other,)))
    generated = generator.generate_batches(lots, tax_profile="acbr_compatibility")
    assert not generated.errors
    assert [row[11:13] for row in generated.content.decode("ascii").splitlines() if row[7] == "1"] == ["16", "18"]
    cancelled = generator.generate_batches(lots, operations=("cancel_tax", "cancel_tax"),
                                            original_agreement_code="0042", last_file_sequence=77)
    assert not cancelled.errors
    duplicate = generator.generate_tax_cancellation(replace(remittance, payments=(alternative, alternative)),
                                                     original_agreement_code="0042", last_file_sequence=77)
    assert duplicate.content is None and duplicate.errors[0].field == "payments"
    assert duplicate.errors[0].reference == darf.payer_reference


def test_rejects_conflicting_or_invalid_registration(remittance, darf):
    entry = alternate(darf)
    cases = (
        (replace(entry, payment=replace(entry.payment, taxpayer_tax_id="52998224725")), "taxpayer_tax_id"),
        (replace(entry, contributor_type="CPF"), "contributor_type"),
        (replace(entry, contributor_id="0"), "contributor_id"),
        (replace(entry, contributor_id="A12"), "contributor_id"),
        (replace(entry, contributor_id="1" * 15), "contributor_id"),
    )
    for invalid, field in cases:
        result = pagfor.BanrisulPagForGenerator().generate(replace(remittance, payments=(invalid,)))
        assert result.content is None and result.errors[0].field == field
        assert result.errors[0].reference == darf.payer_reference
    other_bank = pagfor.CaixaDarfContributorPayment(entry.payment, "CEI", "123456789012")
    result = pagfor.BanrisulPagForGenerator().generate(replace(remittance, payments=(other_bank,)))
    assert result.content is None and result.errors
