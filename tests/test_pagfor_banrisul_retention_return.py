"""Retorno Banrisul de C repetidos de fornecedor para conferência."""

from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul_account_return import a, b, batch, content, z


def retention(sequence, amount):
    return record(
        (1, f"04100013{sequence:05d}C"), (18, f"{amount:015d}"),
        (93, "0123400000001234567"), (113, f"{1415:015d}"), (128, "CONTA-CREDITADA"),
    )


@pytest.mark.parametrize("reader", [pagfor.parse_banrisul_account_return, pagfor.parse_banrisul_return])
def test_repeated_retention_preserves_first_replacement_and_all_fields(reader):
    first, second = retention(3, 123), retention(4, 234)
    data = content(batch(a(), b(), first, second, z(5)))
    payment, = reader(data, production=True, payment_file=True).batches[0].payments
    assert payment.replacement_account.sequence == 3
    assert payment.replacement_account.payment_account == "CONTA-CREDITADA"
    assert tuple(item.sequence for item in payment.retentions) == (3, 4)
    assert tuple(item.income_tax for item in payment.retentions) == (Decimal("1.23"), Decimal("2.34"))
    assert payment.retentions[0].social_security == Decimal("14.15")
    assert payment.raw_c_complements == tuple(row[14:].decode("latin-1") for row in (first, second))
    assert payment.authentication.tracking_index == "INDICE" and not payment.is_settled


@pytest.mark.parametrize("profile", ["pix", "payment_account", "payroll"])
def test_repeated_c_remains_rejected_outside_conventional_supplier(profile):
    form = "45" if profile == "pix" else "03" if profile == "payment_account" else "01"
    lot = batch(a(), b(pix=profile == "pix"), retention(3, 123), retention(4, 234), form=form)
    if profile != "pix":
        service = b"23" if profile == "payment_account" else b"30"
        lot[0] = lot[0][:9] + service + lot[0][11:]
    parser = pagfor.parse_banrisul_payroll_return if profile == "payroll" else pagfor.parse_banrisul_account_return
    with pytest.raises(ValueError, match="segmento"):
        parser(content(lot))


def test_without_c_keeps_existing_settlement():
    payment, = pagfor.parse_banrisul_account_return(content(batch(a(), b(), z(3))),
                                                    production=True, payment_file=True).batches[0].payments
    assert payment.is_settled
    assert payment.retentions == payment.raw_c_complements == ()
