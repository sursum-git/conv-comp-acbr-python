from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest


def remittance(*payments):
    origin = pagfor.BankAccount("748", "1234", " ", "547", "6")
    company = pagfor.Company("Comercio Sul", "12345678000195", origin, "0a42")
    return pagfor.PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), payments)


def account():
    bank = pagfor.BankAccount("748", "4321", "5", "123", "8", "X")
    beneficiary = pagfor.Beneficiary("Jose", "01234567890", bank)
    return pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "NF-1", "000")


def segment(**changes):
    values = dict(tax_id="01234567890", address=pagfor.PostalAddress(
        "Rua Um", "42", "Sao Paulo", "01001000", "SP", "Sala 1", "Centro"),
        due_date=date(2026, 12, 18), amount=Decimal("20.00"), abatement=Decimal("1.50"),
        discount=Decimal("0.25"), interest=Decimal("0.10"), penalty=Decimal("0.05"),
        document_code="NF-42", beneficiary_notice="1", government_unit_code=123, ispb="01234567")
    values.update(changes)
    return pagfor.AcbrSupplierSegmentB(**values)


def test_legacy_multiple_rich_b_and_c_keep_sequence_fields_and_totals():
    rich = pagfor.AcbrSupplierSegmentBPayment(account(), (segment(), segment(document_code="NF-43")))
    with_c = pagfor.AcbrSupplierSegmentCPayment(rich, (pagfor.Cnab240Retention(income_tax=Decimal("1.25")),))
    second = replace(account(), reference="NF-2", amount=Decimal("0.05"))
    result = pagfor.SicrediPagForGenerator().generate(remittance(with_c, second))
    assert result.errors == ()
    assert isinstance(result.content, bytes)
    rows = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in rows)
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C", "00005A", "00006B"]
    b = rows[3]
    assert b[17:32] == "1" + "01234567890".zfill(14)
    assert b[32:127] == ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
                         + "SAO PAULO".ljust(20) + "01001000" + "SP")
    assert b[127:210] == ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
                          + "000000000000010" + "000000000000005")
    assert b[210:] == "NF-42".ljust(15) + "1" + "000123" + "01234567"
    assert rows[-2][17:41] == "000008000000000000002000"
    assert rows[-1][17:29] == "000001000010"


def test_empty_b_and_current_profile_rejection():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account(), ())
    generator = pagfor.SicrediPagForGenerator()
    result = generator.generate(remittance(wrapped))
    assert result.errors == ()
    assert [row[13:14] for row in result.content.splitlines()[2:-2]] == [b"A"]
    assert [(w.code, w.field, w.reference) for w in result.warnings] == [
        ("beneficiary_document_not_transmitted", "tax_id", "NF-1")
    ]
    assert generator.generate(remittance(wrapped), account_layout="current_089_045").errors
    assert generator.generate(remittance(wrapped), dda=True).errors


def test_numeric_b_document_warning_and_c_wrapper():
    generator = pagfor.SicrediPagForGenerator()
    other = segment(tax_id="12345678901")
    missing = generator.generate(remittance(pagfor.AcbrSupplierSegmentBPayment(account(), (other,))))
    assert missing.errors == ()
    assert missing.warnings[0].reference == "NF-1"
    assert missing.content.splitlines()[3][17:32] == b"100012345678901"
    present = generator.generate(remittance(pagfor.AcbrSupplierSegmentBPayment(account(), (other, segment()))))
    assert present.errors == ()
    assert present.warnings == ()
    rich = pagfor.AcbrSupplierSegmentBPayment(account(), ())
    with_c = pagfor.AcbrSupplierSegmentCPayment(rich, (pagfor.Cnab240Retention(income_tax=Decimal("1.25")),))
    wrapped = generator.generate(remittance(with_c))
    assert wrapped.errors == ()
    assert wrapped.warnings[0].reference == "NF-1"


def test_rich_b_preserves_alphanumeric_cnpj():
    payment = account()
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="12ABC34501DE35"))
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (segment(tax_id="12ABC34501DE35"),))
    result = pagfor.SicrediPagForGenerator().generate(remittance(wrapped))
    assert result.errors == ()
    assert result.content.splitlines()[3][17:32] == b"212ABC34501DE35"
    assert pagfor.SicrediPagForGenerator().generate(remittance(payment)).errors
    missing = pagfor.AcbrSupplierSegmentBPayment(payment, ())
    omitted = pagfor.SicrediPagForGenerator().generate(remittance(missing))
    assert omitted.errors == ()
    assert omitted.warnings[0].code == "beneficiary_document_not_transmitted"


@pytest.mark.parametrize("wrapped,field", [
    (pagfor.AcbrSupplierSegmentBPayment(account(), []), "segments_b"),
    (pagfor.AcbrSupplierSegmentBPayment(account(), (segment(beneficiary_notice="X"),)), "beneficiary_notice"),
    (pagfor.AcbrSupplierSegmentBPayment(account(), (segment(ispb="123"),)), "ispb"),
    (pagfor.AcbrSupplierSegmentBPayment(replace(account(), ispb="12345678"), (segment(),)), "ispb"),
])
def test_invalid_rich_b_rejected_with_payment_reference(wrapped, field):
    result = pagfor.SicrediPagForGenerator().generate(remittance(wrapped))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, "NF-1")
