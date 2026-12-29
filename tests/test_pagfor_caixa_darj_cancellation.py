"""Exclusão estrutural DARJ Caixa no perfil herdado do ACBr."""

from dataclasses import replace

from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_acbr_darj import DARJ
from test_pagfor_caixa import remittance  # noqa: F401


OPTIONS = {"original_agreement_code": "001234010098", "last_file_sequence": 6}


def test_darj_cancellation_preserves_guide_and_zeros_total(remittance):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    source = replace(remittance, payments=(replace(DARJ, payer_reference="28"),))
    inclusion = generator.generate(source, darj_profile="acbr_compatibility")
    exclusion = generator.generate_acbr_darj_cancellation(source, **OPTIONS)
    assert not inclusion.errors and not exclusion.errors
    before, after = inclusion.content.splitlines(), exclusion.content.splitlines()
    assert after[2] == before[2][:14] + b"900" + before[2][17:]
    assert after[3][23:41] == b"0" * 18
    assert after[-1][17:29] == b"000001000005"
    assert all(len(row) == 240 for row in after)


def test_darj_cancellation_validates_identity_and_agreement(remittance):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    for payment, field in ((replace(DARJ, payer_reference=""), "payer_reference"),
                           (replace(DARJ, payer_reference="ABC"), "payer_reference"),
                           (replace(DARJ, payer_reference="28", our_number="123"), "our_number")):
        result = generator.generate_acbr_darj_cancellation(replace(remittance, payments=(payment,)), **OPTIONS)
        assert result.content is None and result.errors[0].field == field
    payment = replace(DARJ, payer_reference="28")
    duplicate = generator.generate_acbr_darj_cancellation(replace(remittance, payments=(payment, payment)), **OPTIONS)
    assert duplicate.content is None and duplicate.errors[0].field == "payer_reference"
    invalid = generator.generate_acbr_darj_cancellation(replace(remittance, payments=(payment,)),
                                                        original_agreement_code="001234010099", last_file_sequence=6)
    assert invalid.content is None and invalid.errors[0].field == "original_agreement_code"


def test_darj_cancellation_batches_detect_repeated_guide(remittance):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    first = replace(remittance, payments=(replace(DARJ, payer_reference="28"),))
    second = replace(remittance, payments=(replace(DARJ, payer_reference="29"),))
    result = generator.generate_cancellation_batches((first, second), operations=("darj_acbr", "darj_acbr"), **OPTIONS)
    assert not result.errors
    rows = result.content.splitlines()
    assert [row[13:17] for row in rows if row[7:8] == b"3"] == [b"N900", b"N900"]
    duplicate = generator.generate_cancellation_batches((first, first), operations=("darj_acbr", "darj_acbr"), **OPTIONS)
    assert duplicate.content is None and duplicate.errors[0].field == "payer_reference"
