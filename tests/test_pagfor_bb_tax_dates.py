"""Conferência das datas das guias BB sem perda do complemento original."""

import pytest

from pagfor import parse_bb_tax_return
from test_pagfor_bb_boleto_tax_return import contents, lot, tax


def _with_valid_cnpj(row):
    return row[:118] + b"11222333000181" + row[132:]


@pytest.mark.parametrize("form,start,value", [
    ("17", 134, "002026"), ("17", 134, "142026"), ("17", 134, "130000"),
    ("16", 134, "31022026"), ("16", 134, "00000000"), ("16", 204, "31022026"),
    ("18", 134, "31022026"), ("18", 134, "00000000"),
    ("22", 134, "31022026"), ("22", 167, "132026"), ("22", 167, "000000"),
    ("23", 134, "00000000"), ("24", 167, "142026"),
])
def test_bb_tax_invalid_dates_are_preserved_for_manual_review(form, start, value):
    row = _with_valid_cnpj(tax(form=form))
    row = row[:start] + value.encode("ascii") + row[start + len(value):]
    item = parse_bb_tax_return(contents(lot(row, form=form), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_complement == row[110:230].decode("ascii")
    assert item.is_settled is False


@pytest.mark.parametrize("competence", ["122026", "132026"])
def test_bb_gps_accepts_valid_competence_including_thirteenth_salary(competence):
    row = _with_valid_cnpj(tax(form="17"))
    row = row[:134] + competence.encode("ascii") + row[140:]
    item = parse_bb_tax_return(contents(lot(row, form="17"), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.is_settled is True


def test_bb_darj_installment_is_not_interpreted_as_calendar_date_for_automatic_settlement():
    row = _with_valid_cnpj(tax(form="21"))
    row = row[:224] + b"000003" + row[230:]
    item = parse_bb_tax_return(contents(lot(row, form="21"), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_complement == row[110:230].decode("ascii")
    assert item.is_settled is False


@pytest.mark.parametrize("due_date", ["31022026", "01010000"])
def test_bb_darj_invalid_due_date_stays_for_review(due_date):
    row = _with_valid_cnpj(tax(form="21"))
    row = row[:216] + due_date.encode("ascii") + row[224:]
    item = parse_bb_tax_return(contents(lot(row, form="21"), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_complement == row[110:230].decode("ascii")
    assert item.is_settled is False
