from dataclasses import replace

import pytest

from pagfor import BanrisulPagForGenerator
from test_pagfor_banrisul import remittance, gps, darf, darf_simples


@pytest.mark.parametrize("name,form", [("gps", "17"), ("darf", "16"), ("darf_simples", "18")])
def test_tax_cancellation_preserves_original_fields_and_totals(remittance, request, name, form):
    payment = request.getfixturevalue(name)
    lot = replace(remittance, payments=(payment,))
    generator = BanrisulPagForGenerator()
    original = generator.generate(lot).content.decode("ascii").splitlines()
    result = generator.generate_tax_cancellation(lot, original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == f"22{form}012"
    assert rows[2][:14] == original[2][:14] and rows[2][14:17] == "999"
    assert rows[2][17:] == original[2][17:]
    assert rows[3:] == original[3:]


def test_tax_cancellation_rejects_invalid_context_and_duplicate_guide(remittance, gps):
    generator = BanrisulPagForGenerator()
    lot = replace(remittance, payments=(gps,))
    assert generator.generate_tax_cancellation(lot, original_agreement_code="0043", last_file_sequence=77).errors[0].field == "original_agreement_code"
    assert generator.generate_tax_cancellation(lot, original_agreement_code="0042", last_file_sequence=76).errors[0].field == "sequence"
    result = generator.generate_tax_cancellation(replace(lot, payments=(gps, gps)), original_agreement_code="0042", last_file_sequence=77)
    assert result.content is None and result.errors[0].field == "payments"


def test_mixed_multilote_tax_cancellation_and_duplicate_rejection(remittance, gps):
    generator = BanrisulPagForGenerator()
    lot = replace(remittance, payments=(gps,))
    options = dict(original_agreement_code="0042", last_file_sequence=77)
    result = generator.generate_batches((remittance, lot), operations=("include", "cancel_tax"), **options)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[13:17] for row in rows if row[7] == "3"] == ["A000", "B   ", "N999"]
    duplicate = generator.generate_batches((lot, lot), operations=("cancel_tax", "cancel_tax"), **options)
    assert duplicate.content is None and duplicate.errors[0].field == "payments"


def test_tax_cancellation_rejects_repeated_bank_number_between_lots(remittance, gps):
    generator = BanrisulPagForGenerator()
    other = replace(gps, payer_reference="GPS-200", contributor_id="12345678902")
    lots = tuple(replace(remittance, payments=(payment,)) for payment in (gps, other))
    options = dict(original_agreement_code="0042", last_file_sequence=77)
    result = generator.generate_batches(lots, operations=("cancel_tax", "cancel_tax"), **options)
    assert result.content is None
    assert result.errors[0].field == "our_number" and result.errors[0].reference == other.payer_reference
    single = generator.generate_tax_cancellation(replace(remittance, payments=(gps, other)), **options)
    assert single.content is None and single.errors[0].field == "our_number"


def test_tax_cancellation_allows_blank_bank_numbers_for_distinct_guides(remittance, gps):
    first = replace(gps, our_number="")
    second = replace(first, payer_reference="GPS-200", contributor_id="12345678902")
    lots = tuple(replace(remittance, payments=(payment,)) for payment in (first, second))
    result = BanrisulPagForGenerator().generate_batches(
        lots, operations=("cancel_tax", "cancel_tax"), original_agreement_code="0042", last_file_sequence=77,
    )
    assert not result.errors
