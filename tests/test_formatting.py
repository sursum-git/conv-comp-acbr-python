from datetime import date
from decimal import Decimal

import pytest

from efd_fiscal.formatting import FormattingError, format_field
from efd_fiscal.records import Record, serialize_bytes, serialize_record


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (date(2027, 1, 2), "02012027"),
        (date(1, 1, 2), "02010001"),
        (Decimal("1234.50"), "1234,50"),
        (Decimal("1E+3"), "1000"),
        (Decimal("0.50"), "0,50"),
        (None, ""),
        (0, "0"),
        ("001", "001"),
        ("-0,50", "-0,50"),
        ("Ceará + Norte", "Ceará + Norte"),
    ],
)
def test_format_field_preserves_efd_representation(value, expected):
    assert format_field(value) == expected


def test_serialize_record_keeps_empty_fields():
    assert serialize_record("0005", (None, "001", None)) == "|0005||001||"
    assert serialize_record("0005", ()) == "|0005|"


def test_serializer_returns_latin1_with_crlf_after_each_record():
    assert serialize_bytes([Record("0005", ("Ceará",)), Record("0990", (2,))]) == (
        b"|0005|Cear\xe1|\r\n|0990|2|\r\n"
    )


def test_serializer_diagnoses_unencodable_text_in_its_record():
    with pytest.raises(FormattingError) as failure:
        serialize_bytes([Record("0005", ("Ceará",)), Record("0150", ("𝛼",))])

    assert failure.value.diagnostic.code == "UNENCODABLE_TEXT"
    assert failure.value.diagnostic.record == "0150"
    assert failure.value.diagnostic.field == "02"


@pytest.mark.parametrize(
    "value", ["A|B", "A\rB", "A\nB", "A\tB", "A\0B", "A\x1fB", " AB", "AB ", " "]
)
def test_serializer_rejects_forbidden_text(value):
    with pytest.raises(FormattingError) as failure:
        serialize_record("0005", (value,))

    assert failure.value.diagnostic.code == "INVALID_FIELD_TEXT"


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity")])
def test_serializer_rejects_non_finite_decimal(value):
    with pytest.raises(FormattingError) as failure:
        serialize_record("0005", (value,))

    assert failure.value.diagnostic.code == "INVALID_DECIMAL"


@pytest.mark.parametrize("value", [-1, Decimal("-0.50"), Decimal("-0.00")])
def test_serializer_rejects_signs_on_numeric_values(value):
    with pytest.raises(FormattingError) as failure:
        serialize_record("C170", (1, value))

    assert failure.value.diagnostic.code == "SIGNED_NUMERIC_FIELD"
    assert failure.value.diagnostic.record == "C170"
    assert failure.value.diagnostic.field == "03"
