"""CIT de TED Banrisul e preservação dos complementos."""

from dataclasses import replace
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_banrisul_ted_ispb import remittance
from test_pagfor_banrisul_account_return import a, b, batch, content, read


def test_cit_preserves_ispb_rich_b_and_retention(remittance):
    rich, = remittance.payments
    entry = pagfor.AcbrSupplierSegmentCPayment(
        rich, (pagfor.Cnab240Retention(income_tax=Decimal("1.00")),),
    )
    generator = pagfor.BanrisulPagForGenerator()
    plain = generator.generate(replace(remittance, payments=(entry,)))
    wrapped = pagfor.BanrisulTedCitPayment(entry, "CIT-123")
    result = generator.generate(replace(remittance, payments=(wrapped,)))
    assert not plain.errors and not result.errors
    old, new = plain.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert new[2] == old[2][:177] + "CIT-123".ljust(25) + " " * 15 + old[2][217:]
    assert new[3:] == old[3:]
    assert [row[13] for row in new[2:-2]] == ["A", "B", "C"]


def test_cit_cancellation_and_multilot_preserve_original_data(remittance):
    rich, = remittance.payments
    cit = pagfor.BanrisulTedCitPayment(rich, "CIT-123")
    payload = replace(remittance, payments=(cit,))
    gen = pagfor.BanrisulPagForGenerator()
    inclusion = gen.generate(payload)
    cancellation = gen.generate_transfer_cancellation(payload, original_agreement_code="0042", last_file_sequence=77)
    assert not inclusion.errors and not cancellation.errors
    original, excluded = inclusion.content.splitlines(), cancellation.content.splitlines()
    assert excluded[2] == original[2][:14] + b"999" + original[2][17:]
    assert excluded[3:] == original[3:]
    combined = gen.generate_batches((payload, payload), operations=("include", "cancel_transfer"),
                                    original_agreement_code="0042", last_file_sequence=77)
    assert not combined.errors
    rows = combined.content.splitlines()
    assert rows[2][177:202] == rows[6][177:202] == b"CIT-123".ljust(25)


def test_cit_works_for_ted_to_payment_institution(remittance):
    rich, = remittance.payments
    account = replace(rich.payment.beneficiary.bank_account, account_type="02",
                      payment_account_number="12345678901234567890")
    beneficiary = replace(rich.payment.beneficiary, bank_account=account)
    ted = replace(rich.payment, beneficiary=beneficiary)
    wrapped = pagfor.BanrisulTedCitPayment(ted, "CIT-IF")
    result = pagfor.BanrisulPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors
    rows = result.content.splitlines()
    assert rows[1][9:11] == b"23" and [row[13:14] for row in rows[2:-2]] == [b"A", b"B", b"C"]
    assert rows[2][177:202] == b"CIT-IF".ljust(25) and rows[3][232:240] == b"01234567"


@pytest.mark.parametrize("identifier", ["", "x" * 26, "linha\nextra", "invalido\u00e9"])
def test_cit_rejects_invalid_identifiers(remittance, identifier):
    entry = pagfor.BanrisulTedCitPayment(remittance.payments[0], identifier)
    result = pagfor.BanrisulPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == "transaction_identifier"


def test_cit_rejects_non_ted_and_preserves_return_information(remittance):
    rich, = remittance.payments
    non_ted = replace(rich.payment, transfer_method=None)
    wrapped = pagfor.BanrisulTedCitPayment(non_ted, "CIT-123")
    result = pagfor.BanrisulPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None and result.errors[0].field == "payment"
    item = read(content(batch(a(p178="CIT-123"), b(), form="03"))).batches[0].payments[0]
    assert item.raw_information == "CIT-123".ljust(40)
    assert item.additional_information == "CIT-123" and not item.is_settled
