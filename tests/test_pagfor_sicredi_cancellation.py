from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from pagfor import SicrediPagForGenerator
from test_pagfor_sicredi import boleto, remittance


def changed(line, start, value):
    return line[:start] + value + line[start + len(value):]


def content(lines):
    return ("\r\n".join(lines) + "\r\n").encode("latin-1")


@pytest.fixture(params=["A", "J"])
def original(request, remittance, boleto):
    account = request.param == "A"
    item = remittance.payments[0] if account else boleto
    amount = "amount" if account else "payment_amount"
    key = "reference" if account else "payer_reference"
    payments = tuple(replace(item, **{key: ref, amount: Decimal(value)})
                     for ref, value in (("doc-01", "12.25"), ("doc-02", "12.24"), ("doc-03", "12.23")))
    lines = SicrediPagForGenerator().generate(replace(remittance, payments=payments)).content.decode().splitlines()
    lines[0] = changed(lines[0], 163, "089")
    lines[1] = changed(lines[1], 13, "045" if account else "040")
    for index in range(3, len(lines)-2, 2):
        if account:
            lines[index] = changed(lines[index], 32, "ENDERECO ORIGINAL")
        else:
            lines[index-1] = changed(lines[index-1], 182, lines[index-1][182:202].lower())
            lines[index] = changed(lines[index], 15, "00")
    lines[-2] = changed(lines[-2], 59, " " * 6)
    return lines


def cancel(lines, **changes):
    options = dict(payer_references=("doc-03", "doc-01"), last_file_sequence=80,
                   generated_at=datetime(2026, 12, 11, 16, 30, 2))
    return SicrediPagForGenerator().generate_cancellation(content(lines), **(options | changes))


def test_reissues_selected_original_pairs_in_bank_order(original):
    result = cancel(original)
    assert result.errors == ()
    out = result.content.decode("latin-1").splitlines()
    assert len(out) == 8 and all(len(line) == 240 for line in out)
    assert out[0] == changed(original[0], 143, "11122026163002000081")
    assert out[1] == original[1]
    assert out[2] == changed(original[2], 14, "999")
    assert out[3] == original[3]
    assert out[4] == changed(changed(original[6], 8, "00003"), 14, "999")
    assert out[5] == changed(original[7], 8, "00004")
    assert out[-2] == changed(original[-2], 17, "000006" + f"{2448:018d}")
    assert out[-1] == changed(original[-1], 23, "000008")


@pytest.mark.parametrize("micros", [0, 999999])
def test_cancellation_must_serialize_a_later_second(original, micros):
    instant = datetime.strptime(original[0][143:157], "%d%m%Y%H%M%S")
    result = cancel(original, generated_at=instant.replace(microsecond=micros))
    assert result.content is None and result.errors[0].field == "generated_at"


def test_cancellation_preserves_accepted_bank_debit_marker(original):
    original[1] = changed(original[1], 222, "01")
    result = cancel(original, generated_at=datetime(2026, 12, 10, 9, 5, 4))
    assert result.errors == ()
    assert result.content.decode().splitlines()[1] == original[1]
    for pos, value in [(222, "02"), (224, "X"), (239, "X")]:
        assert cancel([original[0], changed(original[1], pos, value), *original[2:]]).content is None


@pytest.mark.parametrize("options", [
    {"payer_references": ()}, {"payer_references": ("missing",)}, {"payer_references": ("doc-01", "doc-01")},
    {"payer_references": ("",)}, {"payer_references": "doc-01"}, {"last_file_sequence": 77},
    {"last_file_sequence": 999999}, {"last_file_sequence": True}, {"generated_at": "11122026"},
])
def test_rejects_ambiguous_selection_or_sequence(original, options):
    result = cancel(original, **options)
    assert result.content is None and result.errors


@pytest.mark.parametrize("line,pos,value", [
    (0,142,"2"), (0,163,"082"), (1,13,"042"), (1,11,"45"), (1,11,"47"), (1,32,"X"),
    (2,14,"999"), (2,230,"BD"), (3,8,"00001"), (-2,17,"000001"), (-2,23,"9"), (-1,23,"000009"),
])
def test_rejects_mismatched_or_nonoriginal_file(original, line, pos, value):
    original[line] = changed(original[line], pos, value)
    result = cancel(original)
    assert result.content is None and result.errors


def test_rejects_ambiguous_references_and_noncurrent_complements(original):
    account = original[2][13] == "A"
    offset, bank_offset = (73, 134) if account else (182, 202)
    for line, start, value in [(4, offset, "doc-01".ljust(20)), (2, bank_offset, "123"), (3, 15, "01")]:
        rows = original.copy()
        rows[line] = changed(rows[line], start, value)
        result = cancel(rows)
        assert result.content is None and result.errors


def test_other_bank_ted_or_boleto_changes_only_original_movement(original):
    account = original[2][13] == "A"
    original[1] = changed(original[1], 11, "41" if account else "31")
    for index in range(2, len(original)-2, 2):
        original[index] = changed(original[index], 17, "018001" if account else "001")
        if account:
            original[index] = changed(original[index], 219, "00001")
    assert cancel(original).errors == ()


def test_rejects_malformed_detail_profile_and_ambiguous_reference_padding(original):
    account = original[2][13] == "A"
    for idx, pos, value in [
            (0, 102, "OUTRO"), (-1, 29, "999999"), (0, 190, "X"), (0, 151, "326060"), (3, 69, "Ç"),
            (4, 73 if account else 182, " doc-01".ljust(20)),
            (2 if account else 3, 154 if account else 131, "123" if account else "https://pix.example/01"),
    ]:
        rows = original.copy()
        rows[idx] = changed(rows[idx], pos, value)
        assert cancel(rows).content is None


def test_limit_counts_original_payments_not_physical_records(original):
    account = original[2][13] == "A"
    pos = 73 if account else 182
    details = []
    for index in range(10000):
        main = changed(original[2], pos, f"REF-{index}".ljust(20))
        details.extend((changed(main, 8, f"{2*index+1:05d}"), changed(original[3], 8, f"{2*index+2:05d}")))
    tail = changed(original[-2], 17, "020002" + f"{1225*10000:018d}")
    trailer = changed(original[-1], 23, "020004")
    rows = [*original[:2], *details, tail, trailer]
    assert cancel(rows, payer_references=("REF-9999",)).errors == ()
    extra = [changed(details[-2], 8, "20001"), changed(details[-1], 8, "20002")]
    assert cancel([*rows[:-2], *extra, changed(tail, 17, "020004" + f"{1225*10001:018d}"),
                   changed(trailer, 23, "020006")], payer_references=("REF-9999",)).content is None
