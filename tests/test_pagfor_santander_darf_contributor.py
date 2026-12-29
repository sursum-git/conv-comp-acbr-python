from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import darf, darf_simples, remittance
from test_pagfor_santander_conventional_segment_b import conventional_b
from test_pagfor_santander_tax_return import batch, n, read, z


def entry(payment, kind="CEI", identifier="123456789012"):
    return pagfor.DarfContributorPayment(replace(payment, taxpayer_tax_id=""), kind, identifier)


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
@pytest.mark.parametrize("manual", [False, True])
def test_normal_darf_contributor_and_return(remittance, darf, kind, code, manual):
    wrapped = entry(darf, kind, "12345678901")
    args = {"federal_tax_profile": "santander_010"} if manual else {}
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(wrapped,)), **args)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == ("2216010" if manual else "2216030")
    assert rows[2][116:134] == code + "00012345678901" + "16"
    returned = read(n((117, code), (119, "00012345678901"), form="16"), z(seq=2), form="16")
    assert (returned.taxpayer_document_type, returned.taxpayer_document) == (code, "00012345678901")
    assert not returned.is_settled


def test_simples_legacy_and_tax_instructions(remittance, darf, darf_simples):
    generator = pagfor.SantanderPagForGenerator()
    for payment in (darf, darf_simples):
        wrapped = entry(payment)
        generated = generator.generate(replace(remittance, payments=(wrapped,)))
        assert not generated.errors
        initial = generated.content.decode("ascii").splitlines()[2]
        instruction = pagfor.SantanderTaxScheduleInstruction(
            wrapped, payment.our_number, "cancel", acbr_compatibility=isinstance(payment, pagfor.DarfSimplesPayment),
        )
        result = generator.generate(replace(remittance, payments=(instruction,)))
        assert not result.errors
        detail = result.content.decode("ascii").splitlines()[2]
        assert detail[14:17] == "999" and detail[110:230] == initial[110:230]
        if isinstance(payment, pagfor.DarfSimplesPayment):
            assert detail[132:134] == "18"
            invalid = generator.generate(replace(remittance, payments=(wrapped,)), federal_tax_profile="santander_010")
            assert invalid.errors


def test_combination_with_b_and_multilot(remittance, darf, darf_simples):
    wrapped = entry(darf)
    b = conventional_b(government_unit_code=0)
    with_b = pagfor.SantanderConventionalSegmentBPayment(wrapped, (b,))
    first = replace(remittance, payments=(with_b,))
    second = replace(remittance, payments=(entry(darf_simples),))
    generator = pagfor.SantanderPagForGenerator()
    generated = generator.generate(first, federal_tax_profile="santander_010")
    assert not generated.errors
    rows = generated.content.decode("ascii").splitlines()
    assert rows[2][116:132] == "04" + "00123456789012" and rows[3][13] == "B"
    mixed = generator.generate_batches((first, second))
    assert not mixed.errors
    assert [row[11:16] for row in mixed.content.decode("ascii").splitlines() if row[7] == "1"] == ["16030", "18030"]
    invalid = generator.generate_batches((first, second), federal_tax_profile="santander_010")
    assert not invalid.errors  # Apenas N2 recebe o perfil 010 em arquivo multilote.
    assert [row[11:16] for row in invalid.content.decode("ascii").splitlines() if row[7] == "1"] == ["16010", "18030"]


def test_rejects_invalid_or_conflicting_identifiers_and_caixa_only_alias(remittance, darf):
    wrapped = entry(darf)
    invalid = [
        (replace(wrapped, payment=replace(wrapped.payment, taxpayer_tax_id="52998224725")), "taxpayer_tax_id"),
        (replace(wrapped, contributor_type="CPF"), "contributor_type"),
        (replace(wrapped, contributor_id="0"), "contributor_id"),
        (replace(wrapped, contributor_id="A123"), "contributor_id"),
        (replace(wrapped, contributor_id="1" * 15), "contributor_id"),
    ]
    for payment, field in invalid:
        result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(payment,)))
        assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (field, darf.payer_reference)
    caixa = pagfor.CaixaDarfContributorPayment(wrapped.payment, "CEI", "123456789012")
    assert pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(caixa,))).errors
