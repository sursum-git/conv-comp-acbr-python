from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, BBRetentionPayment, Cnab240Retention,
    PagForGenerator, PostalAddress, parse_bb_account_return,
)
from test_pagfor_banco_do_brasil import concession, remittance
from test_pagfor_bb_account_return import account, b, batch
from pagfor_bb_return_fixtures import contents, z


@pytest.fixture
def rich(remittance):
    payment = remittance.payments[0]
    address = PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP", "Sala 1", "Centro")
    segment = AcbrSupplierSegmentB(
        payment.beneficiary.tax_id, address, due_date=date(2026, 12, 18), amount=Decimal("20"),
        abatement=Decimal("1.50"), discount=Decimal("0.25"), interest=Decimal("0.10"),
        penalty=Decimal("0.05"), document_code="NF-42", beneficiary_notice="5", government_unit_code=123,
    )
    return payment, segment


def test_bb_rich_segments_and_retentions_keep_sequence_and_totals(remittance, rich):
    payment, segment = rich
    wrapped = AcbrSupplierSegmentBPayment(payment, (segment, replace(segment, document_code="NF-43")))
    entry = BBRetentionPayment(wrapped, (Cnab240Retention(income_tax=Decimal("1.23")),))
    result = PagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C"]
    first = rows[3]
    assert first[17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert first[32:127] == ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
                            + "SAO PAULO".ljust(20) + "01001000SP")
    assert first[127:210] == ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
                              + "000000000000010" + "000000000000005")
    assert first[210:240] == "NF-42".ljust(15) + "5" + "000123" + " " * 8
    assert rows[-2][17:41] == "000006000000000000012345"
    assert rows[-1][17:29] == "000001000008"


@pytest.mark.parametrize("neutral", (False, True))
def test_bb_alpha_rich_document_and_neutral_flag_are_preserved(remittance, rich, neutral):
    payment, segment = rich
    tax_id = "AB345678000195"
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=tax_id), bb_conventional_b=neutral)
    entry = AcbrSupplierSegmentBPayment(payment, (replace(segment, tax_id=tax_id),))
    result = PagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    details = result.content.decode("ascii").splitlines()[2:-2]
    assert [row[13] for row in details] == ["A"] + ["B"] * (2 if neutral else 1)
    assert all(row[17:32] == "2" + tax_id for row in details[1:])


def test_bb_rich_b_multilot_and_empty_wrapper(remittance, rich):
    payment, segment = rich
    wrapped = replace(remittance, payments=(AcbrSupplierSegmentBPayment(payment, (segment,)),))
    empty = replace(remittance, payments=(AcbrSupplierSegmentBPayment(payment, ()),))
    generator = PagForGenerator()
    assert generator.generate(empty).content == generator.generate(remittance).content
    result = generator.generate_batches((remittance, wrapped))
    assert not result.errors
    assert any(row[:8] == "00100023" and row[13] == "B" and row[210:225].strip() == "NF-42"
               for row in result.content.decode("ascii").splitlines())


@pytest.mark.parametrize("case,field", [("document", "tax_id"), ("ispb", "ispb"),
                                      ("chamber", "segments_b"), ("list", "segments_b")])
def test_bb_rich_b_rejects_incompatible_input(remittance, rich, case, field):
    payment, segment = rich
    if case == "document":
        segment = replace(segment, tax_id="12345678000195")
    elif case == "ispb":
        segment = replace(segment, ispb="12345678")
    elif case == "chamber":
        payment = replace(payment, clearing_house_code="988", ispb="12345678")
    segments = [segment] if case == "list" else (segment,)
    result = PagForGenerator().generate(replace(remittance, payments=(AcbrSupplierSegmentBPayment(payment, segments),)))
    assert result.content is None and result.errors[0].field == field


def test_bb_return_preserves_repeated_b_for_manual_review():
    first, second = b("00002"), b("00003")
    result = parse_bb_account_return(contents(batch(account(), first, second, z(sequence=4)), stage="PROCESSAMEN"))
    payment, = result.batches[0].payments
    assert payment.raw_b_complements == (first.decode("ascii"), second.decode("ascii"))
    assert not payment.is_settled


def test_bb_rich_b_rejects_a_non_account_payment(remittance, concession, rich):
    _, segment = rich
    entry = AcbrSupplierSegmentBPayment(concession, (segment,))
    result = PagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == "payment"
