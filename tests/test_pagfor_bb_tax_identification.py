"""Identificação fiscal no retorno N do Banco do Brasil."""

import pytest

from pagfor import parse_bb_tax_return
from test_pagfor_bb_boleto_tax_return import contents, lot, tax


@pytest.mark.parametrize("kind,document,expected", [
    ("01", "11222333000181", True),
    ("01", "11111111111111", False),
    ("01", "11222333000182", False),
    ("02", "00052998224725", True),
    ("02", "00011111111111", False),
    ("02", "00052998224726", False),
    ("03", "00012345678901", True),
    ("04", "00123456789012", True),
    ("06", "00123456789012", False),
    ("07", "00123456789012", False),
    ("08", "00123456789012", False),
    ("09", "00123456789012", False),
])
def test_bb_tax_identification_preserves_non_cpf_cnpj_and_blocks_invalid_documents(kind, document, expected):
    """Um CPF/CNPJ inválido não pode confirmar a guia; NIT/CEI mantêm tratamento anterior."""
    row = tax(form="16")
    row = row[:116] + (kind + document).encode("ascii") + row[132:]
    result = parse_bb_tax_return(contents(lot(row, form="16"), stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert (payment.registration_type, payment.registration_number) == (kind, document)
    assert payment.is_settled is expected


def test_bb_tax_cpf_without_required_three_zero_prefix_stays_for_review():
    row = tax(form="16")
    document = "12352998224725"
    row = row[:116] + ("02" + document).encode("ascii") + row[132:]
    item = parse_bb_tax_return(contents(lot(row, form="16"), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.registration_number == document
    assert item.is_settled is False
