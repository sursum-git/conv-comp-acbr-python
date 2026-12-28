"""Retorno Sicoob de C de retenções, restrito a conferência."""

from decimal import Decimal

import pytest

import pagfor
from test_pagfor_sicoob_account_return import a, b, batch, contents, entry, pix_b, z


def retention(sequence, income_tax):
    return entry(
        "C", (18, f"{income_tax:015d}{456:015d}{789:015d}{1011:015d}{1213:015d}"),
        (93, "00321Z000000000654YX"), (113, f"{1415:015d}"), (128, "CONTA-CREDITADA".ljust(20)),
        seq=sequence,
    )


@pytest.mark.parametrize("reader", [pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return])
def test_repeated_retention_is_preserved_without_automatic_settlement(reader):
    first, second = retention(3, 123), retention(4, 234)
    data = contents(batch(a(), b(), first, second, z(seq=5)))
    payment, = reader(data, production=True).batches[0].payments
    assert tuple(item.sequence for item in payment.retentions) == (3, 4)
    assert tuple(item.income_tax for item in payment.retentions) == (Decimal("1.23"), Decimal("2.34"))
    assert payment.retentions[0].social_security == Decimal("14.15")
    assert all(item.credited_payment_account == "CONTA-CREDITADA" for item in payment.retentions)
    assert payment.raw_c_complements == tuple(item[14:].decode("latin-1") for item in (first, second))
    assert payment.authentication.code == "A" * 64
    assert payment.is_settled is False


@pytest.mark.parametrize("reader", [pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return])
@pytest.mark.parametrize("kind", ["pix", "payroll"])
def test_c_retention_is_not_interpreted_for_pix_or_payroll(reader, kind):
    c = retention(3, 123)
    lot = batch(a((18, "009756")), pix_b(), c, form="45") if kind == "pix" else batch(
        a(), b(), c, service="30", header=((103, "FOLHA".ljust(40)),),
    )
    with pytest.raises(ValueError, match="segmento"):
        reader(contents(lot), production=True)


def test_without_retention_existing_settlement_is_preserved():
    payment, = pagfor.parse_sicoob_account_return(contents(batch(a(), b(), z())), production=True).batches[0].payments
    assert payment.is_settled
    assert payment.retentions == payment.raw_c_complements == ()


@pytest.mark.parametrize("reader", [pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return])
def test_repeated_b_and_c_are_preserved_for_manual_review(reader):
    first_b = b(seq=2)
    second_b = b((211, "SEGUNDO B"), seq=3)
    c = retention(4, 123)
    data = contents(batch(a(), first_b, second_b, c, z(seq=5)))
    item, = reader(data, production=True).batches[0].payments
    assert item.raw_b_complement == first_b[14:].decode("latin-1")
    assert item.raw_b_complements == tuple(row[14:].decode("latin-1") for row in (first_b, second_b))
    assert len(item.retentions) == 1 and item.retentions[0].income_tax == Decimal("1.23")
    assert not item.is_settled


@pytest.mark.parametrize("reader", [pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return])
def test_repeated_b_without_c_still_blocks_automatic_settlement(reader):
    data = contents(batch(a(), b(seq=2), b(seq=3), z(seq=4)))
    item, = reader(data, production=True).batches[0].payments
    assert len(item.raw_b_complements) == 2 and not item.is_settled


@pytest.mark.parametrize("kind", ["pix", "payroll"])
def test_repeated_b_remains_rejected_for_pix_and_payroll(kind):
    if kind == "pix":
        lot = batch(a((18, "009756")), pix_b(seq=2), pix_b(seq=3), form="45")
    else:
        lot = batch(a(), b(seq=2), b(seq=3), service="30", header=((103, "FOLHA".ljust(40)),))
    with pytest.raises(ValueError, match="segmento"):
        pagfor.parse_sicoob_account_return(contents(lot), production=True)
