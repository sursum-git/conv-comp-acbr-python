from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import BankAccount, Beneficiary, IdentifiedParty, PagForGenerator, PixTransferPayment
from test_pagfor_banco_do_brasil import remittance


def payment(account, **options):
    return PixTransferPayment(
        Beneficiary("Fornecedor", "12345678901", account), date(2026, 12, 8), Decimal("12.34"),
        "12345678901200001234", None, **options,
    )


@pytest.mark.parametrize("account_type", ("01", "02", "03"))
def test_pix_by_account_writes_compe_and_account_type(remittance, account_type):
    account = BankAccount("237", "1234", "5", "678901", "2", account_type=account_type)
    result = PagForGenerator().generate(replace(remittance, payments=(payment(account, pix_txid="TX42"),)))
    assert not result.errors
    header, batch, a, b, trailer, end = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, trailer, end))
    assert batch[7:16] == "1C2045003"
    assert a[13:23] == "A000009237"
    assert a[23:43] == "0123450000006789012 "
    assert b[13:32] == "B0051" + "00012345678901"
    assert b[32:67] == "TX42".ljust(35)
    assert b[67:127] == " " * 60
    assert b[127:226] == account_type.ljust(99)
    assert b[226:] == "0" * 14
    assert trailer[17:41] == "000004" + f"{1234:018d}"


def test_pix_by_account_uses_ispb_when_compe_absent(remittance):
    account = BankAccount("000", "1", " ", "98765", " ", account_type="02")
    result = PagForGenerator().generate(replace(remittance, payments=(payment(account, ispb="12345678"),)))
    assert not result.errors
    a, b = result.content.decode("ascii").splitlines()[2:4]
    assert a[20:23] == "000" and a[23:43] == "00001 000000098765  "
    assert b[14:17] == "005" and b[127:129] == "02" and b[232:240] == "12345678"


def test_pix_by_account_accepts_zero_branch_when_supplied(remittance):
    account = BankAccount("000", "0000", " ", "98765", " ", account_type="02")
    result = PagForGenerator().generate(replace(remittance, payments=(payment(account, ispb="12345678"),)))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[2][23:28] == "00000"


def test_pix_by_key_and_account_can_share_batch_and_pix_batches(remittance):
    account = BankAccount("001", "1234", "5", "765432", "1", account_type="01")
    by_account = payment(account)
    by_key = PixTransferPayment(IdentifiedParty("Favorecido", "12345678901"), date(2026, 12, 8),
                                Decimal("3.00"), "65432178901200005678", "pix@example.com")
    lot = replace(remittance, payments=(by_account, by_key))
    result = PagForGenerator().generate_batches((lot, replace(lot, payments=(by_account,))))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[14:17] for row in rows if row[7] == "3" and row[13] == "B"] == ["005", "002", "005"]
    assert rows[-1][17:29] == "000002000012"


@pytest.mark.parametrize(("item", "field"), [
    (payment(BankAccount("000", "1", "1", "123", "1", account_type="01")), "ispb"),
    (payment(BankAccount("000", "1", "1", "123", "1", account_type="01"), ispb="00000000"), "ispb"),
    (payment(BankAccount("237", "1", "1", "123", "1", account_type="01"), ispb="12345678"), "ispb"),
    (payment(BankAccount("237", "1", "1", "0000", "1", account_type="01")), "account_number"),
    (payment(BankAccount("237", "1", "1", "123", "1")), "account_type"),
    (payment(BankAccount("237", "1", "1", "123", "1", account_type="02", payment_account_number="1" * 20)), "payment_account_number"),
    (payment(BankAccount("001", "1", "1", "123", "1", branch_account_digit="2", account_type="01")), "branch_account_digit"),
    (PixTransferPayment(IdentifiedParty("Favorecido", "12345678901"), date(2026, 12, 8), Decimal("1"),
                        "12345678901200001234", None), "beneficiary"),
])
def test_pix_by_account_rejects_unrepresentable_data(remittance, item, field):
    result = PagForGenerator().generate(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == field
