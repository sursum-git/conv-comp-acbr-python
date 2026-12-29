"""Composição Unicred de lotes e rejeição atômica."""

from dataclasses import replace
from decimal import Decimal

from pagfor import UnicredCooperativaPagForGenerator
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_unicred_cooperativa import boleto, concession, darj, pix, remittance  # noqa: F401


def test_lotes_preservam_registros_e_perfis(remittance, boleto, concession, darj, pix):
    generator = UnicredCooperativaPagForGenerator()
    batches = (remittance, replace(remittance, payments=(boleto,)), replace(remittance, payments=(pix,)),
               replace(remittance, payments=(concession,)), replace(remittance, payments=(_gps(),)),
               replace(remittance, payments=(darj,)))
    options = ({}, {"dda": True}, {"pix_profile": "acbr_compatibility"},
               {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"},
               {"tax_profile": "acbr_compatibility"}, {"darj_profile": "acbr_compatibility"})
    originals = [generator.generate(batch, **option) for batch, option in zip(batches, options)]
    assert all(not result.errors for result in originals)
    result = generator.generate_batches(batches, batch_options=options)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    expected = []
    for number, original in enumerate(originals, 1):
        expected.extend(row[:3] + f"{number:04d}" + row[7:]
                        for row in original.content.decode("ascii").splitlines()[1:-1])
    assert rows[1:-1] == expected
    assert rows[-1][17:29] == f"000006{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)
    assert generator.generate_batches((remittance,)).content == generator.generate(remittance).content


def test_rejeita_lote_invalido_e_contexto_incompativel_sem_saida(remittance):
    generator = UnicredCooperativaPagForGenerator()
    invalid = replace(remittance, payments=(replace(remittance.payments[0], amount=Decimal("0")),))
    result = generator.generate_batches((remittance, invalid))
    assert result.content is None and result.errors[0].field == "amount"
    result = generator.generate_batches((remittance, replace(remittance, sequence=remittance.sequence + 1)))
    assert result.content is None and result.errors[0].field == "sequence"
    for options in (({},), ({}, {"unknown": True})):
        result = generator.generate_batches((remittance, remittance), batch_options=options)
        assert result.content is None and result.errors[0].field == "batch_options"


def test_perfis_rejeitam_origem_nao_representada(remittance, boleto, concession, darj, pix):
    generator = UnicredCooperativaPagForGenerator()
    scenarios = (
        (remittance.payments[0], {}),
        (boleto, {}),
        (pix, {"pix_profile": "acbr_compatibility"}),
        (concession, {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
        (concession, {"concession_profile": "unimed_lavras_2023", "concession_service": "22"}),
        (_gps(), {"tax_profile": "acbr_compatibility"}),
        (darj, {"darj_profile": "acbr_compatibility"}),
    )
    for payment, options in scenarios:
        batch = replace(remittance, payments=(payment,))
        assert generator.generate(batch, **options).errors == ()
        origin = replace(batch.company.bank_account, payment_account_number="12345678901234567890")
        invalid = replace(batch, company=replace(batch.company, bank_account=origin))
        result = generator.generate(invalid, **options)
        assert result.content is None and result.errors[0].field == "payment_account_number"
