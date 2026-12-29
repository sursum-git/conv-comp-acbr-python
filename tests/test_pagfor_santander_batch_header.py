"""Mensagem e endereço de empresa no cabeçalho de lotes Santander."""

from dataclasses import replace

import pytest

from pagfor import PostalAddress, SantanderPagForGenerator
from test_pagfor_acbr_darj import DARJ
from test_pagfor_santander import boleto, concession, remittance  # noqa: F401
from test_pagfor_santander_oct import remittance as oct_remittance  # noqa: F401


ADDRESS = PostalAddress("Rua das Flores", "42", "São Paulo", "01310100", "SP", complement="Sala 2")


@pytest.mark.parametrize("kind", ["account", "boleto", "concession", "darj", "oct"])
def test_batch_header_preserves_payment_records(remittance, boleto, concession, oct_remittance, kind):
    generator = SantanderPagForGenerator()
    options = {}
    if kind == "boleto":
        remittance = replace(remittance, payments=(boleto,))
    elif kind == "concession":
        remittance = replace(remittance, payments=(concession,))
    elif kind == "darj":
        remittance = replace(remittance, payments=(DARJ,))
        options = {"darj_profile": "acbr_compatibility"}
    elif kind == "oct":
        remittance = oct_remittance
    original = generator.generate(remittance, **options)
    result = generator.generate(remittance, batch_message="Cobrança mensal", company_address=ADDRESS, **options)
    assert not original.errors and not result.errors
    before, after = original.content.splitlines(), result.content.splitlines()
    assert before[:1] == after[:1] and before[2:] == after[2:]
    assert after[1][:102] == before[1][:102] and after[1][222:] == before[1][222:]
    assert after[1][102:142] == b"COBRANCA MENSAL".ljust(40)
    assert after[1][142:172] == b"RUA DAS FLORES".ljust(30)
    assert after[1][172:177] == b"00042"
    assert after[1][177:192] == b"SALA 2".ljust(15)
    assert after[1][192:212] == b"SAO PAULO".ljust(20)
    assert after[1][212:222] == b"01310100SP"


def test_multibatch_options_apply_per_lot_atomically(remittance, boleto):
    generator = SantanderPagForGenerator()
    remittances = (remittance, replace(remittance, payments=(boleto,)))
    original = generator.generate_batches(remittances)
    result = generator.generate_batches(remittances, batch_messages=("LOTE 1", None),
                                        company_addresses=(None, ADDRESS))
    assert not original.errors and not result.errors
    before, after = original.content.splitlines(), result.content.splitlines()
    assert after[0] == before[0] and after[-1] == before[-1]
    headers = [row for row in after if row[7:8] == b"1"]
    assert headers[0][102:142] == b"LOTE 1".ljust(40)
    assert headers[1][142:172] == b"RUA DAS FLORES".ljust(30)
    assert [row for row in after if row[7:8] not in (b"1", b"0", b"9")] == [
        row for row in before if row[7:8] not in (b"1", b"0", b"9")
    ]
    invalid = generator.generate_batches(remittances, company_addresses=(None, replace(ADDRESS, neighborhood="Centro")))
    assert invalid.content is None and invalid.errors[0].field == "neighborhood"
    wrong_count = generator.generate_batches(remittances, batch_messages=("unico",))
    assert wrong_count.content is None and wrong_count.errors[0].field == "batch_messages"


def test_invalid_address_or_message_returns_no_output(remittance):
    generator = SantanderPagForGenerator()
    invalid = generator.generate(remittance, company_address=replace(ADDRESS, number="12A"))
    assert invalid.content is None and invalid.errors[0].field == "number"
    invalid = generator.generate(remittance, batch_message="X" * 41)
    assert invalid.content is None and invalid.errors[0].field == "batch_message"
