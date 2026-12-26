"""A remessa não pode ignorar dados bancários explicitamente informados."""

from dataclasses import replace

import pytest

from test_pagfor_banrisul import cancel_transfer, external, generate, remittance


@pytest.mark.parametrize("kind", ["internal", "ted"])
@pytest.mark.parametrize("field,value", [("ispb", "12345678"), ("bb_conventional_b", True)])
@pytest.mark.parametrize("cancellation", [False, True])
def test_regular_transfer_rejects_unhandled_account_payment_fields(remittance, kind, field, value, cancellation):
    payment = remittance.payments[0]
    if kind == "ted":
        payment = external(payment, "TED", "018", "00010")
    payment = replace(payment, **{field: value})
    data = replace(remittance, payments=(payment,))
    result = cancel_transfer(data) if cancellation else generate(data)
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, payment.reference)
