from datetime import date
from decimal import Decimal

import pytest

from pagfor.sicoob_dda_return import parse_sicoob_dda_return
from pagfor_bb_return_fixtures import record
from test_pagfor_bb_captured_titles import g as bb_g, h as bb_h


def g(*fields, lot=1, sequence=1):
    return b"756" + bb_g(*fields, lot=lot, seq=sequence)[3:]


def h(*fields, lot=1, sequence=2):
    return b"756" + bb_h(*fields, lot=lot, seq=sequence)[3:]


def batch(*details, lot=1, operation="I03", form="  ", version="087"):
    return (record((1, f"756{lot:04}1{operation}{form}{version}")), *details,
            record((1, f"756{lot:04}5"), (18, f"{len(details) + 2:06}")))


def file(*lots, bank="756", kind="2", version="087"):
    header = record((1, bank + "00000"), (143, kind + "16122026" + "134501" + "000022" + version))
    rows = [header]
    for lot in lots:
        rows.extend(lot)
    trailer = record((1, bank + "99999"), (18, f"{len(lots):06}{len(rows) + 1:06}"))
    return b"\r\n".join((*rows, trailer)) + b"\r\n"


def test_reads_captured_titles_with_optional_h_and_raw_y():
    y = record((1, "7560001300003Y"), (18, "03"), (20, "DADOS NAO INTERPRETADOS"))
    content = file(batch(g(), h(), y))
    result = parse_sicoob_dda_return(content)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("087", 22, date(2026, 12, 16))
    title, = result.batches[0].titles
    assert (title.creditor.name, title.document_number, title.nominal_amount) == (
        "CEDENTE DDA", "DOCUMENTO-12345", Decimal("123.45"),
    )
    assert title.due_date == date(2026, 12, 18)
    assert title.h.guarantor.name == "AVALISTA DDA"
    assert title.h.discount_two_date == date(2026, 12, 10)
    assert tuple(row.encode("latin-1") for row in title.raw_segments) == (g(), h(), y)
    assert result.raw_header.encode("latin-1") == content.splitlines()[0]
    assert result.batches[0].raw_trailer.encode("latin-1") == content.splitlines()[-2]
    assert not hasattr(title, "is_settled")


def test_preserves_versions_multiple_batches_and_unparseable_fields():
    content = file(batch(g((108, "11111111"), (116, "X" * 15))),
                   batch(g(lot=2), lot=2, form="00", version="999"), version="998")
    result = parse_sicoob_dda_return(content)
    assert result.file_version == "998" and result.batches[1].version == "999"
    assert result.batches[1].form == "00" and result.batches[0].titles[0].h is None
    title = result.batches[0].titles[0]
    assert title.due_date is None and title.due_date_raw == "11111111"
    assert title.nominal_amount is None and title.nominal_amount_raw == "X" * 15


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
        parse_sicoob_dda_return(content)
