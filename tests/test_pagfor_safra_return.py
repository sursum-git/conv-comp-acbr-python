"""Retorno Safra misto: composição, identificação e limites de conferência."""

from dataclasses import replace

import pytest

from pagfor import SafraPagForGenerator
from pagfor.safra_return import parse_safra_return
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_safra import boleto, concession, payment, remittance


def _return_data():
    payments = (payment(reference="REF-1"), boleto(payer_reference="REF-1", our_number="BANK-1"),
                concession(), replace(_gps(), our_number="BANK-1"))
    batches = tuple(remittance(item) for item in payments)
    options = ({}, {}, {"concession_profile": "acbr_compatibility", "concession_service": "22",
                       "concession_form": "11"}, {"tax_profile": "acbr_compatibility"})
    generated = SafraPagForGenerator().generate_batches(batches, batch_options=options)
    assert not generated.errors
    data = generated.content.removesuffix(b"\x1a")
    rows = data.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return b"\r\n".join(rows) + b"\r\n"


@pytest.mark.parametrize("suffix", [b"", b"\x1a"])
def test_mixed_return_reuses_readers_and_preserves_duplicate_references(suffix):
    result = parse_safra_return(_return_data() + suffix)
    assert result.file_version == "103"
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert result.batch_total_matches == (True, True, True, True)
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    assert {(item.field, item.value, item.locations) for item in result.duplicate_references} == {
        ("payer_reference", "REF-1", ((1, 1), (2, 1))),
        ("our_number", "BANK-1", ((2, 1), (4, 1))),
    }


@pytest.mark.parametrize("line,start,end,value", [
    (0, 0, 3, b"133"),
    (0, 142, 143, b"1"),
    (0, 163, 166, b"087"),
    (1, 13, 16, b"999"),
    (1, 9, 11, b"30"),  # folha Produto 590 tem leitor próprio
    (-1, 17, 23, b"000003"),
])
def test_invalid_envelope_rejected(line, start, end, value):
    rows = _return_data().splitlines()
    rows[line] = rows[line][:start] + value + rows[line][end:]
    with pytest.raises(ValueError):
        parse_safra_return(b"\r\n".join(rows) + b"\r\n")
