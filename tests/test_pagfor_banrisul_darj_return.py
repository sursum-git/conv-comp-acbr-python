"""Retorno N8 Banrisul de compatibilidade ACBr, somente para conferência."""

from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_banrisul_tax_return
from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul_tax_return import batch, content, n, w, z


def n8(sequence=1, reference="GUIA-0001", **changes):
    fields = {
        1: f"04100013{sequence:05d}N000", 18: reference, 38: "BANCO-0001", 58: "CONTRIBUINTE",
        88: "10122026", 96: "000000000012345", 111: "000059", 117: "01",
        119: "12345678000195", 133: "12345678", 141: "DOC-ORIGEM-12345",
        157: "000000000010000", 172: "000000000001000", 187: "000000000001000",
        202: "000000000000345", 217: "18122026", 225: "122026", 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


@pytest.mark.parametrize("complements", [(), (w(), w(sequence=3), z(sequence=4))])
def test_darj_n8_107_preserves_fields_and_never_settles(complements):
    row = n8()
    result = parse_banrisul_tax_return(content(batch(row, *complements, form="21", version="107")))
    group, = result.batches
    item, = group.payments
    assert (result.file_version, group.version, group.form) == ("107", "107", "21")
    assert item.raw_guide == row[110:230].decode("latin-1")
    assert item.is_settled is False
    assert (item.darj.revenue_code, item.darj.state_registration, item.darj.origin_document) == (
        "000059", "12345678", "DOC-ORIGEM-12345",
    )
    assert (item.darj.principal_amount, item.darj.monetary_update_amount,
            item.darj.mora_amount, item.darj.penalty_amount) == (
        Decimal("100"), Decimal("10"), Decimal("10"), Decimal("3.45"),
    )
    assert (item.darj.due_date, item.darj.period_or_installment) == (date(2026, 12, 18), "122026")
    assert (item.guide.tax_code, item.guide.period, item.guide.principal, item.guide.penalty,
            item.guide.interest, item.guide.monetary_update, item.guide.due_date) == (
        "21", "122026", Decimal("100"), Decimal("3.45"), Decimal("10"), Decimal("10"), date(2026, 12, 18),
    )
    assert len(item.tax_complements) == (2 if complements else 0)
    assert (item.authentication is not None) is bool(complements)


def test_darj_n8_keeps_unparseable_amount_and_date_for_manual_review():
    row = n8(p157="X" * 15, p217="32132026")
    item, = parse_banrisul_tax_return(content(batch(row, form="21", version="107"))).batches[0].payments
    assert item.raw_guide == row[110:230].decode("latin-1")
    assert item.darj.principal_amount is None and item.darj.due_date is None
    assert item.is_settled is False


def test_darj_n8_107_preserves_two_payments():
    first = n8()
    second = n8(sequence=2, reference="GUIA-0002", p96="000000000000100")
    payments = parse_banrisul_tax_return(content(batch(first, second, form="21", version="107", total=12445))).batches[0].payments
    assert [item.payer_reference for item in payments] == ["GUIA-0001", "GUIA-0002"]
    assert [item.raw_guide for item in payments] == [row[110:230].decode("latin-1") for row in (first, second)]
    assert all(not item.is_settled for item in payments)


@pytest.mark.parametrize("group", [
    batch(n8(), form="21", version="012"),
    batch(n(), form="17", version="107"),
    batch(n8(), z(), w(sequence=3), form="21", version="107"),
    batch(n8(), z(), z(sequence=3), form="21", version="107"),
    batch(n8(), record((1, "0410001300002B")), form="21", version="107"),
])
def test_rejects_invalid_version_or_complement_order(group):
    with pytest.raises(ValueError):
        parse_banrisul_tax_return(content(group))
