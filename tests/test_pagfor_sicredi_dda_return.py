from datetime import date
from decimal import Decimal

import pytest

from pagfor.sicredi_dda_return import parse_sicredi_dda_return
from pagfor_bb_return_fixtures import record
from test_pagfor_bb_captured_titles import g as bb_g, h as bb_h


def change(row, position, value):
    row = bytearray(row)
    value = value.encode("ascii")
    row[position - 1:position - 1 + len(value)] = value
    return bytes(row)


def g(*, lot=1, sequence=1):
    row = b"748" + bb_g(lot=lot, seq=sequence)[3:]
    for position, value in ((108, "20261218"), (182, "20261101"), (190, "000000000005000"),
                            (206, "20261201"), (232, "20261231")):
        row = change(row, position, value)
    return row


def h(*, lot=1, sequence=2):
    row = b"748" + bb_h(lot=lot, seq=sequence)[3:]
    for position, value in ((75, "20261210"), (99, "20261211"), (123, "20261220")):
        row = change(row, position, value)
    return row


def batch(*details, lot=1, operation="I03", version="042"):
    return (record((1, f"748{lot:04}1{operation}  {version}")), *details,
            record((1, f"748{lot:04}5"), (18, f"{len(details) + 2:06}")))


def file(*lots, bank="748", kind="2", version="089"):
    header = record((1, bank + "00000"), (143, kind + "16122026" + "134501" + "000022" + version))
    rows = [header]
    for lot in lots:
        rows.extend(lot)
    trailer = record((1, bank + "99999"), (18, f"{len(lots):06}{len(rows) + 1:06}"))
    return b"\r\n".join((*rows, trailer)) + b"\r\n"


def test_reads_iso_dates_without_discarding_interest_and_retains_raw_y():
    y = record((1, "7480001300003Y"), (18, "03"), (20, "DADOS NAO INTERPRETADOS"))
    result = parse_sicredi_dda_return(file(batch(g(), h(), y)))
    assert (result.file_version, result.file_sequence, result.generated_on) == ("089", 22, date(2026, 12, 16))
    batch_result, = result.batches
    assert (batch_result.version, batch_result.form) == ("042", "  ")
    title, = batch_result.titles
    assert title.due_date_raw == "20261218" and title.due_date == date(2026, 12, 18)
    assert title.issued_on == date(2026, 11, 1) and title.deadline_date == date(2026, 12, 31)
    assert title.h.discount_two_date == date(2026, 12, 10)
    assert title.h.discount_three_date == date(2026, 12, 11)
    assert title.h.fine_starts_on == date(2026, 12, 20)
    assert title.daily_interest == Decimal("50.00")
    assert tuple(row.encode("latin-1") for row in title.raw_segments) == (g(), h(), y)
    assert not hasattr(title, "is_settled")


def test_preserves_uninterpretable_dates_and_multiple_batches():
    first = change(g(), 108, "18122026")
    result = parse_sicredi_dda_return(file(batch(first), batch(g(lot=2), lot=2, version="999")))
    assert result.batches[0].titles[0].due_date_raw == "18122026"
    assert result.batches[0].titles[0].due_date is None
    assert result.batches[1].version == "999"


@pytest.mark.parametrize("content", [
    file(batch(g()), bank="001"),
    file(batch(g()), kind="1"),
    file(batch(g()), version="0A9"),
    file(batch(g(), operation="C03")),
    file(batch(h())),
    file(batch(g(), h(sequence=3))),
    file(batch(g(), h(), h(sequence=3))),
    file(batch(g()))[:-12],
])
def test_rejects_wrong_envelope_or_invalid_physical_structure(content):
    with pytest.raises(ValueError):
        parse_sicredi_dda_return(content)
