"""Retorno N8 do perfil ACBr, preservado para conferência sem baixa."""

from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_tax_return import file


def n8(sequence=1, reference="28", **changes):
    fields = {
        1: f"10400013{sequence:05d}N000", 18: reference, 58: "Contribuinte Exemplo",
        88: "15122026", 96: "000000000012345", 111: "000059", 117: "01",
        119: "12345678000195", 133: "12345678", 141: "DOC-ORIGEM-12345",
        157: "000000000010000", 172: "000000000001000", 187: "000000000001000",
        202: "000000000000345", 217: "18122026", 225: "122026", 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


@pytest.mark.parametrize("production", [True, False])
def test_caixa_darj_return_reads_acbr_n8_without_automatic_settlement(production):
    row = n8()
    result = pagfor.parse_caixa_tax_return(file(row, form="21"), production=production)
    batch, = result.batches
    payment, = batch.payments
    assert batch.form == "21" and batch.total_amount == Decimal("123.45")
    assert payment.raw_guide == row[110:230].decode("latin-1")
    assert payment.is_settled is False
    guide = payment.darj
    assert (guide.revenue_code, guide.registration_type, guide.registration_number) == (
        "000059", "01", "12345678000195",
    )
    # 133-134 não é um código de forma: pertence à inscrição estadual.
    assert (guide.state_registration, guide.origin_document) == ("12345678", "DOC-ORIGEM-12345")
    assert (guide.principal_amount, guide.monetary_update_amount, guide.mora_amount, guide.penalty_amount) == (
        Decimal("100"), Decimal("10"), Decimal("10"), Decimal("3.45"),
    )
    assert (guide.due_date, guide.period_or_installment) == (date(2026, 12, 18), "122026")


def test_caixa_darj_return_keeps_unparseable_amounts_and_dates_for_review():
    row = n8(p157="X" * 15, p217="32132026")
    item, = pagfor.parse_caixa_tax_return(file(row, form="21"), production=True).batches[0].payments
    assert item.raw_guide == row[110:230].decode("latin-1")
    assert item.darj.principal_amount is None and item.darj.due_date is None
    assert item.is_settled is False


def test_caixa_darj_return_preserves_multiple_physical_records():
    first = n8(reference="28")
    second = n8(sequence=2, reference="29", p96="000000000000100")
    batch, = pagfor.parse_caixa_tax_return(file(first, second, form="21", total=12445), production=True).batches
    assert [item.payer_reference for item in batch.payments] == ["28", "29"]
    assert [item.raw_guide for item in batch.payments] == [r[110:230].decode("latin-1") for r in (first, second)]
    assert all(not item.is_settled for item in batch.payments)


@pytest.mark.parametrize("segment", ["B", "W", "Z"])
def test_caixa_darj_return_rejects_complements_without_caixa_contract(segment):
    complement = record((1, f"1040001300002{segment}"))
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(n8(), complement, form="21"), production=True)
