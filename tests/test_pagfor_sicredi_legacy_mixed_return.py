"""Lotes Sicredi legados sintéticos, para testar somente a leitura estrutural."""

from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicredi import _non_concession_current_profile_payment, boleto, concession, generate, remittance


def _return_rows(remittance, boleto, concession):
    payments = (remittance.payments[0], boleto, concession,
                _non_concession_current_profile_payment("gps", remittance, boleto))
    groups = []
    for number, payment in enumerate(payments, 1):
        result = generate(replace(remittance, payments=(payment,)), historical_taxes=number == 4)
        assert not result.errors
        rows = result.content.splitlines()
        group = [row[:3] + f"{number:04d}".encode() + row[7:] for row in rows[1:-1]]
        if number == 2:
            group[0] = group[0][:9] + b"01" + group[0][11:]
        groups.extend(group)
    header = rows[0][:142] + b"2" + rows[0][143:]
    trailer = rows[-1][:17] + f"{len(payments):06d}{len(groups) + 2:06d}".encode() + rows[-1][29:]
    return [header, *groups, trailer]


def _content(rows):
    return b"\r\n".join(rows) + b"\r\n"


def test_reads_mixed_legacy_batches_without_automatic_settlement(remittance, boleto, concession):
    rows = _return_rows(remittance, boleto, concession)
    result = pagfor.parse_sicredi_legacy_return(_content(rows) + b"\x1a")
    assert isinstance(result, pagfor.SicrediLegacyReturn)
    assert (result.file_version, result.file_sequence) == ("082", 78)
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert result.batch_total_matches == (True, True, True, True)
    assert tuple(batch.number for batch in result.batches) == (1, 2, 3, 4)
    assert result.batches[1].payments[0].payer_reference == "REF-A"
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    assert result.raw_header == rows[0].decode("ascii")
    assert result.raw_trailer == rows[-1].decode("ascii")


def test_unmatched_or_unreadable_total_stays_for_review(remittance, boleto, concession):
    rows = _return_rows(remittance, boleto, concession)
    index = next(i for i, row in enumerate(rows) if row[3:8] == b"00025")
    rows[index] = rows[index][:23] + b"0" * 18 + rows[index][41:]
    assert pagfor.parse_sicredi_legacy_return(_content(rows)).batch_total_matches == (True, False, True, True)
    rows[index] = rows[index][:23] + b" " * 18 + rows[index][41:]
    assert pagfor.parse_sicredi_legacy_return(_content(rows)).batch_total_matches[1] is None


def test_rejects_wrong_envelopes_or_counts(remittance, boleto, concession):
    rows = _return_rows(remittance, boleto, concession)
    boleto_header = next(i for i, row in enumerate(rows) if row[3:8] == b"00021")
    for index, offset, value in ((0, 142, b"1"), (0, 163, b"089"),
                                  (1, 13, b"045"), (boleto_header, 9, b"03"),
                                  (-1, 23, b"000001")):
        bad = list(rows)
        bad[index] = bad[index][:offset] + value + bad[index][offset + len(value):]
        with pytest.raises(ValueError):
            pagfor.parse_sicredi_legacy_return(_content(bad))
