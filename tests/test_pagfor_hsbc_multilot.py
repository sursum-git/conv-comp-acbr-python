"""Composição de remessas HSBC legadas no mesmo arquivo."""

from dataclasses import replace
from decimal import Decimal

from pagfor import HsbcPagForGenerator
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_hsbc import ACCOUNT, BOLETO, DARJ, UTILITY, remittance


def test_multilote_preserva_registros_e_perfis_individuais():
    generator = HsbcPagForGenerator()
    remittances = tuple(remittance(payment) for payment in (ACCOUNT, BOLETO, UTILITY, _gps(), DARJ))
    options = ({}, {}, {}, {"tax_profile": "acbr_compatibility"},
               {"darj_profile": "acbr_compatibility"})
    individual = [generator.generate(item, **option) for item, option in zip(remittances, options)]
    result = generator.generate_batches(remittances, batch_options=options)
    assert all(not item.errors for item in individual) and not result.errors

    rows = result.content.decode("ascii").splitlines()
    expected = []
    for number, item in enumerate(individual, 1):
        original = item.content.decode("ascii").splitlines()
        assert original[0] == rows[0]
        expected.extend(row[:3] + f"{number:04d}" + row[7:] for row in original[1:-1])
    assert rows[1:-1] == expected
    assert rows[-1][17:29] == f"000005{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)
    assert generator.generate_batches((remittances[0],)).content == individual[0].content


def test_multilote_rejeita_erro_posterior_sem_arquivo_parcial():
    generator = HsbcPagForGenerator()
    first = remittance(ACCOUNT)
    invalid = remittance(replace(ACCOUNT, amount=Decimal("0")))
    result = generator.generate_batches((first, invalid))
    assert result.content is None and result.errors[0].field == "amount"

    different_sequence = replace(first, sequence=first.sequence + 1)
    result = generator.generate_batches((first, different_sequence))
    assert result.content is None and result.errors[0].field == "sequence"
    result = generator.generate_batches((first,), batch_options=({"dda": True},))
    assert result.content is None and result.errors[0].field == "batch_options"
