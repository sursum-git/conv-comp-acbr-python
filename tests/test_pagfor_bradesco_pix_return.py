import pytest

from pagfor import parse_bradesco_account_return, parse_bradesco_return
from test_pagfor_bradesco_account_return import a, b, batch, change, content, z


@pytest.mark.parametrize("reader", [parse_bradesco_account_return, parse_bradesco_return])
@pytest.mark.parametrize("initiation,key", [
    ("01", "+5511999999999"),
    ("02", "nome@example.com"),
    ("03", "12345678901"),
    ("04", "12345678-1234-1234-1234-123456789abc"),
])
def test_pix_return_exposes_key_and_keeps_raw_complement(reader, initiation, key):
    complement = change(b(), 15, initiation + " ")
    complement = change(complement, 33, "TRANSACAO-123")
    complement = change(complement, 68, "Mensagem entre usuarios")
    complement = change(complement, 128, key)
    complement = change(complement, 227, "00000012345678")
    data = content(batch(change(a(), 18, "009001"), complement, z(3), form="45"), marker="PIX")
    payment = reader(data, production=True).batches[0].payments[0]

    assert payment.pix.initiation == initiation
    assert payment.pix.txid == "TRANSACAO-123"
    assert payment.pix.message == "Mensagem entre usuarios"
    assert payment.pix.key == key
    assert payment.pix.account_type is None
    assert payment.pix.ispb == "12345678"
    assert payment.pix.government_unit_code == "000000"
    assert payment.pix.raw_information_12 == key.ljust(99)
    assert payment.raw_b_complement == complement[14:].decode("ascii")
    assert payment.authentication.code == "A" * 64
    assert not payment.is_settled


def test_pix_bank_data_preserves_account_type_and_reserved_tail():
    complement = change(change(b(), 15, "05 "), 128, "02")
    complement = change(complement, 227, "00000012345678")
    payment = parse_bradesco_account_return(
        content(batch(change(a(), 18, "009001"), complement, form="45"), marker="PIX"), production=True,
    ).batches[0].payments[0]

    assert payment.pix.initiation == "05"
    assert payment.pix.key is None and payment.pix.account_type == "02"
    assert payment.pix.raw_information_12 == "02" + " " * 97
    assert payment.pix.ispb == "12345678"
    assert not payment.is_settled


def test_pix_return_preserves_alphanumeric_beneficiary_for_manual_review():
    document = "12ABC34501DE35"
    complement = change(change(change(b(), 15, "05 "), 18, "2" + document), 128, "01")
    data = content(batch(change(a(), 18, "009001"), complement, form="45"), marker="PIX")

    payment = parse_bradesco_account_return(data, production=True).batches[0].payments[0]

    assert payment.beneficiary_document_type == "2"
    assert payment.beneficiary_document == document
    assert payment.pix.initiation == "05"
    assert not payment.is_settled


def test_unknown_or_non_pix_b_is_available_without_misclassifying():
    invalid = change(b(), 15, "09 ")
    payment = parse_bradesco_account_return(
        content(batch(change(a(), 18, "009001"), invalid, form="45"), marker="PIX"), production=True,
    ).batches[0].payments[0]
    assert payment.pix is None
    assert payment.raw_b_complement == invalid[14:].decode("ascii")
    assert not payment.is_settled

    conventional = parse_bradesco_account_return(content(batch(a(), b())), production=True).batches[0].payments[0]
    assert conventional.pix is None and conventional.is_settled
