from datetime import date
from decimal import Decimal

import pytest

from pagfor import BbCapturedTitlesFile, parse_bb_captured_titles_file
from pagfor_bb_return_fixtures import record
from test_pagfor_santander_dda_return import g as santander_g, h as santander_h


def g(*fields, lot=1, seq=1, movement="01"):
    row = santander_g((240, " "), *fields, lot=lot, seq=seq, movement=movement)
    return b"001" + row[3:]


def h(*fields, lot=1, seq=2, movement="01"):
    row = santander_h(*fields, lot=lot, seq=seq, movement=movement)
    return b"001" + row[3:]


def batch(*details, lot=1, total=12345):
    header = record((1, f"001{lot:04}1I0300010"), (18, "2"), (19, "012345678000195"),
                    (34, "CONVENIO"), (54, "01234"), (59, "5"), (60, "000000005476"),
                    (72, "7"), (73, " "), (74, "EMPRESA"))
    trailer = record((1, f"001{lot:04}5"), (18, f"{len(details)+2:06}{total:018}"))
    return (header, *details, trailer)


def file(*lots, kind="1", version="030"):
    header = record((1, "00100000"), (18, "2"), (19, "12345678000195"), (73, "EMPRESA"),
                    (103, "BANCO DO BRASIL"), (143, kind + "16122026" + "134501" + "000022" + version))
    rows = [header]
    for lot in lots:
        rows.extend(lot)
    trailer = record((1, "00199999"), (18, f"{len(lots):06}{len(rows)+1:06}"))
    return b"\r\n".join((*rows, trailer)) + b"\r\n"


def test_reads_historical_capture_with_complete_g_and_optional_h():
    content = file(batch(g(), h()))
    result = parse_bb_captured_titles_file(content)
    assert isinstance(result, BbCapturedTitlesFile)
    assert (result.file_version, result.file_kind, result.file_sequence, result.generated_on) == (
        "030", "1", 22, date(2026, 12, 16),
    )
    item, = result.batches[0].titles
    assert (item.creditor.name, item.document_number, item.nominal_amount) == ("CEDENTE DDA", "DOCUMENTO-12345", Decimal("123.45"))
    assert (item.h.guarantor.name, item.h.discount_two_amount, item.h.message_two) == (
        "AVALISTA DDA", Decimal("1.00"), "MENSAGEM DOIS",
    )
    assert result.batches[0].total_matches is True
    assert tuple(line.encode("latin-1") for line in item.raw_segments) == (g(), h())
    assert result.raw_header.encode("latin-1") == content.splitlines()[0]
    assert not hasattr(item, "is_settled")


def test_preserves_special_dates_malformed_numbers_and_total_for_conference():
    detail = g((108, "11111111"), (116, "x" * 15), (182, "99999999"))
    result = parse_bb_captured_titles_file(file(batch(detail)))
    item, = result.batches[0].titles
    assert item.h is None and item.due_date is None and item.issued_on is None
    assert item.due_date_raw == "11111111" and item.issued_on_raw == "99999999"
    assert item.nominal_amount is None and item.nominal_amount_raw == "x" * 15
    assert result.batches[0].total_matches is None


def test_preserves_divergent_totals_and_repeated_titles():
    content = file(batch(g(), g(seq=2, movement="06"), total=12345))
    result = parse_bb_captured_titles_file(content)
    assert result.batches[0].total_matches is False
    assert [title.movement for title in result.batches[0].titles] == ["01", "06"]
    assert result.batches[0].titles[0].barcode == result.batches[0].titles[1].barcode


def test_reads_multiple_lots_and_leaves_variable_currency_total_for_review():
    detail = g((116, "000000001234500"), (146, "02"), lot=2)
    result = parse_bb_captured_titles_file(file(batch(g()), batch(detail, lot=2)))
    assert [batch.number for batch in result.batches] == [1, 2]
    item, = result.batches[1].titles
    assert item.nominal_amount == Decimal("12345.00")
    assert result.batches[1].total_matches is None


@pytest.mark.parametrize("content", [
    file(batch(g()), version="087"),
    file(batch(g()), kind="2"),
    file(batch(h())),
    file(batch(g(), h(seq=3))),
    file(batch(g(), h(), h(seq=3))),
    file(batch(g()))[:-12],
])
def test_rejects_wrong_profile_or_invalid_structure(content):
    with pytest.raises(ValueError):
        parse_bb_captured_titles_file(content)
