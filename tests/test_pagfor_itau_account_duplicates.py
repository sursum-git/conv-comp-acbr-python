import pytest

from pagfor import parse_itau_account_return, parse_itau_return
from test_pagfor_itau_account_return import a, change, file, lot, z


@pytest.mark.parametrize("across_batches", (False, True))
def test_direct_and_mixed_require_review_for_repeated_bank_number(across_batches):
    if across_batches:
        lots = (lot(a()), lot(a(number=2), number=2))
    else:
        lots = (lot(a(), a(seq=2), total=24690),)
    content = file(*lots)
    for reader in (parse_itau_account_return, parse_itau_return):
        payments = [payment for batch in reader(content, production=True).batches for payment in batch.payments]
        assert len(payments) == 2 and all(not payment.is_settled for payment in payments)
        assert [payment.our_number for payment in payments] == ["000BancoNumero1"] * 2


def test_direct_and_mixed_require_review_for_repeated_authentication():
    second_a = change(a(number=2), 135, "OUTRO-NUMERO-2".ljust(15))
    second_z = change(change(z(), 4, "0002"), 104, "OUTRO-NUMERO-2".ljust(15))
    content = file(lot(a(), z()), lot(second_a, second_z, number=2))
    for reader in (parse_itau_account_return, parse_itau_return):
        payments = [batch.payments[0] for batch in reader(content, production=True).batches]
        assert all(not payment.is_settled for payment in payments)
        assert payments[0].authentication.code == payments[1].authentication.code


def test_distinct_identifiers_continue_to_allow_settlement():
    second = change(a(number=2), 135, "OUTRO-NUMERO-2".ljust(15))
    content = file(lot(a()), lot(second, number=2))
    for reader in (parse_itau_account_return, parse_itau_return):
        assert all(batch.payments[0].is_settled for batch in reader(content, production=True).batches)
