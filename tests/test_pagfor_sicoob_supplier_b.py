from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor


@pytest.fixture
def sample():
    company = pagfor.Company("Empresa", "11222333000181", pagfor.BankAccount("756", "1234", "5", "318", "9"), "3984")
    beneficiary = pagfor.Beneficiary("Joao", "01234567890", pagfor.BankAccount("756", "123", "4", "4567", "8", "X"))
    payment = pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-1", "000")
    segment = pagfor.AcbrSupplierSegmentB(
        beneficiary.tax_id, pagfor.PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP", "Sala 1", "Centro"),
        due_date=date(2026, 12, 18), amount=Decimal("20.00"), abatement=Decimal("1.50"),
        discount=Decimal("0.25"), interest=Decimal("0.10"), penalty=Decimal("0.05"),
        document_code="NF-42", beneficiary_notice="5",
    )
    remittance = pagfor.PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,))
    return remittance, payment, segment


def test_sicoob_rich_b_preserves_a_and_writes_fields_and_totals(sample):
    remittance, payment, segment = sample
    second = replace(payment, reference="NF-2", amount=Decimal("0.05"))
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (segment,))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(wrapped, second)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    original = pagfor.SicoobPagForGenerator().generate(remittance).content.decode("ascii").splitlines()
    assert rows[2] == original[2]
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003A", "00004B"]
    b = rows[3]
    assert b[17:32] == "1" + "01234567890".zfill(14)
    assert b[32:127] == ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
                          + "SAO PAULO".ljust(20) + "01001000SP")
    assert b[127:210] == ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
                          + "000000000000010" + "000000000000005")
    assert b[210:240] == "NF-42".ljust(15) + "5" + "000000" + " " * 8
    assert rows[-2][17:41] == "000006000000000000002000"
    assert rows[-1][17:29] == "000001000008"


def test_sicoob_rich_b_accepts_alphanumeric_cnpj_and_checks_equality(sample):
    remittance, payment, segment = sample
    document = "AB345678000195"
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=document))
    segment = replace(segment, tax_id=document)
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (segment,))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[3][17:32] == "2" + document
    assert all(len(row) == 240 for row in rows)

    different = replace(segment, tax_id="CD345678000195")
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (different,))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert result.errors[0].field == "tax_id"


@pytest.mark.parametrize(("change", "field"), [
    ({"due_date": None}, "due_date"),
    ({"tax_id": "52998224725"}, "tax_id"),
    ({"beneficiary_notice": "1"}, "beneficiary_notice"),
    ({"government_unit_code": 1}, "government_unit_code"),
    ({"ispb": "12345678"}, "ispb"),
])
def test_sicoob_rich_b_rejects_unsafe_fields_without_partial_output(sample, change, field):
    remittance, payment, segment = sample
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (replace(segment, **change),))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(payment, wrapped)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, payment.reference)


@pytest.mark.parametrize("segments", [(), (None,), (None, None)])
def test_sicoob_rich_b_requires_nonempty_valid_segments(sample, segments):
    remittance, payment, _ = sample
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, segments)
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert result.errors[0].field == "segments_b"


def test_multiple_supplier_b_and_retention_keep_physical_sequence_and_total(sample):
    remittance, payment, segment = sample
    second = replace(segment, document_code="NF-43")
    rich = pagfor.AcbrSupplierSegmentBPayment(payment, (segment, second))
    entry = pagfor.AcbrSupplierSegmentCPayment(rich, (pagfor.Cnab240Retention(income_tax=Decimal("1.23")),))
    next_payment = replace(payment, reference="NF-2", amount=Decimal("0.05"))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(entry, next_payment)))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C", "00005A", "00006B"]
    assert [row[210:225].rstrip() for row in rows[3:5]] == ["NF-42", "NF-43"]
    assert rows[5][17:32] == "000000000000123"
    assert rows[-2][17:41] == "000008000000000000002000"
    assert rows[-1][17:29] == "000001000010"


def test_multiple_supplier_b_enforces_the_physical_sequence_limit(sample):
    remittance, payment, segment = sample
    entry = pagfor.AcbrSupplierSegmentBPayment(payment, (segment,) * 99999)
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_sicoob_rich_b_can_be_used_in_multilot(sample):
    remittance, payment, segment = sample
    wrapped = replace(remittance, payments=(pagfor.AcbrSupplierSegmentBPayment(payment, (segment,)),))
    result = pagfor.SicoobPagForGenerator().generate_batches((remittance, wrapped))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert any(row[:8] == "75600023" and row[13] == "B" and row[210:225] == "NF-42".ljust(15) for row in rows)


def test_sicoob_rich_b_rejects_nonnumeric_address_number(sample):
    remittance, payment, segment = sample
    invalid = replace(segment, address=replace(segment.address, number="42A"))
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (invalid,))
    result = pagfor.SicoobPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("address.number", payment.reference)
