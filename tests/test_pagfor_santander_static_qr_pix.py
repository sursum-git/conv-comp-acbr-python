from dataclasses import replace

import pytest

from pagfor import PixTransferPayment, SantanderPagForGenerator, SantanderStaticQrPixPayment
from test_pagfor_santander import remittance


def pix(remittance, *, txid=None):
    payment, = remittance.payments
    return PixTransferPayment(payment.beneficiary, payment.payment_date, payment.amount, payment.reference,
                              "contato@example.com", pix_txid=txid)


@pytest.mark.parametrize("txid", [None, "", "0123456789", "1" * 25])
def test_static_qr_uses_form_45_ab_and_optional_numeric_txid(remittance, txid):
    item = SantanderStaticQrPixPayment(pix(remittance, txid=txid))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(item,)))
    assert not result.errors
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2045031"
    assert (a[8:14], b[8:14]) == ("00001A", "00002B")
    assert b[14:17] == "02 " and b[32:67] == (txid or "").ljust(35)
    assert b[127:226].rstrip() == "contato@example.com"
    assert subtotal[17:41] == "000004" + f"{2513:018d}"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("txid", ["1" * 26, "ABC123", "12 3", "１２３", 123])
def test_static_qr_rejects_txid_outside_documented_digits(remittance, txid):
    item = SantanderStaticQrPixPayment(pix(remittance, txid=txid))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == "pix_txid"


def test_static_qr_requires_a_key_and_explicit_wrapper(remittance):
    item = pix(remittance, txid="123")
    generator = SantanderPagForGenerator()
    ordinary = generator.generate(replace(remittance, payments=(item,)))
    no_key = generator.generate(replace(remittance, payments=(SantanderStaticQrPixPayment(replace(item, pix_key=None)),)))
    assert ordinary.errors[0].field == "pix_txid"
    assert no_key.errors[0].field == "pix_key"


def test_static_qr_rejects_payment_account_number_when_it_cannot_be_serialized(remittance):
    item = pix(remittance)
    account = replace(item.beneficiary.bank_account, payment_account_number="12345678901234567890")
    item = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(SantanderStaticQrPixPayment(item),)))
    assert result.errors[0].field == "payment_account_number"


@pytest.mark.parametrize("account_type", ["99"])
def test_static_qr_rejects_account_types_not_represented_in_the_key_route(remittance, account_type):
    item = pix(remittance, txid="123")
    account = replace(item.beneficiary.bank_account, account_type=account_type, payment_account_number=None)
    item = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(SantanderStaticQrPixPayment(item),)))
    assert result.content is None and result.errors[0].field == "account_type"


def static_qr_payment_account(remittance):
    item = pix(remittance, txid="123")
    account = replace(item.beneficiary.bank_account, bank_code="001", branch_number="", branch_digit="",
                      account_number="", account_digit="", account_type="02",
                      payment_account_number="00000000000000004567")
    return SantanderStaticQrPixPayment(replace(item, beneficiary=replace(item.beneficiary, bank_account=account)))


def test_static_qr_payment_account_uses_abc_in_service_20(remittance):
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(static_qr_payment_account(remittance),)))
    assert not result.errors
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2045031"
    assert (a[8:14], b[8:14], c[8:14]) == ("00001A", "00002B", "00003C")
    assert a[23:43] == "00000 " + "0" * 12 + "  "
    assert b[32:67] == "123".ljust(35) and b[127:226].rstrip() == "contato@example.com"
    assert c[17:127] == "0" * 110 and c[127:147] == "00000000000000004567" and c[147:] == " " * 93
    assert subtotal[17:41] == "000005" + f"{2513:018d}" and trailer[17:29] == "000001000007"


def test_static_qr_payment_account_and_current_share_a_lot(remittance):
    first = static_qr_payment_account(remittance)
    second = SantanderStaticQrPixPayment(replace(pix(remittance), reference="NF-2"))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003C", "00004A", "00005B"]


