"""Composição dos lotes Cresol e validação atômica do arquivo."""

from dataclasses import replace
from decimal import Decimal

import pagfor
from test_pagfor_cresol import boleto, concession, remittance  # noqa: F401


def test_lotes_mistos_preservam_registros_e_opcoes(remittance, boleto, concession):
    generator = pagfor.CresolPagForGenerator()
    batches = (remittance, replace(remittance, payments=(boleto,)), replace(remittance, payments=(concession,)))
    options = ({}, {"dda": True}, {"concession_profile": "acbr_compatibility",
                                   "concession_service": "22", "concession_form": "11"})
    originals = [generator.generate(batch, **option) for batch, option in zip(batches, options)]
    assert all(not result.errors for result in originals)
    result = generator.generate_batches(batches, batch_options=options)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    originals = [result.content.decode("ascii").splitlines() for result in originals]
    assert rows[0] == originals[0][0]
    expected = []
    for number, original in enumerate(originals, 1):
        expected.extend(row[:3] + f"{number:04d}" + row[7:] for row in original[1:-1])
    assert rows[1:-1] == expected
    assert rows[-1][17:29] == f"000003{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)
    assert generator.generate_batches((remittance,)).content == generator.generate(remittance).content


def test_invalido_ou_contexto_divergente_rejeita_arquivo(remittance):
    generator = pagfor.CresolPagForGenerator()
    invalid = replace(remittance, payments=(replace(remittance.payments[0], amount=Decimal("0")),))
    result = generator.generate_batches((remittance, invalid))
    assert result.content is None and result.errors[0].field == "amount"
    result = generator.generate_batches((remittance, replace(remittance, sequence=remittance.sequence + 1)))
    assert result.content is None and result.errors[0].field == "sequence"
    for options in (({},), ({}, {"unknown": True})):
        result = generator.generate_batches((remittance, remittance), batch_options=options)
        assert result.content is None and result.errors[0].field == "batch_options"
