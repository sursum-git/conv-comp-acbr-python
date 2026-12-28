"""Interoperabilidade estrutural dos complementos e do DARJ Itaú/ACBr."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_itau_account_return import z
from test_pagfor_itau_account_return import file
from test_pagfor_itau_boleto_tax_return import GPS as RETURN_GPS, batch
from test_pagfor_itau_tributos import CNPJ, DARJ, GPS, LICENSE, generate, tax_segment_b


def synthetic_return(result):
    assert not result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:14] + b"080" + rows[0][17:]
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return rows


def content(rows):
    return b"\r\n".join(rows) + b"\r\n"


def test_licensing_structural_return_preserves_values_without_settlement():
    rows = synthetic_return(generate(replace(LICENSE, due_date=date(2026, 12, 12))))
    for parser in (pagfor.parse_itau_tax_return, pagfor.parse_itau_return):
        batch, = parser(content(rows), production=True).batches
        payment, = batch.payments
        assert batch.form == "26" and payment.tax_type == "  "
        assert payment.payment_date == LICENSE.payment_date
        assert payment.payment_amount == LICENSE.amount
        assert payment.taxpayer_document == LICENSE.taxpayer_tax_id
        assert payment.tax_totals == (LICENSE.amount, Decimal("0"), Decimal("0"), LICENSE.amount)
        assert payment.raw_tax_data == rows[2][17:195].decode("ascii")
        assert not payment.is_settled


def test_repeated_tax_b_keeps_every_complement_and_never_settles():
    guide = pagfor.ItauTaxSegmentBPayment(GPS, (tax_segment_b(), tax_segment_b(tax_id=CNPJ)))
    rows = synthetic_return(generate(guide))
    for parser in (pagfor.parse_itau_tax_return, pagfor.parse_itau_return):
        payment, = parser(content(rows), production=True).batches[0].payments
        assert payment.raw_b_complement == rows[3][14:].decode("ascii")
        assert payment.raw_b_complements == tuple(row[14:].decode("ascii") for row in rows[3:5])
        assert not payment.is_settled


def test_repeated_b_forces_review_of_otherwise_eligible_guide():
    b = record((1, "3410001300001B"), (139, "0" * 28))
    totals = (12000, 200, 145, 12345)
    one = pagfor.parse_itau_tax_return(file(batch(RETURN_GPS, b, z(), form="17", totals=totals)), production=True)
    two = pagfor.parse_itau_tax_return(file(batch(RETURN_GPS, b, b, z(), form="17", totals=totals)), production=True)
    assert one.batches[0].payments[0].is_settled
    assert not two.batches[0].payments[0].is_settled


def test_darj_acbr_trailer_and_sispag_trailer_remain_distinct():
    rows = synthetic_return(generate(DARJ))
    result = pagfor.parse_itau_tax_return(content(rows), production=True).batches[0]
    assert result.trailer_profile == "acbr_darj_18"
    assert result.total_amount == Decimal("109.06")
    assert result.totals == (None, None, None, Decimal("109.06"))
    payment, = result.payments
    assert payment.payment_amount == Decimal("109.06") and not payment.is_settled
    assert payment.tax_totals == (Decimal("100.00"), Decimal("0"), Decimal("9.06"), Decimal("109.06"))
    # O perfil bancário mantém os quatro acumuladores de 14 posições do manual.
    values = "".join(f"{value:014d}" for value in (10000, 0, 906, 10906)).encode()
    rows[-2] = rows[-2][:23] + values + b" " * 151 + rows[-2][230:]
    batch = pagfor.parse_itau_tax_return(content(rows), production=True).batches[0]
    assert batch.trailer_profile == "sispag"
    assert batch.totals == (Decimal("100.00"), Decimal("0"), Decimal("9.06"), Decimal("109.06"))
    assert not batch.payments[0].is_settled


def test_b_after_authentication_remains_invalid():
    guide = pagfor.ItauTaxSegmentBPayment(GPS, (tax_segment_b(),))
    rows = synthetic_return(generate(guide))
    rows[3:4] = [z(), rows[3]]
    rows[-2] = rows[-2][:17] + f"{len(rows) - 2:06d}".encode() + rows[-2][23:]
    rows[-1] = rows[-1][:23] + f"{len(rows):06d}".encode() + rows[-1][29:]
    with pytest.raises(ValueError):
        pagfor.parse_itau_tax_return(content(rows))
