import os
import subprocess
import sys
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    DarjPayment, IdentifiedParty, PaymentRemittance,
)


DAY = date(2026, 12, 15)
ORIGIN = BankAccount("269", "12", "9", "100", "X", "Y")
COMPANY = Company("Comércio", "12345678000195", ORIGIN, "conv-01")
BENEFICIARY = Beneficiary("José", "01234567890", replace(ORIGIN, account_number="9876"))
ACCOUNT = AccountPayment(BENEFICIARY, DAY, Decimal("10.19"), "fAt-01", "000")
BOLETO = BoletoPayment(
    "341" + "1" * 41, "Loja São José", DAY, Decimal("19.91"), Decimal("0.25"), Decimal("0.08"),
    DAY, Decimal("19.74"), "fAt-02", "", IdentifiedParty(COMPANY.name, COMPANY.tax_id),
    IdentifiedParty("Loja São José", "01234567890"),
)
UTILITY = ConcessionPayment("8" + "0" * 43, "Agua Sul", DAY, DAY, Decimal("6.47"), "cOn-03", "Nosso-01")
DARJ = DarjPayment(
    "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
    Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", DAY,
    "DARJ-100", "NOSSO-100",
)


def remittance(*payments):
    return PaymentRemittance(COMPANY, 57, datetime(2026, 12, 10, 8, 9, 2), payments)


def generate(envelope, **options):
    return pagfor.HsbcPagForGenerator().generate(envelope, **options)


def records(*payments):
    result = generate(remittance(*payments))
    assert not result.errors
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in lines)
    return lines


def test_account_file_contains_hsbc_headers_and_physical_totals():
    header, batch, a, b, a2, b2, subtotal, trailer = records(ACCOUNT, replace(ACCOUNT, amount=Decimal("0.12")))
    assert header[:17] == "26900000" + " " * 9
    assert batch[:17] == "26900011C2001020 "
    for line in header, batch:
        assert line[17:102] == ("212345678000195" + "conv-01".ljust(20) + "00012 000000000100X "
                                + "COMERCIO".ljust(30))
    assert header[102:] == "HSBC BANCO DE INVESTIMENTO".ljust(40) + "11012202608090200005702001600CPGY2K" + " " * 63
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000  S" + " " * 17
    assert a[:73] == "2690001300001A00000026900012 000000009876X " + "JOSE".ljust(30)
    assert a[73:135] == "fAt-01".ljust(20) + "15122026R$ " + " " * 17 + "0000000001019N"
    assert a[135:] == " " * 94 + "0" + " " * 10
    assert b == "2690001300002B   100001234567890" + " " * 30 + "00000" + " " * 50 + "00000000" + " " * 115
    assert [a2[8:14], b2[8:14]] == ["00003A", "00004B"]
    assert subtotal == "26900015" + " " * 9 + "000006   000000000001031" + " " * 199
    assert trailer == "26999999" + " " * 9 + "000001000008" + " " * 211


def external(method, chamber, purpose):
    beneficiary = replace(BENEFICIARY, bank_account=replace(ORIGIN, bank_code="341"))
    return replace(ACCOUNT, beneficiary=beneficiary, transfer_method=method, transfer_code=purpose,
                   clearing_house_code=chamber)


@pytest.mark.parametrize("payment,chamber,purpose", [
    (external("TED", "018", "00010"), "018", "  00010"),
    (external("DOC", "700", "17"), "700", "17     "),
])
def test_external_account_uses_form_03_and_correct_purpose(payment, chamber, purpose):
    _, batch, a, *_ = records(payment)
    assert batch[11:16] == "03020"
    assert a[17:23] == chamber + "341"
    assert a[217:224] == purpose


@pytest.mark.parametrize("issuer,form", [("341", "31"), ("269", "30")])
def test_conventional_boleto_preserves_hsbc_j_and_inherited_j52(issuer, form):
    payment = replace(BOLETO, barcode=issuer + "0" * 41)
    _, batch, j, j52, j2, j522, subtotal, trailer = records(payment, payment)
    assert batch[11:16] == form + "020"
    assert j[:99] == "2690001300001J000" + payment.barcode + "LOJA SAO JOSE".ljust(30) + "15122026"
    assert j[99:182] == ("  0000000001991  0000000000025  000000000000815122026"
                         "  0000000001974  0000000000000")
    assert j[182:] == "fAt-02".ljust(20) + " " * 22 + "N" + " " * 15
    assert j52 == ("2690001300002J 0052" + "2012345678000195" + "COMERCIO".ljust(40)
                   + "1000001234567890" + "LOJA SAO JOSE".ljust(40) + "0" * 16 + " " * 93)
    assert [j2[8:14], j522[8:14]] == ["00003J", "00004J"]
    assert subtotal[17:41] == "000006   000000000003948"
    assert trailer[17:29] == "000001000008"


