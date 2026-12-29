"""Exclusão estrutural de DARJ Banrisul conforme o N genérico ACBr."""

from dataclasses import replace

from pagfor import BanrisulPagForGenerator
from test_pagfor_acbr_darj import DARJ
from test_pagfor_banrisul import remittance  # noqa: F401


OPTIONS = {"original_agreement_code": "0042", "last_file_sequence": 77}
PROFILE = "acbr_compatibility"


def test_darj_cancellation_keeps_guide_and_changes_only_movement(remittance):
    generator = BanrisulPagForGenerator()
    payment = replace(DARJ, payer_reference="DARJ-1", our_number="BANCO-1")
    source = replace(remittance, payments=(payment,))
    inclusion = generator.generate(source, darj_profile=PROFILE)
    cancel = generator.generate_tax_cancellation(source, darj_profile=PROFILE, **OPTIONS)
    assert not inclusion.errors and not cancel.errors
    expected = inclusion.content.decode("ascii").splitlines()
    lines = cancel.content.decode("ascii").splitlines()
    assert lines[1][:16] == expected[1][:16] == "04100011C2221107"
    assert lines[2] == expected[2][:14] + "999" + expected[2][17:]
    assert lines[3:] == expected[3:]
    assert all(len(line) == 240 for line in lines)
    assert generator.generate_tax_cancellation(source, **OPTIONS).errors


def test_cancellation_requires_reference_and_rejects_ambiguous_guides(remittance):
    generator = BanrisulPagForGenerator()
    missing = replace(remittance, payments=(DARJ,))
    result = generator.generate_tax_cancellation(missing, darj_profile=PROFILE, **OPTIONS)
    assert result.content is None and result.errors[0].field == "payer_reference"
    bank_only = replace(remittance, payments=(replace(DARJ, our_number="BANCO-1"),))
    assert not generator.generate_tax_cancellation(bank_only, darj_profile=PROFILE, **OPTIONS).errors
    first = replace(DARJ, payer_reference="1", our_number="BANCO-1")
    second = replace(first, payer_reference="2")
    duplicate = generator.generate_tax_cancellation(replace(remittance, payments=(first, second)), darj_profile=PROFILE, **OPTIONS)
    assert duplicate.content is None and duplicate.errors[0].field == "our_number"
    for options in ({"original_agreement_code": "9999", "last_file_sequence": 77},
                    {"original_agreement_code": "0042", "last_file_sequence": 76}):
        assert generator.generate_tax_cancellation(replace(remittance, payments=(first,)), darj_profile=PROFILE, **options).errors


def test_multilot_preserves_cancellation_and_rejects_duplicates(remittance):
    generator = BanrisulPagForGenerator()
    first = replace(remittance, payments=(replace(DARJ, payer_reference="1", our_number="BANCO-1"),))
    second = replace(remittance, payments=(replace(DARJ, payer_reference="2", our_number="BANCO-2"),))
    result = generator.generate_batches((first, second), operations=("cancel_tax", "cancel_tax"), darj_profile=PROFILE, **OPTIONS)
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert [line[13:17] for line in lines if line[7] == "3"] == ["N999", "N999"]
    duplicate = generator.generate_batches((first, first), operations=("cancel_tax", "cancel_tax"), darj_profile=PROFILE, **OPTIONS)
    assert duplicate.content is None and duplicate.errors


def test_multilot_rejects_same_guide_for_inclusion_and_cancellation_in_either_order(remittance):
    generator = BanrisulPagForGenerator()
    original = replace(DARJ, payer_reference="DARJ-1", our_number="")
    inclusion = replace(remittance, payments=(original,))
    cancellation = replace(remittance, payments=(replace(original, our_number="BANK-1"),))
    for batches, operations in (((inclusion, cancellation), ("include", "cancel_tax")),
                                ((cancellation, inclusion), ("cancel_tax", "include"))):
        result = generator.generate_batches(batches, operations=operations, darj_profile=PROFILE, **OPTIONS)
        assert result.content is None and result.errors[0].field == "payer_reference"
