from dataclasses import replace

import pytest

from pagfor import BanrisulPagForGenerator
from test_pagfor_banrisul import gps, remittance


@pytest.mark.parametrize("document", ["12345678901", "00012345678901"])
def test_gps_cpf_fits_eleven_digits_in_inclusion_and_cancellation(remittance, gps, document):
    payment = replace(gps, contributor_type="CPF", contributor_id=document)
    batch = replace(remittance, payments=(payment,))
    generator = BanrisulPagForGenerator()
    inclusion = generator.generate(batch)
    cancellation = generator.generate_tax_cancellation(
        batch, original_agreement_code="0042", last_file_sequence=77,
    )

    assert inclusion.errors == cancellation.errors == ()
    assert inclusion.content.splitlines()[2][116:132] == b"0200012345678901"
    assert cancellation.content.splitlines()[2][116:132] == b"0200012345678901"


@pytest.mark.parametrize("document", ["123456789012", "11112345678901"])
def test_gps_rejects_cpf_with_more_than_eleven_significant_digits(remittance, gps, document):
    payment = replace(gps, contributor_type="CPF", contributor_id=document)
    batch = replace(remittance, payments=(payment,))
    generator = BanrisulPagForGenerator()
    inclusion = generator.generate(batch)
    cancellation = generator.generate_tax_cancellation(
        batch, original_agreement_code="0042", last_file_sequence=77,
    )

    for result in (inclusion, cancellation):
        assert result.content is None
        assert result.errors[0].field == "contributor_id"
        assert result.errors[0].reference == payment.payer_reference