def test_concession_uses_15_digit_amount_and_19_character_bank_reference():
    payment = replace(UTILITY, payment_amount=Decimal("1234567890123.45"), our_number="1234567890123456789")
    _, batch, o, o2, subtotal, trailer = records(payment, replace(UTILITY, our_number=""))
    assert batch[11:16] == "13020"
    assert o == ("2690001300001O000" + payment.barcode + "Agua Sul".ljust(30) + "1512202615122026"
                 + "123456789012345" + "cOn-03".ljust(20) + "1234567890123456789N" + " " * 78)
    assert o2[8:14] == "00002O"
    assert o2[142:162] == " " * 19 + "N"
    assert subtotal[17:41] == "000004   123456789012992"
    assert trailer[17:29] == "000001000006"


def test_darj_acbr_serializes_the_source_envelope():
    result = generate(remittance(DARJ), darj_profile="acbr_compatibility")

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:177] == "02001600CPGY2K"
    assert batch[:17] == "26900011C2221020 "
    assert batch[212:240] == "00000000  S" + " " * 17
    assert detail[:17] == "2690001300001N000"
    assert subtotal[17:41] == "000003   000000000001234"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("first,second,field,reference", [
    (ACCOUNT, replace(ACCOUNT, amount=Decimal("100000000000")), "amount", ACCOUNT.reference),
    (ACCOUNT, replace(ACCOUNT, reference="a" * 17), "reference", "a" * 17),
    (ACCOUNT, replace(ACCOUNT, clearing_house_code="018"), "clearing_house_code", ACCOUNT.reference),
    (external("DOC", "700", "17"), replace(external("DOC", "700", "17"), amount=Decimal("5000")), "amount", ACCOUNT.reference),
    (external("DOC", "700", "17"), external("TED", "018", "00010"), "transfer_method", ACCOUNT.reference),
    (ACCOUNT, UTILITY, "payments", UTILITY.payer_reference),
    (UTILITY, BOLETO, "payments", BOLETO.payer_reference),
    (BOLETO, ACCOUNT, "payments", ACCOUNT.reference),
    (BOLETO, replace(BOLETO, barcode="269" + "9" * 41), "barcode", BOLETO.payer_reference),
    (BOLETO, replace(BOLETO, title_amount=Decimal("100000000000")), "title_amount", BOLETO.payer_reference),
    (BOLETO, replace(BOLETO, pix_key="chave"), "pix_key", BOLETO.payer_reference),
    (BOLETO, replace(BOLETO, pix_txid="id"), "pix_txid", BOLETO.payer_reference),
    (BOLETO, replace(BOLETO, payer=None), "payer", BOLETO.payer_reference),
    (UTILITY, replace(UTILITY, barcode="1" * 44), "barcode", UTILITY.payer_reference),
    (UTILITY, replace(UTILITY, our_number="0" * 20), "our_number", UTILITY.payer_reference),
])
def test_late_invalid_payment_rejects_entire_batch(first, second, field, reference):
    result = generate(remittance(first, second))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, reference)


@pytest.mark.parametrize("envelope,field", [
    (None, "remittance"),
    (remittance(), "payments"),
    (replace(remittance(ACCOUNT), test_mode=True), "test_mode"),
    (replace(remittance(ACCOUNT), sequence=True), "sequence"),
    (replace(remittance(ACCOUNT), generated_at=DAY), "generated_at"),
    (replace(remittance(ACCOUNT), company=replace(COMPANY, bank_account=replace(ORIGIN, bank_code="399"))), "bank_code"),
    (replace(remittance(ACCOUNT), payments=(ACCOUNT,) * 50000), "payments"),
    (replace(remittance(UTILITY), payments=(UTILITY,) * 100000), "payments"),
    (remittance(replace(UTILITY, payment_amount=Decimal("9999999999999.99")), UTILITY), "total"),
])
def test_envelope_limits(envelope, field):
    result = generate(envelope)
    assert result.content is None
    assert [error.field for error in result.errors] == [field]


def test_example_generates_hsbc_file(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "hsbc.rem"
    run = subprocess.run([sys.executable, str(root / "examples/generate_pagfor_hsbc.py"), str(output)],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True)
    assert run.returncode == 0, run.stderr
    lines = output.read_bytes().splitlines()
    assert lines[0][163:177] == b"02001600CPGY2K"
    assert lines[-1][:8] == b"26999999"
