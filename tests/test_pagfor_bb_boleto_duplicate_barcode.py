"""Identidades de títulos repetidas no retorno do Banco do Brasil."""

import pytest

from pagfor import parse_bb_boleto_return
from test_pagfor_bb_boleto_tax_return import _references, boleto, contents, lot


@pytest.mark.parametrize("across_batches", [False, True])
@pytest.mark.parametrize("second_code", ["00", "02"])
def test_repeated_barcode_stays_for_review_even_with_distinct_references(across_batches, second_code):
    """Evita duas baixas ou uma baixa ambígua para o mesmo título no arquivo."""
    first = _references(boleto(), 182, 202, "PAYER-1", "BANK-1")
    second = _references(
        boleto(seq=1 if across_batches else 2, batch=2 if across_batches else 1, code=second_code),
        182, 202, "PAYER-2", "BANK-2",
    )
    batches = (lot(first), lot(second, number=2)) if across_batches else (lot(first, second),)
    result = parse_bb_boleto_return(contents(*batches))
    items = [payment for batch in result.batches for payment in batch.payments]
    assert items[0].barcode == items[1].barcode
    assert [payment.is_settled for payment in items] == [False, False]


def test_distinct_barcodes_remain_eligible_for_settlement():
    """Evita bloquear títulos diferentes quando não há colisão de identificadores."""
    first = _references(boleto(), 182, 202, "PAYER-1", "BANK-1")
    second = _references(boleto(seq=2), 182, 202, "PAYER-2", "BANK-2")
    second = second[:21] + b"4" + second[22:60] + b"7" + second[61:]
    result = parse_bb_boleto_return(contents(lot(first, second)))
    assert [payment.is_settled for payment in result.batches[0].payments] == [True, True]
