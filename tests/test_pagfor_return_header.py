import pagfor
import pytest

from pagfor import extract_return_file_header
from pagfor_bb_return_fixtures import contents as bb_contents
from test_pagfor_bb_return import lots as bb_lots
from test_pagfor_itau_dda_return import batch as itau_dda_batch, content as itau_dda_content, g as itau_dda_g
from test_pagfor_itau_return import file as itau_contents, mixed_lots as itau_lots


def header(bank: str, *, version: str = "080") -> str:
    row = list(" " * 240)
    row[:8] = bank + "00000"
    row[14:17] = version
    row[17] = "2"
    row[18:32] = "12ABC34501DE35"
    row[157:163] = "000042"
    return "".join(row)


@pytest.mark.parametrize("bank", [
    "001", "033", "041", "077", "085", "104", "133", "136", "237", "269", "341", "422", "748", "756",
])
def test_extracts_fields_without_normalizing_or_authenticating(bank):
    raw = header(bank)
    result = extract_return_file_header(raw)
    assert result.bank_code == bank
    assert result.registration_type == "2"
    assert result.registration_number == "12ABC34501DE35"
    assert result.file_sequence == (None if bank == "341" else "000042")
    assert extract_return_file_header(raw.encode("latin-1")) == result


def test_preserves_padded_cpf_and_zero_sequence():
    raw = list(header("001"))
    raw[17] = "1"
    raw[18:32] = "00001234567890"
    raw[157:163] = "000000"
    result = extract_return_file_header("".join(raw))
    assert (result.registration_type, result.registration_number, result.file_sequence) == (
        "1", "00001234567890", "000000",
    )


def test_itau_financial_versions_only_and_no_inferred_sequence():
    assert extract_return_file_header(header("341", version="081")).file_sequence is None
    with pytest.raises(ValueError, match="SISPAG"):
        extract_return_file_header(header("341", version="084"))
    dda_header = itau_dda_content(itau_dda_batch(itau_dda_g()))[:240]
    with pytest.raises(ValueError, match="SISPAG"):
        extract_return_file_header(dda_header)


def test_accepts_headers_exposed_by_bb_and_itau_mixed_readers():
    bb = pagfor.parse_bb_return(bb_contents(*bb_lots(), stage="PROCESSAMEN"))
    itau = pagfor.parse_itau_return(itau_contents(*itau_lots()))
    assert extract_return_file_header(bb.raw_header).bank_code == "001"
    fields = extract_return_file_header(itau.raw_header)
    assert fields.bank_code == "341" and fields.file_sequence is None


@pytest.mark.parametrize("bad", ["", "001" + " " * 236, "001" + " " * 238, header("999")])
def test_rejects_wrong_length_or_unsupported_bank(bad):
    with pytest.raises(ValueError):
        extract_return_file_header(bad)


def test_rejects_non_text_or_bytes():
    with pytest.raises(TypeError):
        extract_return_file_header(None)


def test_rejects_detail_record_or_non_latin1_text():
    raw = header("001")
    with pytest.raises(ValueError, match="cabeçalho"):
        extract_return_file_header(raw[:3] + "00013" + raw[8:])
    with pytest.raises(ValueError, match="Latin-1"):
        extract_return_file_header(raw[:100] + "€" + raw[101:])