def test_static_qr_payment_account_works_as_multilot_entry(remittance):
    generator = SantanderPagForGenerator()
    item = replace(remittance, payments=(static_qr_payment_account(remittance),))
    result = generator.generate_batches((remittance, item))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    pix_lot = [row for row in rows if row[3:7] == "0002"]
    assert pix_lot[0][9:16] == "2045031"
    assert [row[8:14] for row in pix_lot[1:-1]] == ["00001A", "00002B", "00003C"]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


@pytest.mark.parametrize("changes,field", [
    ({"payment_account_number": None}, "payment_account_number"),
    ({"payment_account_number": "1" * 19}, "payment_account_number"),
    ({"payment_account_number": "A" * 20}, "payment_account_number"),
    ({"payment_account_number": "0" * 20}, "payment_account_number"),
    ({"branch_number": "123"}, "branch_number"), ({"account_number": "123"}, "account_number"),
])
def test_static_qr_payment_account_rejects_ignored_or_invalid_information(remittance, changes, field):
    wrapper = static_qr_payment_account(remittance)
    item = wrapper.payment
    account = replace(item.beneficiary.bank_account, **changes)
    item = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(SantanderStaticQrPixPayment(item),)))
    assert result.content is None and result.errors[0].field == field


def test_static_qr_rejects_unrepresented_ispb(remittance):
    item = replace(pix(remittance, txid="123"), ispb="12345678")
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(SantanderStaticQrPixPayment(item),)))
    assert result.content is None and result.errors[0].field == "ispb"


def test_static_qr_savings_keeps_pp_and_numeric_txid(remittance):
    item = pix(remittance, txid="123")
    account = replace(item.beneficiary.bank_account, account_type="03")
    item = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(SantanderStaticQrPixPayment(item),)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][224:226] == "PP" and rows[3][32:67] == "123".ljust(35)


def test_static_qr_mixes_with_keyed_pix_and_works_in_multilot(remittance):
    generator = SantanderPagForGenerator()
    first = SantanderStaticQrPixPayment(pix(remittance, txid="123"))
    second = replace(pix(remittance), reference="NF-2")
    pix_lot = replace(remittance, payments=(first, second))
    result = generator.generate_batches((remittance, pix_lot))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:16] for row in rows if row[7] == "1"] == ["2001031", "2045031"]
    details = [row for row in rows if row[3:7] == "0002" and row[7] == "3"]
    assert [row[8:14] for row in details] == ["00001A", "00002B", "00003A", "00004B"]
    assert details[1][32:67] == "123".ljust(35) and details[3][32:67] == " " * 35


def test_static_qr_counts_physical_details_before_limit(remittance, monkeypatch):
    monkeypatch.setattr("pagfor.santander._MAX_ACCOUNT_DETAIL_RECORDS", 3)
    first = SantanderStaticQrPixPayment(pix(remittance, txid="123"))
    second = SantanderStaticQrPixPayment(replace(pix(remittance), reference="NF-2"))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors[0].field == "payments"


def test_static_qr_payment_accounts_count_three_details_per_payment(remittance, monkeypatch):
    monkeypatch.setattr("pagfor.santander._MAX_ACCOUNT_DETAIL_RECORDS", 5)
    first = static_qr_payment_account(remittance)
    second = SantanderStaticQrPixPayment(replace(first.payment, reference="NF-2"))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize("key,account_type", [("contato@example.com", "01"), ("contato@example.com", "03"),
                                               (None, "01"), (None, "03")])
def test_ordinary_pix_rejects_payment_account_number_when_type_does_not_represent_it(remittance, key, account_type):
    item = pix(remittance)
    account = replace(item.beneficiary.bank_account, account_type=account_type,
                      payment_account_number="00000000000000004567")
    item = replace(item, pix_key=key, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == "payment_account_number"


@pytest.mark.parametrize("field,value", [("branch_number", "123"), ("account_number", "123"),
                                           ("branch_digit", "1"), ("account_digit", "1")])
def test_pix_banking_payment_account_rejects_discarded_conventional_fields(remittance, field, value):
    item = static_qr_payment_account(remittance).payment
    account = replace(item.beneficiary.bank_account, **{field: value})
    item = replace(item, pix_key=None, pix_txid=None, beneficiary=replace(item.beneficiary, bank_account=account))
    result = SantanderPagForGenerator().generate(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == field
