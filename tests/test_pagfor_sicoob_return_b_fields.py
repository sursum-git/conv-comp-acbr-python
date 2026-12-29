from datetime import date
from decimal import Decimal

import pagfor

from test_pagfor_sicoob_account_return import a, b, batch, contents, pix_b


def test_conventional_b_fields_are_structured_in_both_return_readers():
    address = ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
               + "SAO PAULO".ljust(20) + "01001000SP")
    amounts = ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
               + "000000000000010" + "000000000000005")
    first = b((33, address), (128, amounts), (211, "NF-42".ljust(15)), (233, "12345678"))
    second = b((211, "NF-43".ljust(15)), seq=3)
    file = contents(batch(a(), first, second))

    for reader in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
        payment = reader(file, production=True, supplier_b_layout="acbr_compatibility").batches[0].payments[0]
        first_b, second_b = payment.beneficiaries
        assert first_b.sequence == 2 and second_b.sequence == 3
        assert (first_b.street, first_b.address_number, first_b.city, first_b.state) == (
            "RUA UM", "00042", "SAO PAULO", "SP",
        )
        assert first_b.due_date == date(2026, 12, 18)
        assert (first_b.nominal_amount, first_b.rebate_amount, first_b.discount_amount,
                first_b.interest_amount, first_b.penalty_amount) == (
            Decimal("20.00"), Decimal("1.50"), Decimal("0.25"), Decimal("0.10"), Decimal("0.05"),
        )
        assert (first_b.document_code, second_b.document_code) == ("NF-42", "NF-43")
        assert first_b.raw_occurrences == first[230:].decode("latin-1")
        assert first_b.occurrences == ()  # a cauda contém ISPB, não ocorrências
        assert payment.raw_b_complements == (first[14:].decode("latin-1"), second[14:].decode("latin-1"))
        assert payment.beneficiary_layout == "acbr_compatibility"
        assert not payment.is_settled


def test_single_conventional_b_keeps_existing_settlement_decision():
    file = contents(batch(a(), b()))
    payment = pagfor.parse_sicoob_account_return(
        file, production=True, supplier_b_layout="acbr_compatibility",
    ).batches[0].payments[0]
    assert payment.is_settled
    assert len(payment.beneficiaries) == 1


def test_pix_and_payroll_b_are_not_read_as_conventional_supplier_fields():
    pix = contents(batch(a((18, "009756")), pix_b(), form="45"))
    payroll = contents(batch(a(), b(), service="30", header=((103, "FOLHA".ljust(40)),)))
    pix_payment = pagfor.parse_sicoob_return(pix).batches[0].payments[0]
    payroll_payment = pagfor.parse_sicoob_return(payroll).batches[0].payments[0]
    assert pix_payment.pix is not None and pix_payment.beneficiaries == ()
    assert payroll_payment.beneficiaries == () and payroll_payment.raw_b_complements
