from dataclasses import replace

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_caixa import remittance


@pytest.mark.parametrize("invalid_account", [None, "conta-invalida"])
def test_caixa_missing_beneficiary_account_returns_atomic_diagnostic(remittance, invalid_account):
    original, = remittance.payments
    invalid = replace(original, reference="29", beneficiary=replace(original.beneficiary, bank_account=invalid_account))
    mixed = replace(remittance, payments=(original, invalid))
    invalid_lot = replace(remittance, payments=(invalid,))
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    options = {"original_agreement_code": "001234010098", "last_file_sequence": 6}

    results = (
        generator.generate(mixed),
        generator.generate_account_cancellation(mixed, **options),
        generator.generate_batches((remittance, invalid_lot)),
        generator.generate_cancellation_batches((remittance, invalid_lot), operations=("account", "account"), **options),
    )
    for result in results:
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field, error.reference) == ("invalid_field", "bank_account", "29")
