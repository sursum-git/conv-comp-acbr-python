from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import os
from pathlib import Path
import subprocess
import sys

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance


def remittance(*payments):
    origin = BankAccount("422", "112", " ", "45", "3", "X", account_type="27")
    return PaymentRemittance(Company("Indústria", "12345678000195", origin, "Saf-123"),
                             8, datetime(2026, 12, 10, 9, 8, 7), payments)


def payment(method=None, **changes):
    bank, chamber, purpose = {None: ("422", "000", None), "TED": ("341", "018", "00010"),
                              "DOC": ("341", "700", "07")}[method]
    account = BankAccount(bank, "4567", "9", "987654321012", "8", "Y")
    supplier = Beneficiary("João", "01234567890", account)
    return replace(AccountPayment(supplier, date(2026, 12, 15), Decimal("19.95"), "NF-1",
                                  chamber, method, purpose), **changes)


def generate(value):
    return pagfor.SafraPagForGenerator().generate(value)


def test_header_and_batch_split_origin_but_keep_twelve_digit_destination():
    first = payment(ispb="01234567")
    second = payment(reference="NF-2", amount=Decimal("0.05"))
    result = generate(remittance(first, second))
    assert result.errors == ()
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in lines] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = lines
    assert header[:17] == "42200000" + " " * 9
    assert batch[:17] == "42200011C2001000 "
    for line in (header, batch):
        assert line[17:72] == "212345678000195" + "Saf-123".ljust(20) + "00112 0000270000453X"
        assert line[72:102] == "INDUSTRIA".ljust(30)
    assert header[102:] == "BANCO SAFRA S.A".ljust(40) + "11012202609080700000810301600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "4220001300001A0000004220456799876543210128Y"
    assert a[43:93] == "JOAO".ljust(30) + "NF-1".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert b[:32] == "4220001300002B   100001234567890"
    assert b[225:] == " 00000001234567"
    assert (a2[8:14], b2[8:14], b2[225:]) == ("00003A", "00004B", " " + "0" * 14)
    assert subtotal[0:41] == "42200015" + " " * 9 + "000006000000000000002000"
    assert trailer[0:29] == "42299999" + " " * 9 + "000001000008"


@pytest.mark.parametrize("method,wire,purpose", [("TED", "018341", "  00010"), ("DOC", "700341", "07     ")])
def test_form_03_omits_ispb(method, wire, purpose):
    result = generate(remittance(payment(method, amount=Decimal("4999.99"), ispb="01234567")))
    assert result.errors == ()
    _, batch, a, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2003000"
    assert a[17:23] == wire
    assert a[217:224] == purpose
    assert b[225:] == " 000000" + " " * 8


@pytest.mark.parametrize("field,value", [
    ("account_type", None), ("account_type", "1234567"), ("account_type", "A01"),
    ("account_number", "1234567"), ("account_number", "12-345"), ("bank_code", "001"),
])
def test_rejects_invalid_origin_account(field, value):
    value_rem = remittance(payment())
    origin = replace(value_rem.company.bank_account, **{field: value})
    result = generate(replace(value_rem, company=replace(value_rem.company, bank_account=origin)))
    assert result.content is None
    assert [error.field for error in result.errors] == [field]


@pytest.mark.parametrize("first_method,second_method,changes,field", [
    ("TED", "DOC", {}, "transfer_method"), (None, "TED", {}, "transfer_method"),
    ("DOC", "DOC", {"amount": Decimal("5000")}, "amount"),
    ("TED", "TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    (None, None, {"ispb": "A2345678"}, "ispb"), (None, None, {"ispb": "123456789"}, "ispb"),
])
def test_invalid_second_payment_is_atomic(first_method, second_method, changes, field):
    result = generate(remittance(payment(first_method), payment(second_method, reference="NF-2", **changes)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "NF-2")


def test_test_mode_rejected():
    result = generate(replace(remittance(payment()), test_mode=True))
    assert result.content is None
    assert [error.field for error in result.errors] == ["test_mode"]


def test_example_writes_a_safra_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "safra.rem"
    run = subprocess.run([sys.executable, str(root / "examples/generate_pagfor_safra.py"), str(output)],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True)
    assert run.returncode == 0, run.stderr
    lines = output.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 6
    assert lines[1][:17] == b"42200011C2001000 "
