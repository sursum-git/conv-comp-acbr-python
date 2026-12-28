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
