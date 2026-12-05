from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from efd_fiscal import Assessment, DocumentStatus


def generate(data):
    from efd_fiscal import EfdFiscalGenerator
    return EfdFiscalGenerator().generate(data)


def test_full_file_matches_reference_and_final_counts(full_input):
    result = generate(full_input)
    assert result.errors == ()
    assert result.content == Path(__file__).with_name("fixtures").joinpath("efd_021_full.txt").read_bytes()
    assert result.sha256 == sha256(result.content).hexdigest()
    rows = [line.split(b"|")[1:-1] for line in result.content.split(b"\r\n")[:-1]]
    counts = Counter(fields[0].decode() for fields in rows)
    assert result.record_counts == counts
    assert {r[1].decode(): int(r[2]) for r in rows if r[0] == b"9900"} == counts
    assert int(rows[-1][1]) == len(rows)
    assert counts["C170"] == 1


def test_no_movement_preserves_accent_and_industrial_assessment(full_input):
    data = replace(full_input, documents=(), inventory=None, accounts=(),
                   assessment=Assessment(no_movement=True),
                   establishment=replace(full_input.establishment, name="Indústria"))
    result = generate(data)
    assert result.errors == ()
    assert b"Ind\xfastria" in result.content
    assert b"|C001|1|\r\n|C990|2|\r\n" in result.content
    assert result.record_counts["E520"] == 1
    for block in "BDGK":
        assert f"|{block}001|1|\r\n|{block}990|2|\r\n".encode() in result.content
    assert result.record_counts["1010"] == 1


def test_cancelled_nfe_has_no_amounts_or_children(full_input):
    cancelled = replace(full_input.documents[1], status=DocumentStatus.CANCELLED)
    result = generate(replace(full_input, documents=(cancelled,), inventory=None, accounts=(),
                              assessment=Assessment(no_movement=True)))
    assert result.errors == ()
    fields = next(line for line in result.content.splitlines() if line.startswith(b"|C100|")).split(b"|")[1:-1]
    assert fields[3] == b""
    assert fields[5] == b"02"
    assert fields[9:] == [b""] * 20
    assert "C170" not in result.record_counts and "C190" not in result.record_counts


def test_repeated_item_combination_generates_one_analytic_row(full_input):
    from decimal import Decimal
    incoming, outgoing = full_input.documents
    item = incoming.items[0]
    half = replace(item, total=Decimal(25), icms_value=Decimal("4.5"), icms_base=Decimal(25),
                   ipi_base=Decimal(25), ipi_value=Decimal("2.5"))
    result = generate(replace(full_input, documents=(replace(incoming, items=(half, half)), outgoing)))
    assert result.errors == ()
    assert result.record_counts["C170"] == 2
    assert result.record_counts["C190"] == 2
    assert b"|C190|000|1101|18|55,0|50|9,0|0|0|0|5,0||" in result.content


def test_c100_includes_consumption_taxes_and_c190_excludes_them(full_input):
    from decimal import Decimal
    incoming, outgoing = full_input.documents
    for invoice_total in (None, Decimal("116.53")):
        reform = replace(outgoing, total=invoice_total, ibs_in_total=Decimal("0.53"),
                         cbs_in_total=Decimal("5"), selective_tax_in_total=Decimal("1"))
        result = generate(replace(full_input, documents=(incoming, reform)))
        assert result.errors == ()
        lines = result.content.splitlines()
        header = next(line for line in lines if line.startswith(b"|C100|1|0|"))
        assert header.split(b"|")[12] == b"116,53"
        assert b"|C190|000|5101|18|110|100|18|0|0|0|10||" in lines
