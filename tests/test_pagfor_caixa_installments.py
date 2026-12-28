"""Parcelamento Caixa de acordo com os campos A.25–A.29 do MO37270."""

from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import (
    CaixaInstallmentPayment, CaixaPagForConfig, CaixaPagForGenerator, CaixaRetentionPayment,
)
from test_pagfor_caixa import generate, judicial_deposit, order_payment, remittance, retention
from test_pagfor_caixa_account_return import a, b, change, read


@pytest.mark.parametrize(("frequency", "period", "blocked", "number", "expected"), [
    ("1", 15, False, 0, "03N11500"),
    ("2", 5, True, 2, "03S20502"),
    ("3", 5, False, 1, "03N30501"),
])
def test_installment_fields_and_totals(remittance, frequency, period, blocked, number, expected):
    payment, = remittance.payments
    entry = CaixaInstallmentPayment(payment, 3, blocked, frequency, period, number)
    result = generate(replace(remittance, payments=(entry,)))
    assert not result.errors, result.errors
    _, batch, detail, beneficiary, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2001041"
    assert detail[146:154] == expected
    assert detail[93:101] == "15122026" and detail[119:134] == "000000000012345"
    assert beneficiary[13] == "B" and subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


def test_mixed_installments_retention_and_multilots(remittance, retention):
    payment, = remittance.payments
    first = CaixaInstallmentPayment(CaixaRetentionPayment(payment, (retention,)), 4, True, "2", 30)
    second = replace(payment, reference="29", amount=Decimal("1.00"))
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    result = generator.generate_batches((replace(remittance, payments=(first,)),
                                         replace(remittance, payments=(second,))))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    details = [row for row in rows if row[7] == "3"]
    assert [row[13] for row in details] == ["A", "B", "C", "A", "B"]
    assert details[0][146:154] == "04S23000" and details[3][146:154] == "01N11500"
    assert rows[-1][17:29] == "000002000011"


@pytest.mark.parametrize(("fixture_name", "form"), [("order_payment", "10"), ("judicial_deposit", "71")])
def test_installments_on_order_and_judicial_keep_their_original_fields(remittance, request, fixture_name, form):
    payment = request.getfixturevalue(fixture_name)
    regular = generate(replace(remittance, payments=(payment,)))
    installment = CaixaInstallmentPayment(payment, 3, False, "1", 15)
    result = generate(replace(remittance, payments=(installment,)))
    assert not regular.errors and not result.errors
    before, after = (item.content.decode("ascii").splitlines() for item in (regular, result))
    assert after[1][11:13] == form and after[2][146:154] == "03N11500"
    assert after[2][:146] == before[2][:146] and after[2][154:] == before[2][154:]
    assert after[3:] == before[3:]


@pytest.mark.parametrize(("changes", "field"), [
    ({"installments": 0}, "installments"), ({"installments": 100}, "installments"),
    ({"block_remaining": 1}, "block_remaining"), ({"frequency": "4"}, "frequency"),
    ({"day_or_period": 0}, "day_or_period"), ({"day_or_period": 100}, "day_or_period"),
    ({"frequency": "1", "day_or_period": 32}, "day_or_period"),
    ({"frequency": "3", "day_or_period": 32}, "day_or_period"),
    ({"installment_number": 100}, "installment_number"),
    ({"installments": 1, "installment_number": 1}, "installment_number"),
])
def test_invalid_installment_rejects_all_content(remittance, changes, field):
    entry = CaixaInstallmentPayment(remittance.payments[0], 3, False, "1", 15)
    result = generate(replace(remittance, payments=(replace(entry, **changes),)))
    assert result.content is None and result.errors[0].field == field


def test_installment_cancellation_requires_separate_confirmation(remittance):
    entry = CaixaInstallmentPayment(remittance.payments[0], 3, False, "1", 15)
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_account_cancellation(
        replace(remittance, payments=(entry,)), original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None and result.errors[0].field == "payments"


def test_installment_return_exposes_raw_values_and_stays_manual():
    item = read(change(a(), 147, "03S20502"), b())
    assert (item.installments, item.installment_block_indicator, item.installment_frequency,
            item.installment_day_or_period, item.installment) == ("03", "S", "2", "05", "02")
    assert not item.is_settled
