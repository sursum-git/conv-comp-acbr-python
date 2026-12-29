"""Retorno CECRED: interpretação opcional do B informativo ACBr."""

import pytest

from pagfor import CecredAccountReturnInformationB, parse_cecred_account_return
from pagfor_bb_return_fixtures import record
from test_pagfor_acbr_account_return import a, b, batch, c, content


def information_b(sequence=2, *, ending="0123456789"):
    return record(
        (1, f"08500013{sequence:05d}B   "), (18, "2"), (19, "12345678000195"),
        (33, "INFO10"), (68, "INFO11"), (128, "INFO12"),
        (227, "1234" + ending),
    )


def test_acbr_information_reads_repeated_b_without_guessing_occurrences():
    first = information_b(2, ending="@!23456789")
    second = information_b(3, ending="0123456789")
    data = content(batch(a(), first, second, c(sequence=4)))
    with pytest.raises(ValueError):
        parse_cecred_account_return(data)
    returned = parse_cecred_account_return(data, b_layout="acbr_information")
    payment, = returned.batches[0].payments
    info1, info2 = payment.cecred_information_b
    assert isinstance(info1, CecredAccountReturnInformationB)
    assert (info1.sequence, info1.registration_type, info1.registration_number) == (2, "2", "12345678000195")
    assert (info1.information_10, info1.information_11, info1.information_12) == ("INFO10", "INFO11", "INFO12")
    assert (info1.government_unit_code, info1.ispb) == ("1234@!", "23456789")
    assert info1.raw_record.encode("latin-1") == first and info2.raw_record.encode("latin-1") == second
    assert payment.beneficiaries == ()
    assert [item.occurrences for item in payment.complements[:2]] == [None, None]
    assert len(payment.retentions) == 1 and not payment.is_settled


def test_explicit_mode_does_not_change_pix_b_or_validate_its_tail_as_information():
    data = content(batch(a(), b(pix=True), form="45"))
    default = parse_cecred_account_return(data)
    explicit = parse_cecred_account_return(data, b_layout="acbr_information")
    assert explicit == default
    assert explicit.batches[0].payments[0].cecred_information_b == ()


def test_invalid_layout_is_rejected():
    with pytest.raises(ValueError, match="b_layout"):
        parse_cecred_account_return(b"", b_layout="anything")
