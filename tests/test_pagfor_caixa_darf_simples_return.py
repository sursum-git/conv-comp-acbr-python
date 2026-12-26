from decimal import Decimal

import pytest

from pagfor import parse_caixa_tax_return
from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_concession_return import REFERENCE, z
from test_pagfor_caixa_tax_return import file


def n3(sequence=1, tax_code="18"):
    return record(
        (1, f"10400013{sequence:05d}N000"), (18, REFERENCE), (58, "Comércio Sul"),
        (88, "15122026"), (96, "000000000012345"), (111, "  6106"),
        (117, "01"), (119, "12345678000195"), (133, tax_code), (135, "30112026"),
        (143, "000000012345678"), (158, "0000350"), (165, "000000000010000"),
        (180, "000000000002000"), (195, "000000000000345"), (231, "00"),
    )


@pytest.mark.parametrize("production", [False, True])
@pytest.mark.parametrize("authenticated", [False, True])
def test_n3_structured_fields_and_raw_remain_manual(production, authenticated):
    detail = n3()
    rows = (detail, z()) if authenticated else (detail,)
    item = parse_caixa_tax_return(file(*rows, form="18"), production=production).batches[0].payments[0]
    assert item.raw_guide == detail[110:230].decode("latin-1")
    assert (item.guide.revenue_code, item.guide.tax_code, item.guide.period) == ("  6106", "18", "30112026")
    assert (item.guide.gross_revenue, item.guide.percentage) == (Decimal("123456.78"), Decimal("3.50"))
    assert (item.guide.principal, item.guide.penalty, item.guide.interest) == (Decimal("100"), Decimal("20"), Decimal("3.45"))
    assert item.is_settled is False


def test_n3_rejects_form_mismatch():
    with pytest.raises(ValueError):
        parse_caixa_tax_return(file(n3(tax_code="16"), form="18"), production=True)


def test_n3_malformed_values_remain_available_for_manual_review():
    detail = n3()[:142] + b"X" * 15 + n3()[157:]
    item = parse_caixa_tax_return(file(detail, z(), form="18"), production=True).batches[0].payments[0]
    assert item.guide.gross_revenue is None
    assert item.raw_guide == detail[110:230].decode("latin-1")
    assert item.is_settled is False
