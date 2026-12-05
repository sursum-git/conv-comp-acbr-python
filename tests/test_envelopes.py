from collections import Counter

from efd_fiscal.blocks.base import build_block, build_envelopes
from efd_fiscal.records import Record


def test_build_block_counts_an_empty_block():
    assert build_block("C", []) == [Record("C001", (1,)), Record("C990", (2,))]


def test_build_envelopes_keeps_block_and_document_order():
    header = Record("0000", ("021",))
    master = Record("0005", ("Ceará",))
    document = Record("C100", ("1",))
    first_item = Record("C170", (1,))
    second_item = Record("C170", (2,))
    second_document = Record("C100", ("2",))

    output = build_envelopes([document, header, first_item, second_item, master, second_document])

    assert output[:10] == [
        header,
        Record("0001", (0,)),
        master,
        Record("0990", (4,)),
        Record("C001", (0,)),
        document,
        first_item,
        second_item,
        second_document,
        Record("C990", (6,)),
    ]


def test_control_counts_use_all_final_lines_including_file_closing():
    output = build_envelopes([
        Record("0000", ("021",)),
        Record("0005", ("Ceará",)),
        Record("C100", ("1",)),
        Record("C100", ("2",)),
    ])

    summary = dict(record.fields for record in output if record.code == "9900")
    counts = Counter(record.code for record in output)
    assert summary == counts
    assert summary["C100"] == 2
    assert summary["9900"] == 11
    assert output[-2:] == [Record("9990", (14,)), Record("9999", (22,))]


def test_rebuilding_envelopes_recalculates_stale_counts_and_keeps_empty_blocks():
    output = build_envelopes([
        Record("0000", ("021",)),
        Record("C001", (0,)),
        Record("C990", (99,)),
        Record("9001", (1,)),
        Record("9999", (99,)),
    ])

    assert output[:5] == [
        Record("0000", ("021",)),
        Record("0001", (0,)),
        Record("0990", (3,)),
        Record("C001", (1,)),
        Record("C990", (2,)),
    ]
    assert build_envelopes(output) == output
