from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment,
                    AccountPayment, BankAccount, BanrisulPagForGenerator, Beneficiary, Cnab240Retention,
                    Company, PaymentRemittance, PostalAddress)


@pytest.fixture
def remittance():
    company = Company("Empresa", "12345678000195", BankAccount("041", "1234", "0", "547", "6"), "0042")
    beneficiary = Beneficiary("Maria", "01234567890", BankAccount("000", "4321", "0", "123", "8", "0"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-123", "888",
                             transfer_method="TED", transfer_code="00010", ispb="01234567")
    address = PostalAddress("Rua Um", "123", "Porto Alegre", "90000000", "RS")
    b = AcbrSupplierSegmentB(beneficiary.tax_id, address, due_date=date(2026, 12, 15))
    entry = AcbrSupplierSegmentBPayment(payment, (b,))
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (entry,))


def test_ted_ispb_and_cancellation_preserve_identification(remittance):
    generator = BanrisulPagForGenerator()
    result = generator.generate(remittance)
    canceled = generator.generate_transfer_cancellation(remittance, original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors and not canceled.errors
    rows = result.content.decode("ascii").split("\r\n")
    canceled_rows = canceled.content.decode("ascii").split("\r\n")
    assert rows[1][8:17] == "C2003107 "
    assert rows[2][13:23] == "A000888000"
    assert rows[3][13:18] == "B   1"
    assert rows[3][32:67] == "RUA UM".ljust(30) + "123  "
    assert rows[3][127:135] == "15122026"
    assert rows[3][232:240] == "01234567"
    assert canceled_rows[2][13:17] == "A999"
    assert canceled_rows[2][17:] == rows[2][17:]
    assert canceled_rows[3] == rows[3]
    assert rows[-3][17:41] == "000004000000000000001995"


@pytest.mark.parametrize("ispb", [None, "1234", "0123456A"])
def test_ted_ispb_requires_eight_digits(remittance, ispb):
    entry = remittance.payments[0]
    payment = replace(entry.payment, ispb=ispb)
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(replace(entry, payment=payment),)))
    assert result.content is None
    assert result.errors[0].field == "ispb"


def test_ted_ispb_rejects_nonzero_compe_in_brr_profile(remittance):
    entry = remittance.payments[0]
    payment = entry.payment
    beneficiary = replace(payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="341"))
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(replace(entry, payment=replace(payment, beneficiary=beneficiary)),)))
    assert result.content is None
    assert result.errors[0].field == "bank_code"


def test_conventional_ted_does_not_discard_ispb(remittance):
    payment = remittance.payments[0].payment
    beneficiary = replace(payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="341"))
    payment = replace(payment, beneficiary=beneficiary, clearing_house_code="018")
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert result.content is None
    assert result.errors[0].field == "ispb"


def test_ted_requires_detailed_b_and_address(remittance):
    entry = remittance.payments[0]
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(entry.payment,)))
    assert result.content is None and result.errors[0].field == "segments_b"
    segment = replace(entry.segments_b[0], address=replace(entry.segments_b[0].address, street=""))
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(replace(entry, segments_b=(segment,)),)))
    assert result.content is None and result.errors[0].field == "street"


def test_ted_rich_b_and_retention_emit_a_b_c(remittance):
    entry = AcbrSupplierSegmentCPayment(remittance.payments[0], (Cnab240Retention(income_tax=Decimal("1.00")),))
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.errors == ()
    rows = result.content.decode("ascii").split("\r\n")
    assert [row[13] for row in rows[2:5]] == ["A", "B", "C"]
    assert rows[3][232:240] == "01234567"
    assert rows[5][17:41] == "000005000000000000001995"


def test_ted_rich_b_and_retentions_reject_more_than_99999_details(remittance):
    entry = AcbrSupplierSegmentCPayment(remittance.payments[0], (Cnab240Retention(),) * 99998)
    result = BanrisulPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None
    assert result.errors[0].field == "payments"
