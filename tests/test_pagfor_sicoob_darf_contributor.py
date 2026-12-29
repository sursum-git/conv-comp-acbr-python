from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicoob import darf, darf_simples, generate, remittance
from test_pagfor_sicoob_tax_return import batch, contents, n, z


def wrap(payment, kind="CEI", number="123456789012"):
    return pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), kind, number)


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
@pytest.mark.parametrize("fixture,form", [("darf", "16"), ("darf_simples", "18")])
def test_sicoob_identifiers_in_darf_and_return_for_review(remittance, request, fixture, form, kind, code):
    original = request.getfixturevalue(fixture)
    result = generate(replace(remittance, payments=(wrap(original, kind, "12345678901"),)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "22" + form + "012"
    assert rows[2][116:134] == code + "00012345678901" + form
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((117, code), (119, "00012345678901"), form=form), z(), form=form)), production=True,
    )
    payment, = returned.batches[0].payments
    assert (payment.guide.registration_type, payment.guide.registration_number) == (code, "00012345678901")
    assert not payment.is_settled


def test_mixed_standard_and_alternative_darf_and_multilot(remittance, darf, darf_simples):
    alternative = wrap(darf)
    ordinary = replace(darf, payer_reference="GUIA-2")
    generator = pagfor.SicoobPagForGenerator()
    for payments in ((alternative, ordinary), (ordinary, alternative)):
        result = generator.generate(replace(remittance, payments=payments))
        assert not result.errors
        rows = result.content.decode("ascii").splitlines()
        assert {rows[2][116:118], rows[3][116:118]} == {"04", "02"}
        assert rows[-2][17:41] == "000004000000000000020400"
    lots = (replace(remittance, payments=(alternative,)), replace(remittance, payments=(wrap(darf_simples),)))
    multi = generator.generate_batches(lots)
    assert not multi.errors
    assert [row[11:13] for row in multi.content.decode("ascii").splitlines() if row[7] == "1"] == ["16", "18"]
    assert not generator.generate(replace(remittance, payments=(alternative,)), tax_profile="acbr_compatibility").errors
    mixed = generator.generate(replace(remittance, payments=(alternative, wrap(darf_simples))))
    assert mixed.content is None and mixed.errors[0].field == "payments"


def test_rejects_conflicting_or_invalid_identifiers_and_caixa_specific_wrapper(remittance, darf):
    base = wrap(darf)
    invalid = [
        (replace(base, payment=replace(base.payment, taxpayer_tax_id="52998224725")), "taxpayer_tax_id"),
        (replace(base, contributor_type="CPF"), "contributor_type"),
        (replace(base, contributor_id="0"), "contributor_id"),
        (replace(base, contributor_id="A12"), "contributor_id"),
        (replace(base, contributor_id="1" * 15), "contributor_id"),
        (replace(base, payment=object()), "payment"),
    ]
    for entry, field in invalid:
        result = generate(replace(remittance, payments=(entry,)))
        assert result.content is None and result.errors[0].field == field
    caixa = pagfor.CaixaDarfContributorPayment(base.payment, "CEI", "123456789012")
    result = generate(replace(remittance, payments=(caixa,)))
    assert result.content is None and result.errors
