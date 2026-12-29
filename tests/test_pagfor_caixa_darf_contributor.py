from dataclasses import replace

import pytest

import pagfor
from test_pagfor_caixa import darf, generate, remittance
from test_pagfor_caixa_tax_return import file, n, z


def alternative(darf, kind="NIT_PIS_PASEP", number="12345678901"):
    return pagfor.CaixaDarfContributorPayment(
        replace(darf, taxpayer_tax_id="", payer_reference="28"), kind, number,
    )


@pytest.mark.parametrize("kind,code", [
    ("NIT_PIS_PASEP", "03"), ("CEI", "04"), ("NB", "06"),
    ("TITLE", "07"), ("DEBCAD", "08"), ("REFERENCE", "09"),
])
def test_darf_contributor_on_remittance_and_return(remittance, darf, kind, code):
    wrapped = alternative(darf, kind)
    result = generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors
    row = result.content.decode("ascii").splitlines()[2]
    assert row[116:134] == code + "00012345678901" + "16"
    returned = pagfor.parse_caixa_tax_return(
        file(n(form="16", p117=code, p119="00012345678901"), z(), form="16"), production=True,
    )
    payment, = returned.batches[0].payments
    assert (payment.guide.registration_type, payment.guide.registration_number) == (code, "00012345678901")
    assert not payment.is_settled


def test_cancellation_keeps_identity_and_zero_total(remittance, darf):
    entry = alternative(darf, "CEI", "123456789012")
    original = replace(remittance, payments=(entry,))
    config = pagfor.CaixaPagForConfig("07", "T")
    generator = pagfor.CaixaPagForGenerator(config)
    included = generator.generate(original)
    cancelled = generator.generate_tax_cancellation(original, original_agreement_code="001234010098", last_file_sequence=6)
    assert not included.errors and not cancelled.errors
    first = included.content.decode("ascii").splitlines()
    rows = cancelled.content.decode("ascii").splitlines()
    assert rows[2][14:17] == "900" and rows[2][17:230] == first[2][17:230]
    assert rows[3][23:41] == "0" * 18
    second = replace(entry, payment=replace(entry.payment, payer_reference="29"), contributor_type="NB", contributor_id="12345")
    lots = (original, replace(original, payments=(second,)))
    multi = generator.generate_cancellation_batches(lots, operations=("tax", "tax"),
                                                    original_agreement_code="001234010098", last_file_sequence=6)
    assert not multi.errors
    details = [row for row in multi.content.decode("ascii").splitlines() if row[7] == "3" and row[13] == "N"]
    assert [(row[3:7], row[14:17], row[116:118]) for row in details] == [("0001", "900", "04"), ("0002", "900", "06")]


def test_mixed_contributors_multilote_and_linked_funds_with_print(remittance, darf):
    generator = pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T"))
    custom = alternative(darf, "CEI", "123456789012")
    ordinary = replace(darf, payer_reference="29")
    lot = replace(remittance, payments=(custom, ordinary))
    generated = generator.generate(lot)
    assert not generated.errors
    lines = generated.content.decode("ascii").splitlines()
    assert (lines[2][116:118], lines[3][116:118]) == ("04", "02")
    lots = (replace(remittance, payments=(custom,)), replace(remittance, payments=(ordinary,)))
    assert not generator.generate_batches(lots).errors
    linked = pagfor.CaixaLinkedFundsPayment(custom, "52998224725")
    address = pagfor.PostalAddress("Rua", "12", "Cidade", "12345678", "SP")
    printed = pagfor.CaixaTaxPrintPayment(linked, address, "")
    result = generator.generate(replace(remittance, payments=(printed,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][116:132] == "04" + "00123456789012"
    assert rows[2][216:230] == "00052998224725" and rows[3][13] == "B"


def test_no_conflicting_data_or_unknown_registration(remittance, darf):
    wrapped = alternative(darf)
    invalid = [
        (replace(wrapped, payment=replace(wrapped.payment, taxpayer_tax_id="52998224725")), "taxpayer_tax_id"),
        (replace(wrapped, contributor_type="CPF"), "contributor_type"),
        (replace(wrapped, contributor_id="0"), "contributor_id"),
        (replace(wrapped, contributor_id="A123"), "contributor_id"),
        (replace(wrapped, contributor_id="1" * 15), "contributor_id"),
    ]
    for item, field in invalid:
        result = generate(replace(remittance, payments=(item,)))
        assert result.content is None and result.errors[0].field == field


def test_caixa_accepts_generic_darf_wrapper_but_keeps_simples_out_of_scope(remittance, darf):
    generic = pagfor.DarfContributorPayment(replace(darf, taxpayer_tax_id=""), "CEI", "123456789012")
    result = generate(replace(remittance, payments=(generic,)))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[2][116:134] == "04" + "00123456789012" + "16"
    simples = pagfor.DarfSimplesPayment("", "Contribuinte", darf.period, darf.principal_amount,
                                      darf.penalty_amount, darf.principal_amount, darf.penalty_amount,
                                      darf.interest_amount, darf.payment_date, darf.payer_reference, "")
    rejected = generate(replace(remittance, payments=(replace(generic, payment=simples),)))
    assert rejected.content is None and rejected.errors[0].field == "payment"
