"""Campos sem representação no perfil Pix ACBr da Unicred não são descartados."""

from dataclasses import replace

import pytest

from pagfor import BankAccount, Beneficiary
from test_pagfor_unicred_cooperativa import acbr_pix, pix, remittance  # noqa: F401


@pytest.mark.parametrize("key", [None, "contato@example.com"])
@pytest.mark.parametrize("field,value", [
    ("account_type", "02"),
    ("payment_account_number", "12345678901234567890"),
])
def test_unicred_pix_rejects_unrepresented_fields_atomically(remittance, pix, key, field, value):
    account = BankAccount("341", "4321", "1", "123", "8", "X")
    party = Beneficiary("José", "01234567890", account)
    payment = replace(pix, beneficiary=party, pix_key=key)
    valid = acbr_pix(replace(remittance, payments=(payment,)))
    assert not valid.errors

    invalid_party = replace(party, bank_account=replace(account, **{field: value}))
    invalid = replace(payment, beneficiary=invalid_party, reference="PIX-2")
    result = acbr_pix(replace(remittance, payments=(payment, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "PIX-2")
