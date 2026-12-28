"""Manutenção de demonstrativos Itaú com dados fictícios."""

from dataclasses import replace

import pytest

from pagfor import ItauPagForGenerator, ItauPayrollStatementInstruction, parse_itau_payroll_return, parse_itau_return
from test_pagfor_itau_payroll_statement import remittance, wrapped


@pytest.mark.parametrize(("action", "movement"), (("include", "004"), ("change", "512"), ("delete", "998")))
def test_statement_maintenance_preserves_original_and_counts_physical_records(remittance, action, movement):
    payment = wrapped(remittance)
    generator = ItauPagForGenerator()
    original = generator.generate(replace(remittance, payments=(payment,))).content.decode("ascii").splitlines()
    instruction = ItauPayrollStatementInstruction(payment, "ITAU-123", action)
    result = generator.generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][8:16] == "C3001040" and rows[1][102:104] == "01"
    assert rows[2] == original[2][:14] + movement + original[2][17:134] + "ITAU-123".ljust(15) + original[2][149:]
    assert rows[3:-2] == original[3:-2]
    assert rows[-2][17:] == f"{len(rows)-2:06d}" + "0" * 56 + " " * 161
    assert rows[-1][17:29] == f"000001{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)


def test_statement_maintenance_without_optional_b_and_mixed_file(remittance):
    payment = replace(wrapped(remittance), address=None, email="")
    instruction = ItauPayrollStatementInstruction(payment, "ITAU-123", "change")
    generator = ItauPagForGenerator()
    first = replace(remittance, payments=(instruction,))
    second = replace(remittance, payments=(wrapped(remittance),))
    result = generator.generate_batches((first, second))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[13] for row in rows if row[7] == "3" and row[3:7] == "0001"] == ["A", "D", "E", "E", "E", "F"]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


def test_generated_statement_maintenance_is_readable_for_review_with_1707(remittance):
    payment = replace(wrapped(remittance), history_code="HP01")
    instruction = ItauPayrollStatementInstruction(payment, "ITAU-123", "change")
    result = ItauPagForGenerator().generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    payload = b"\r\n".join(rows) + b"\r\n"
    for returned in (parse_itau_payroll_return(payload), parse_itau_return(payload)):
        entry, = returned.batches[0].payments
        assert entry.movement == "512" and entry.our_number == "ITAU-123"
        assert [record.segment for record in entry.raw_complements] == ["D", "E", "E", "E", "F"]
        assert not entry.is_settled


def test_statement_maintenance_rejects_missing_ambiguous_or_mixed_instruction(remittance):
    payment = wrapped(remittance)
    instruction = ItauPayrollStatementInstruction(payment, "ITAU-123", "include")
    generator = ItauPagForGenerator()
    for entries, field in (
        ((replace(instruction, our_number=""),), "our_number"),
        ((replace(instruction, our_number="000"),), "our_number"),
        ((instruction, instruction), "our_number"),
        ((replace(instruction, action="cancel"),), "action"),
        ((replace(instruction, payment=replace(payment, statement=None)),), "payment"),
        ((instruction, payment), "payments"),
        ((replace(instruction, payment=replace(payment, address=None, email="a@example.com")),), "address"),
    ):
        result = generator.generate(replace(remittance, payments=entries))
        assert result.content is None and result.errors[0].field == field
