"""Endereço opcional nos lotes especiais Santander."""

from dataclasses import replace

import pytest

from pagfor import PostalAddress, SantanderPagForGenerator, SantanderScheduleInstruction
from test_pagfor_santander import payroll_payment, remittance  # noqa: F401
from test_pagfor_santander_vehicle_query import query  # noqa: F401


ADDRESS = PostalAddress("Rua das Flores", "42", "São Paulo", "01310100", "SP", complement="Sala 2")


def _assert_address(before, after, *, message=None):
    assert before[0] == after[0] and before[2:] == after[2:]
    assert after[1][:102] == before[1][:102] and after[1][222:] == before[1][222:]
    assert after[1][102:142] == (message or b" " * 40)
    assert after[1][142:222] == (b"RUA DAS FLORES".ljust(30) + b"00042" + b"SALA 2".ljust(15)
                                      + b"SAO PAULO".ljust(20) + b"01310100SP")


def test_vehicle_query_header_preserves_details(remittance, query):
    generator = SantanderPagForGenerator()
    batch = replace(remittance, payments=(query,))
    original = generator.generate_vehicle_tax_query(batch)
    changed = generator.generate_vehicle_tax_query(batch, batch_message="Consulta", company_address=ADDRESS)
    assert not original.errors and not changed.errors
    _assert_address(original.content.splitlines(), changed.content.splitlines(), message=b"CONSULTA".ljust(40))
    assert generator.generate_vehicle_tax_query(batch, company_address=replace(ADDRESS, neighborhood="Centro")).errors


@pytest.mark.parametrize("maintenance", [False, True])
def test_payroll_address_preserves_reserved_message_and_movements(remittance, maintenance):
    generator = SantanderPagForGenerator()
    payment = payroll_payment(remittance)
    entry = SantanderScheduleInstruction(payment, "BANK-1", "cancel") if maintenance else payment
    batch = replace(remittance, payments=(entry,))
    method = generator.generate_payroll_maintenance if maintenance else generator.generate_payroll
    original = method(batch)
    changed = method(batch, company_address=ADDRESS)
    assert not original.errors and not changed.errors
    _assert_address(original.content.splitlines(), changed.content.splitlines())
    assert method(batch, company_address=replace(ADDRESS, number="12A")).errors


@pytest.mark.parametrize("maintenance", [False, True])
def test_payroll_batch_addresses_are_per_lot_and_atomic(remittance, maintenance):
    generator = SantanderPagForGenerator()
    payment_a = payroll_payment(remittance, reference="A")
    payment_b = payroll_payment(remittance, reference="B", account_type="03")
    first = SantanderScheduleInstruction(payment_a, "BANK-1", "block") if maintenance else payment_a
    second = SantanderScheduleInstruction(payment_b, "BANK-2", "cancel") if maintenance else payment_b
    batches = (replace(remittance, payments=(first,)), replace(remittance, payments=(second,)))
    method = generator.generate_payroll_maintenance_batches if maintenance else generator.generate_payroll_batches
    baseline = method(batches)
    result = method(batches, company_addresses=(ADDRESS, None))
    assert not baseline.errors and not result.errors
    before, after = baseline.content.splitlines(), result.content.splitlines()
    headers_before = [row for row in before if row[7:8] == b"1"]
    headers_after = [row for row in after if row[7:8] == b"1"]
    assert headers_after[0][102:142] == b" " * 40
    assert headers_after[0][142:172] == b"RUA DAS FLORES".ljust(30)
    assert headers_after[1] == headers_before[1]
    assert [row for row in before if row[7:8] != b"1"] == [row for row in after if row[7:8] != b"1"]
    assert method(batches, company_addresses=(ADDRESS,)).errors
    invalid = method(batches, company_addresses=(ADDRESS, replace(ADDRESS, neighborhood="Centro")))
    assert invalid.content is None and invalid.errors[0].field == "neighborhood"
