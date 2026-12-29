"""Agência no Pix Itaú destinado a conta de pagamento (SISPAG nota 44)."""

from dataclasses import replace

import pytest

from pagfor import parse_itau_account_return
from test_pagfor_itau import generate, pix_banking_transfer, remittance  # noqa: F401
from test_pagfor_itau_pix_return import change, file, lot, pix_a, pix_b


def payment_account(payment):
    account = replace(
        payment.beneficiary.bank_account,
        account_type="02",
        payment_account_number="12345678901234567890",
        branch_number="1234",
        branch_digit=" ",
        account_number="",
        account_digit=" ",
        branch_account_digit=None,
    )
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))


def test_pix_payment_account_preserves_branch_and_account(remittance, pix_banking_transfer):
    payment = payment_account(pix_banking_transfer)
    result = generate(replace(remittance, payments=(payment,)))
    assert not result.errors
    header, batch, detail, segment_b, subtotal, trailer = result.content.splitlines()
    assert all(len(record) == 240 for record in (header, batch, detail, segment_b, subtotal, trailer))
    assert detail[20:43] == b"00112345678901234567890"
    assert detail[112:114] == b"PG"
    assert detail[224:229] == b"01234"
    assert segment_b[13:17] == b"B05 "
    assert subtotal[17:23] == b"000004" and trailer[17:29] == b"000001000006"


def test_pix_payment_account_return_preserves_branch_for_review():
    detail = change(pix_a("PG"), 225, "01234")
    returned = parse_itau_account_return(file(lot(detail, pix_b(), form="45")), production=True)
    item, = returned.batches[0].payments
    assert item.pix_transfer_type == "PG" and item.raw_pix_a[210:215] == "01234"
    assert not item.is_settled


@pytest.mark.parametrize("changes,field", [
    ({"branch_number": "1A"}, "branch_number"),
    ({"branch_number": "123456"}, "branch_number"),
    ({"account_number": "123"}, "account_number"),
    ({"branch_digit": "0"}, "branch_digit"),
    ({"account_digit": "1"}, "account_digit"),
    ({"branch_account_digit": "9"}, "branch_account_digit"),
])
def test_pix_payment_account_rejects_unrepresentable_fields_atomically(
    remittance, pix_banking_transfer, changes, field,
):
    valid = payment_account(pix_banking_transfer)
    bad_account = replace(valid.beneficiary.bank_account, **changes)
    invalid = replace(valid, reference="invalido", beneficiary=replace(valid.beneficiary, bank_account=bad_account))
    result = generate(replace(remittance, payments=(valid, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "invalido")
