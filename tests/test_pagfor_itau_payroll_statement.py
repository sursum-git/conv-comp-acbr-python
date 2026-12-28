"""Geração SISPAG de holerite com rubricas fictícias."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import (ItauPagForGenerator, ItauPayrollPayment, ItauPayrollStatement,
                    ItauPayrollStatementItem, PostalAddress)
from test_pagfor_itau_salary_extras import remittance


def statement():
    return ItauPayrollStatement(
        purpose="01", competence="122026",
        items=(ItauPayrollStatementItem("Salario", Decimal("200"), "credit"),
               ItauPayrollStatementItem("Desconto", Decimal("49.91"), "debit"),
               ItauPayrollStatementItem("Acumulado", Decimal("5"), "accumulated")),
        total_credits=Decimal("200"), total_debits=Decimal("49.91"), net_amount=Decimal("150.09"),
        employee_code="123", job_title="Analista", availability_days=2,
        vacation_start=date(2026, 12, 1), vacation_end=date(2026, 12, 10),
        messages=("Mensagem 1", "Mensagem 2"),
    )


def wrapped(remittance, data=None):
    address = PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    return ItauPayrollPayment(remittance.payments[0], address=address, statement=data or statement())


def test_payroll_statement_serializes_d_e_f_and_totals(remittance):
    result = ItauPagForGenerator().generate(replace(remittance, payments=(wrapped(remittance),)))
    assert not result.errors
    header, batch, a, b, d, e1, e2, e3, f, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[8:16] == "C3001040" and batch[102:104] == "01"
    assert [line[8:14] for line in (a, b, d, e1, e2, e3, f)] == ["00001A", "00001B", "00001D", "00001E", "00001E", "00001E", "00001F"]
    assert d[17:23] == "122026" and d[38:53] == "123".ljust(15)
    assert d[83:99] == "0112202610122026" and d[135:180] == f"{20000:015d}{4991:015d}{15009:015d}"
    assert d[225:227] == "02"
    assert e1[17] == "1" and e1[18:48] == "SALARIO".ljust(30) and e1[53:68] == f"{20000:015d}"
    assert e2[17] == "2" and e3[17] == "3"
    assert f[17:65] == "MENSAGEM 1".ljust(48) and f[65:113] == "MENSAGEM 2".ljust(48)
    assert subtotal[17:37] == "000009" + f"{15009:014d}"
    assert trailer[17:29] == "000001000011"
    assert all(len(line) == 240 for line in (header, batch, a, b, d, e1, e2, e3, f, subtotal, trailer))


def test_payroll_groups_four_adjacent_items_and_keeps_integrator_totals(remittance):
    data = statement()
    rubricas = tuple(ItauPayrollStatementItem(f"Item {i}", Decimal(i), "credit") for i in range(1, 6))
    entry = wrapped(remittance, replace(data, items=rubricas, total_credits=Decimal("900"), net_amount=Decimal("10"), messages=()))
    result = ItauPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[13] for row in rows[2:-2]] == ["A", "B", "D", "E", "E"]
    assert rows[5][168:198] == "ITEM 4".ljust(30) and rows[6][18:48] == "ITEM 5".ljust(30)
    assert rows[4][135:150] == f"{90000:015d}" and rows[4][165:180] == f"{1000:015d}"


@pytest.mark.parametrize(("change", "field"), [
    ({"purpose": "06"}, "purpose"), ({"competence": "132026"}, "competence"),
    ({"vacation_end": None}, "vacation_start"), ({"availability_days": 11}, "availability_days"),
    ({"items": (ItauPayrollStatementItem("Teste", Decimal("1"), "outro"),)}, "kind"),
    ({"items": (ItauPayrollStatementItem("Teste", Decimal("1"), "accumulated"),)}, "items"),
    ({"messages": ("1", "2", "3", "4")}, "messages"),
])
def test_payroll_statement_rejects_invalid_data(remittance, change, field):
    result = ItauPagForGenerator().generate(replace(remittance, payments=(wrapped(remittance, replace(statement(), **change)),)))
    assert result.content is None and result.errors[0].field == field


def test_payroll_requires_b_and_matching_batch_purpose(remittance):
    entry = wrapped(remittance)
    generator = ItauPagForGenerator()
    result = generator.generate(replace(remittance, payments=(replace(entry, address=None),)))
    assert result.content is None and result.errors[0].field == "address"
    second = replace(entry, payment=replace(entry.payment, reference="folha-2"), statement=replace(entry.statement, purpose="02"))
    result = generator.generate(replace(remittance, payments=(entry, second)))
    assert result.content is None and result.errors[0].field == "purpose"
