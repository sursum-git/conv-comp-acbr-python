from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor


@pytest.fixture
def data():
    company = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("341", "1234", " ", "12345", "6"), "")
    boleto = pagfor.BoletoPayment(
        "34196166700000123451101234567880057123457000", "Fornecedor", date(2026, 12, 20),
        Decimal("123.45"), Decimal("1.50"), Decimal("0.75"), date(2026, 12, 19), Decimal("122.70"),
        "NF-1", "", pagfor.IdentifiedParty("Empresa", "12345678000195"), pagfor.IdentifiedParty("Fornecedor", "01234567890"),
    )
    address = pagfor.PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    payment = pagfor.ItauBoletoSegmentBPayment(boleto, address, "email@example.com")
    remittance = pagfor.PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3), (payment,))
    return remittance, payment


def test_boleto_b_and_invoices_preserve_order_values_and_totals(data):
    remittance, payment = data
    invoice = pagfor.ItauInvoice("FAT1", date(2026, 12, 20), Decimal("123.45"), discount=Decimal("1.50"), interest=Decimal("0.75"))
    remittance = replace(remittance, payments=(replace(payment, invoices=(invoice,)), replace(payment.payment, payer_reference="NF-2")))
    result = pagfor.ItauPagForGenerator().generate(remittance)
    assert not result.errors
    header, batch, j, j52, b, c, j2, j52_2, total, trailer = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in (j, j52, b, c, j2, j52_2)] == ["00001J", "00001J", "00001B", "00001C", "00002J", "00002J"]
    assert b[17:32] == "1" + "01234567890".zfill(14)
    assert b[32:62] == "RUA UM".ljust(30) and b[127:227] == "email@example.com".ljust(100)
    assert c[37:60] == "20122026" + f"{12345:015d}"
    assert total[17:41] == "000008" + f"{24540:018d}"
    assert trailer[17:29] == "000001000010"
    assert all(len(row) == 240 for row in (header, batch, j, j52, b, c, j2, j52_2, total, trailer))


def test_boleto_b_rejects_pix(data):
    remittance, payment = data
    qr = replace(payment.payment, barcode="", pix_key="pix@example.com")
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(replace(payment, payment=qr),)))
    assert result.content is None and result.errors[0].field == "payment"


def test_boleto_b_counts_all_details_before_generation(data, monkeypatch):
    remittance, payment = data
    invoice = pagfor.ItauInvoice("FAT", date(2026, 12, 20), Decimal("122.70"))
    entry = replace(payment, invoices=(invoice,))
    monkeypatch.setattr("pagfor.itau._MAX_DETAIL_RECORDS", 3)
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == "payments"


def test_boleto_b_validates_email_and_forms(data):
    remittance, payment = data
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(replace(payment, email="x" * 101),)))
    assert result.content is None and result.errors[0].field == "email"
    other_bank = replace(payment.payment, barcode="237" + payment.payment.barcode[3:])
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(payment, other_bank)))
    assert result.content is None and result.errors[0].field == "barcode"
