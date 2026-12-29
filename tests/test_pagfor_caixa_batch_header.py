"""Mensagem e endereço opcionais do cabeçalho de lote Caixa."""

from dataclasses import replace

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator, PostalAddress
from test_pagfor_caixa import remittance  # noqa: F401


def test_company_details_are_written_only_to_batch_header(remittance):
    address = PostalAddress("Rua São Paulo", "12A", "São Paulo", "01310100", "SP", complement="Sala 3")
    original = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate(remittance)
    updated = CaixaPagForGenerator(CaixaPagForConfig("07", "T", "Pagamento do mês", address)).generate(remittance)
    assert not original.errors and not updated.errors
    before, after = original.content.splitlines(), updated.content.splitlines()
    assert before[0] == after[0] and before[2:] == after[2:]
    assert after[1][:102] == before[1][:102] and after[1][222:] == before[1][222:]
    assert after[1][102:142] == b"PAGAMENTO DO MES".ljust(40)
    assert after[1][142:172] == b"RUA SAO PAULO".ljust(30)
    assert after[1][172:177] == b"0012A"
    assert after[1][177:192] == b"SALA 3".ljust(15)
    assert after[1][192:212] == b"SAO PAULO".ljust(20)
    assert after[1][212:222] == b"01310100SP"


def test_company_details_are_preserved_in_multilot(remittance):
    payment, = remittance.payments
    address = PostalAddress("Rua Central", "7", "Recife", "50000000", "PE")
    alternative = PostalAddress("Av Nova", "8", "Olinda", "53000000", "PE")
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T", "Mensagem padrão", address))
    second = replace(remittance, payments=(replace(payment, reference="29"),))
    result = generator.generate_batches(
        (remittance, second), batch_messages=(None, "Segundo lote"), batch_addresses=(None, alternative),
    )
    assert not result.errors
    headers = [row for row in result.content.splitlines() if row[7:8] == b"1"]
    assert len(headers) == 2
    assert headers[0][102:142] == b"MENSAGEM PADRAO".ljust(40)
    assert headers[1][102:142] == b"SEGUNDO LOTE".ljust(40)
    assert headers[0][142:172] == b"RUA CENTRAL".ljust(30)
    assert headers[1][142:172] == b"AV NOVA".ljust(30)
    assert generator.generate_batches((remittance, second), batch_messages=("incompleto",)).errors[0].field == "batch_messages"
    bad = generator.generate_batches((remittance, second), batch_addresses=(None, replace(alternative, neighborhood="Centro")))
    assert bad.content is None and bad.errors[0].field == "neighborhood"


def test_cancellation_multilot_accepts_header_overrides(remittance):
    payment, = remittance.payments
    address = PostalAddress("Rua Um", "7", "Recife", "50000000", "PE")
    alternative = replace(address, street="Rua Dois")
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T", "Padrão", address))
    second = replace(remittance, payments=(replace(payment, reference="29"),))
    result = generator.generate_cancellation_batches(
        (remittance, second), operations=("account", "account"),
        original_agreement_code="001234010098", last_file_sequence=6,
        batch_messages=(None, "Exclusões"), batch_addresses=(None, alternative),
    )
    assert not result.errors
    headers = [row for row in result.content.splitlines() if row[7:8] == b"1"]
    assert headers[0][102:142] == b"PADRAO".ljust(40)
    assert headers[1][102:142] == b"EXCLUSOES".ljust(40)
    assert headers[1][142:172] == b"RUA DOIS".ljust(30)
    bad = generator.generate_cancellation_batches(
        (remittance, second), operations=("account", "account"),
        original_agreement_code="001234010098", last_file_sequence=6,
        batch_messages=(None, "B" * 41),
    )
    assert bad.content is None and bad.errors[0].field == "batch_message"


@pytest.mark.parametrize("changes,field", [
    ({"neighborhood": "Centro"}, "neighborhood"),
    ({"postal_code": "12"}, "postal_code"),
    ({"number": "123456"}, "number"),
])
def test_unrepresentable_address_rejects_file(remittance, changes, field):
    address = replace(PostalAddress("Rua Central", "7", "Recife", "50000000", "PE"), **changes)
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T", company_address=address)).generate(remittance)
    assert result.content is None and result.errors[0].field == field


def test_message_too_long_rejects_file(remittance):
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T", batch_message="A" * 41)).generate(remittance)
    assert result.content is None and result.errors[0].field == "batch_message"
