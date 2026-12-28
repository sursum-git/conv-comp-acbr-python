"""Leitura dos lotes Inter legados gerados em conjunto, com dados fictícios."""

import pytest

import pagfor
from test_pagfor_inter import ACCOUNT, BOLETO, concession, gps, remittance


def _return_rows():
    generator = pagfor.InterPagForGenerator()
    result = generator.generate_batches(
        (remittance(ACCOUNT), remittance(BOLETO), remittance(concession()), remittance(gps())),
        tax_profile="acbr_compatibility",
    )
    assert not result.errors
    rows = result.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return rows


def _content(rows):
    return b"\r\n".join(rows) + b"\r\n"


def test_reads_all_legacy_lots_without_settlement():
    rows = _return_rows()
    result = pagfor.parse_inter_legacy_return(_content(rows))
    assert result.file_version == "103" and result.file_sequence == 42
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert result.batch_total_matches == (True, True, True, True)
    assert tuple(batch.number for batch in result.batches) == (1, 2, 3, 4)
    assert result.batches[0].payments[0].payer_reference == ACCOUNT.reference
    assert result.batches[1].payments[0].payer_reference == BOLETO.payer_reference.upper()
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    assert result.raw_header == rows[0].decode("ascii") and result.raw_trailer == rows[-1].decode("ascii")


def test_preserves_mismatched_or_unreadable_amount_for_review():
    rows = _return_rows()
    trailer_index = next(i for i, row in enumerate(rows) if row[3:8] == b"00025")
    rows[trailer_index] = rows[trailer_index][:23] + b"0" * 18 + rows[trailer_index][41:]
    result = pagfor.parse_inter_legacy_return(_content(rows))
    assert result.batch_total_matches == (True, False, True, True)
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    rows[trailer_index] = rows[trailer_index][:23] + b" " * 18 + rows[trailer_index][41:]
    assert pagfor.parse_inter_legacy_return(_content(rows)).batch_total_matches[1] is None


def test_rejects_wrong_version_or_inconsistent_counts():
    rows = _return_rows()
    for index, offset, value in ((0, 163, b"107"), (1, 13, b"046"), (-1, 23, b"000001")):
        bad = list(rows)
        bad[index] = bad[index][:offset] + value + bad[index][offset + len(value):]
        with pytest.raises(ValueError):
            pagfor.parse_inter_legacy_return(_content(bad))
    with pytest.raises(ValueError):
        pagfor.parse_inter_return(_content(rows))


def test_accepts_ctrl_z_at_end():
    result = pagfor.parse_inter_legacy_return(_content(_return_rows()) + b"\x1a")
    assert len(result.batches) == 4
