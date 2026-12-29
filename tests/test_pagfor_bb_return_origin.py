import pytest

import pagfor
from pagfor_bb_return_fixtures import contents
from test_pagfor_bb_return import lots


def replace_registration(content, row_index, identity):
    rows = content.splitlines()
    rows[row_index] = rows[row_index][:17] + identity + rows[row_index][32:]
    return b"\r\n".join(rows) + b"\r\n"


@pytest.mark.parametrize("identity", [
    b" " * 15,
    b"2" + b"0" * 14,
    b"9" + b"12345678000195",
    b"1" + b"12345678000195",
    b"2" + b"12ABC34501DE35",
])
def test_invalid_file_identification_keeps_all_payments_for_review(identity):
    content = replace_registration(contents(*lots(), stage="PROCESSAMEN"), 0, identity)
    result = pagfor.parse_bb_return(content)
    assert result.raw_header[17:32].encode("latin-1") == identity
    assert [batch.payments[0].is_settled for batch in result.batches] == [False] * 4


def test_mismatching_or_missing_batch_identification_only_blocks_its_payments():
    content = contents(*lots(), stage="PROCESSAMEN")
    rows = content.splitlines()
    headers = [index for index, row in enumerate(rows) if row[7:8] == b"1"]
    content = replace_registration(content, headers[1], b"2" + b"98765432000198")
    content = replace_registration(content, headers[2], b" " * 15)
    result = pagfor.parse_bb_return(content)
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, False, True]


def test_structurally_valid_cpf_keeps_existing_settlement_behavior():
    identity = b"1" + b"00001234567890"
    content = contents(lots()[0], stage="PROCESSAMEN")
    content = replace_registration(replace_registration(content, 0, identity), 1, identity)
    result = pagfor.parse_bb_return(content)
    assert result.batches[0].payments[0].is_settled
