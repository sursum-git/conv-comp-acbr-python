from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, BradescoRetentionPayment,
    BradescoSegment5Payment, Cnab240Retention, PostalAddress,
)
from test_pagfor_bradesco import generate, remittance, segment5
from test_pagfor_bradesco_account_return import a, b, change, read


@pytest.fixture
def rich(remittance):
    payment = remittance.payments[0]
    address = PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP", "Sala 1", "Centro")
    return AcbrSupplierSegmentB(payment.beneficiary.tax_id, address, date(2026, 12, 18),
                                Decimal("20"), Decimal("1.50"), Decimal("0.25"), Decimal("0.10"),
                                Decimal("0.05"), "NF-42", 123, "5")


def test_rich_b_and_c_and_five_have_physical_sequence_and_correct_total(remittance, rich, segment5):
    payment = remittance.payments[0]
    wrapped = AcbrSupplierSegmentBPayment(payment, (rich, replace(rich, document_code="NF-43")))
    with_c = BradescoRetentionPayment(wrapped, (Cnab240Retention(income_tax=Decimal("1.23")),))
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(with_c, segment5),)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C", "000055"]
    first = rows[3]
    assert first[17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert first[32:127] == ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
                            + "SAO PAULO".ljust(20) + "01001000SP")
    assert first[127:210] == ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
                              + "000000000000010" + "000000000000005")
    assert first[210:240] == "NF-42".ljust(15) + "5" + "000123" + " " * 8
    assert rows[-2][17:41] == "000007000000000000012345"
    assert all(len(row) == 240 for row in rows)


@pytest.mark.parametrize("case,field", [("empty", "segments_b"), ("wrong_id", "tax_id"), ("ispb", "ispb")])
def test_invalid_rich_b_is_rejected(remittance, rich, case, field):
    if case == "wrong_id":
        rich = replace(rich, tax_id="12345678000195")
    elif case == "ispb":
        rich = replace(rich, ispb="12345678")
    segments = () if case == "empty" else (rich,)
    result = generate(replace(remittance, payments=(AcbrSupplierSegmentBPayment(remittance.payments[0], segments),)))
    assert result.content is None and result.errors[0].field == field


def test_repeated_b_return_is_preserved_and_requires_manual_review():
    first, second = b(), b(seq=3)
    payment = read(a(), first, second)
    assert payment.raw_b_complements == (first.decode("ascii"), second.decode("ascii"))
    assert not payment.is_settled


def test_rich_b_return_is_preserved_and_requires_manual_review():
    row = change(b(), 33, "RUA UM")
    payment = read(a(), row)
    assert payment.raw_b_complements == (row.decode("ascii"),)
    assert not payment.is_settled
