from dataclasses import replace

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator, parse_caixa_tax_return
from test_pagfor_caixa import gps, remittance
from test_pagfor_caixa_tax_return import file as return_file, n as return_n, z


def test_gps_competence_13_is_opt_in_and_preserved_through_return_and_exclusion(remittance, gps):
    payment = replace(gps, competence="132026")
    batch = replace(remittance, payments=(payment,))
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    profile = "acbr_compatibility"
    options = {"original_agreement_code": "001234010098", "last_file_sequence": 6}

    standard = generator.generate(batch)
    inclusion = generator.generate(batch, tax_profile=profile)
    exclusion = generator.generate_tax_cancellation(batch, tax_profile=profile, **options)
    assert standard.content is None and standard.errors[0].field == "competence"
    assert inclusion.errors == exclusion.errors == ()
    included = inclusion.content.splitlines()[2]
    excluded = exclusion.content.splitlines()[2]
    assert included[134:140] == b"132026"
    assert excluded[14:17] == b"900" and excluded[17:] == included[17:]
    assert generator.generate_batches((batch,), tax_profile=profile).content == inclusion.content
    multi_exclusion = generator.generate_cancellation_batches(
        (batch,), operations=("tax",), tax_profile=profile, **options,
    )
    assert multi_exclusion.errors == () and multi_exclusion.content == exclusion.content

    rows = inclusion.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    payment_return = parse_caixa_tax_return(b"\r\n".join(rows) + b"\r\n").batches[0].payments[0]
    assert payment_return.guide.period == "132026"
    assert not payment_return.is_settled


@pytest.mark.parametrize("competence", ["002026", "142026", "130000"])
def test_gps_competence_13_profile_still_rejects_invalid_values(remittance, gps, competence):
    payment = replace(gps, competence=competence)
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate(
        replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility",
    )
    assert result.content is None and result.errors[0].field == "competence"


def test_gps_competence_13_return_stays_for_review_even_in_production():
    payload = return_file(return_n(form="17", p135="132026"), z(), form="17")
    payment = parse_caixa_tax_return(payload, production=True).batches[0].payments[0]
    assert payment.guide.period == "132026" and not payment.is_settled
