"""Conciliação conservadora de boletos no retorno do Banco do Brasil."""

from decimal import Decimal

import pytest

from pagfor import parse_bb_boleto_return
from test_pagfor_bb_boleto_tax_return import boleto, contents, j52, lot, z


def _change(row, start, value):
    return row[:start] + value + row[start + len(value):]


@pytest.mark.parametrize("start,value", [
    (61, b" " * 30),
    (91, b"00000000"),
    (91, b"31022026"),
    (99, b"0" * 15),
    (99, b" " * 15),
    (114, b" " * 15),
    (129, b" " * 15),
    (152, b"000000000012346"),
])
@pytest.mark.parametrize("complement", ["none", "j52", "z"])
def test_boleto_inconsistent_fields_stay_available_for_review(start, value, complement):
    """Detecta baixa indevida mesmo com confirmação bancária e dados J inconsistentes."""
    row = _change(boleto(), start, value)
    extra = () if complement == "none" else (j52(),) if complement == "j52" else (z(),)
    payment = parse_bb_boleto_return(contents(lot(row, *extra), stage="PROCESSAMEN")).batches[0].payments[0]
    assert payment.barcode == row[17:61].decode("ascii")
    assert payment.is_settled is False


@pytest.mark.parametrize("complement", ["none", "j52", "z"])
def test_boleto_consistent_amounts_can_still_settle(complement):
    """Preserva a baixa no processamento com título e ajustes conciliados."""
    extra = () if complement == "none" else (j52(),) if complement == "j52" else (z(),)
    payment = parse_bb_boleto_return(contents(lot(boleto(), *extra), stage="PROCESSAMEN")).batches[0].payments[0]
    assert (payment.title_amount, payment.discount, payment.addition, payment.payment_amount) == (
        Decimal("125.45"), Decimal("3.00"), Decimal("1.00"), Decimal("123.45"),
    )
    assert payment.is_settled is True


def test_boleto_accented_beneficiary_is_preserved_and_can_settle():
    """Nomes Latin-1 imprimíveis não devem ser recusados por conter acentos."""
    name = "Água e Comércio".encode("latin-1").ljust(30)
    row = _change(boleto(), 61, name)
    payment = parse_bb_boleto_return(contents(lot(row), stage="PROCESSAMEN")).batches[0].payments[0]
    assert payment.beneficiary_name == "Água e Comércio"
    assert payment.is_settled is True


@pytest.mark.parametrize("bad_name", [b"NOME\x00EMPRESA", b"NOME\tEMPRESA"])
def test_boleto_beneficiary_control_characters_prevent_settlement(bad_name):
    """Caracteres de controle no beneficiário exigem conferência."""
    row = _change(boleto(), 61, bad_name.ljust(30))
    payment = parse_bb_boleto_return(contents(lot(row), stage="PROCESSAMEN")).batches[0].payments[0]
    assert payment.beneficiary_name == bad_name.decode("latin-1")
    assert payment.is_settled is False


def _j52_with_documents(payer, beneficiary):
    row = _change(j52(), 19, payer.encode("ascii"))
    return _change(row, 75, beneficiary.encode("ascii"))


@pytest.mark.parametrize("payer,beneficiary", [
    ("1" + "000052998224725", "2" + "011222333000181"),
    ("2" + "011222333000181", "1" + "000052998224725"),
])
def test_j52_valid_cpf_and_cnpj_remain_eligible(payer, beneficiary):
    payment = parse_bb_boleto_return(contents(lot(boleto(), _j52_with_documents(payer, beneficiary)))).batches[0].payments[0]
    assert payment.is_settled is True


@pytest.mark.parametrize("payer,beneficiary", [
    ("1" + "000052998224726", "2" + "011222333000181"),
    ("1" + "111111111111111", "2" + "011222333000181"),
    ("1" + "100052998224725", "2" + "011222333000181"),
    ("1" + "000052998224725", "2" + "011222333000182"),
    ("1" + "000052998224725", "2" + "111111111111111"),
    ("1" + "000052998224725", "2" + "111222333000181"),
])
def test_j52_invalid_document_or_padding_stays_for_review(payer, beneficiary):
    payment = parse_bb_boleto_return(contents(lot(boleto(), _j52_with_documents(payer, beneficiary)))).batches[0].payments[0]
    assert payment.j52 is not None
    assert payment.is_settled is False


@pytest.mark.parametrize("start", [35, 91])
def test_j52_identified_party_with_control_in_name_stays_for_review(start):
    row = _j52_with_documents("1" + "000052998224725", "2" + "011222333000181")
    row = _change(row, start, b"NOME\x00EXEMPLO".ljust(40))
    payment = parse_bb_boleto_return(contents(lot(boleto(), row))).batches[0].payments[0]
    assert payment.j52 is not None and payment.is_settled is False


@pytest.mark.parametrize("kind,number,eligible", [
    ("1", "000052998224725", True),
    ("2", "011222333000181", True),
    ("1", "000052998224726", False),
    ("1", "111111111111111", False),
    ("1", "100052998224725", False),
    ("2", "011222333000182", False),
    ("2", "111111111111111", False),
    ("2", "111222333000181", False),
])
def test_j52_preserves_guarantor_even_if_document_needs_review(kind, number, eligible):
    """Sacador estruturado deve ser preservado; somente documento válido permite baixa."""
    raw = kind + number + "Avalista Exemplo".ljust(40) + " " * 53
    row = _j52_with_documents("1" + "000052998224725", "2" + "011222333000181")
    row = _change(row, 131, raw.encode("ascii"))
    payment = parse_bb_boleto_return(contents(lot(boleto(), row))).batches[0].payments[0]
    assert payment.j52.raw_complement == raw
    assert (payment.j52.sacador_avalista.registration_type,
            payment.j52.sacador_avalista.registration_number,
            payment.j52.sacador_avalista.name) == (kind, number, "Avalista Exemplo")
    assert payment.is_settled is eligible
