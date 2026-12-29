"""Endereço da empresa no header de lote SISPAG."""

from dataclasses import replace

import pytest

from pagfor import ItauPagForGenerator, ItauPayrollPayment, ItauPayrollStatementInstruction, PostalAddress
from test_pagfor_itau import remittance  # noqa: F401
from test_pagfor_itau_payroll_statement import wrapped


ADDRESS = PostalAddress("Rua das Árvores", "123", "Belo Horizonte", "30101000", "MG", "Sala 9")


def test_header_address_preserves_all_other_records_and_defaults(remittance):
    generator = ItauPagForGenerator()
    original = generator.generate(remittance)
    assert generator.generate(remittance, batch_address=None).content == original.content
    result = generator.generate(remittance, batch_address=ADDRESS)
    assert not result.errors
    before = original.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    expected = "RUA DAS ARVORES".ljust(30) + "00123" + "SALA 9".ljust(15) + "BELO HORIZONTE".ljust(20) + "30101000MG"
    assert rows[1][142:222] == expected
    assert rows[1][:142] == before[1][:142] and rows[1][222:] == before[1][222:]
    assert rows[0] == before[0] and rows[2:] == before[2:]


def test_multilote_addresses_are_independent_and_atomic(remittance):
    generator = ItauPagForGenerator()
    second = replace(ADDRESS, street="Rua Dois", number="7")
    result = generator.generate_batches((remittance, remittance), batch_addresses=(ADDRESS, second))
    assert not result.errors
    headers = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    assert headers[0][142:177] == "RUA DAS ARVORES".ljust(30) + "00123"
    assert headers[1][142:177] == "RUA DOIS".ljust(30) + "00007"
    assert generator.generate_batches((remittance, remittance), batch_addresses=(ADDRESS,)).errors
    bad = replace(second, neighborhood="Centro")
    result = generator.generate_batches((remittance, remittance), batch_addresses=(ADDRESS, bad))
    assert result.content is None and result.errors[0].field == "neighborhood"


def test_payroll_header_purpose_and_address_do_not_conflict(remittance):
    payroll = ItauPayrollPayment(remittance.payments[0], history_code="HP01")
    result = ItauPagForGenerator().generate(replace(remittance, payments=(payroll,)), batch_address=ADDRESS)
    assert not result.errors
    header = result.content.decode("ascii").splitlines()[1]
    assert header[32:36] == "1707" and header[142:172] == "RUA DAS ARVORES".ljust(30)


def test_payroll_statement_maintenance_preserves_purpose_and_records(remittance):
    payment = replace(wrapped(remittance), history_code="HP01")
    command = ItauPayrollStatementInstruction(payment, "ITAU-123", "change")
    source = replace(remittance, payments=(command,))
    generator = ItauPagForGenerator()
    original = generator.generate(source)
    result = generator.generate(source, batch_address=ADDRESS)
    assert not original.errors and not result.errors
    before = original.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][32:36] == "1707" and rows[1][102:104] == "01"
    assert rows[1][142:172] == "RUA DAS ARVORES".ljust(30)
    assert rows[0] == before[0] and rows[2:] == before[2:]


@pytest.mark.parametrize("address,field", [
    (replace(ADDRESS, number="S/N"), "number"),
    (replace(ADDRESS, postal_code="00000000"), "postal_code"),
    (replace(ADDRESS, neighborhood="Centro"), "neighborhood"),
])
def test_rejects_unrepresentable_address(remittance, address, field):
    result = ItauPagForGenerator().generate(remittance, batch_address=address)
    assert result.content is None and result.errors[0].field == field
