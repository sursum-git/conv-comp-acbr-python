from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from test_pagfor_itau_account_return import a, change, file, lot


@pytest.fixture
def remittance():
    company = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("341", "1234", " ", "12345", "6"), "")
    return pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 11, 9, 30), ())


@pytest.fixture
def beneficiary():
    return pagfor.Beneficiary("Cedente", "11222333000181", pagfor.BankAccount("341", "4321", " ", "54321", "7"))


@pytest.mark.parametrize(("kind", "identification", "expected"), [
    ("1", "", "0" * 14),
    ("2", "12345678", "12345678" + " " * 6),
    ("3", "11222333000181", "11222333000181"),
])
def test_electronic_invoice_identification_and_positions(remittance, beneficiary, kind, identification, expected):
    payment = pagfor.ItauElectronicInvoicePayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "NF-42", kind, identification)
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(payment,)), file_layout="080")
    assert not result.errors
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2032040 "
    assert detail[:23] == "3410001300001A000000341"
    assert detail[177:191] == expected
    assert detail[191:197] == " " * 6
    assert detail[203:217] == "11222333000181"
    assert detail[217:229] == kind + " " * 11
    assert subtotal[17:41] == "000003000000000000012345"
    assert trailer[17:29] == "000001000005"
    assert all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))


def test_third_party_and_supplier_cnpj_can_be_used_without_account(remittance):
    party = pagfor.IdentifiedParty("Fornecedor", "11222333000181")
    base = pagfor.ItauElectronicInvoicePayment(party, date(2026, 12, 15), Decimal("1"), "REF", "1")
    for payment in (base, replace(base, identification_type="3", identification="99888777000166")):
        result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(payment,)))
        assert not result.errors
        detail = result.content.decode("ascii").splitlines()[2]
        assert detail[20:23] == "000" and detail[23:43] == " " * 20


def test_electronic_invoice_can_share_file_with_separate_account_batch(remittance, beneficiary):
    invoice = pagfor.ItauElectronicInvoicePayment(beneficiary, date(2026, 12, 15), Decimal("1"), "NF", "2", "42")
    account = pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("2"), "CONTA", "000")
    generator = pagfor.ItauPagForGenerator()
    result = generator.generate_batches((replace(remittance, payments=(invoice,)), replace(remittance, payments=(account,))))
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert lines[1][11:13] == "32" and lines[4][11:13] == "01"
    assert lines[-1][17:29] == "000002000009"


def test_electronic_invoice_with_b_identifies_cnpj_and_preserves_totals(remittance):
    party = pagfor.Beneficiary("Cedente", "00000123000100", pagfor.BankAccount("341", "4321", " ", "54321", "7"))
    invoice = pagfor.ItauElectronicInvoicePayment(party, date(2026, 12, 15), Decimal("12.34"), "NF-B", "2", "42")
    address = pagfor.PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    wrapped = pagfor.ItauAccountSegmentBPayment(invoice, address, "fiscal@example.com")
    normal = replace(invoice, beneficiary=replace(party, tax_id="11222333000181"), reference="NF-A")
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(wrapped, normal)))
    assert not result.errors
    _, batch, a, b, a2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2032040"
    assert a[8:14] == "00001A" and b[8:14] == "00001B" and a2[8:14] == "00002A"
    assert a[203:217] == "00000123000100" and b[17:32] == "2" + "00000123000100"
    assert b[32:62] == "RUA UM".ljust(30) and b[127:227] == "fiscal@example.com".ljust(100)
    assert subtotal[17:41] == "000005" + f"{2468:018d}"
    assert trailer[17:29] == "000001000007"


def test_electronic_invoice_b_rejects_unsupported_notice(remittance, beneficiary):
    payment = pagfor.ItauElectronicInvoicePayment(beneficiary, date(2026, 12, 15), Decimal("1"), "NF", "2", "42")
    address = pagfor.PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    wrapped = pagfor.ItauAccountSegmentBPayment(payment, address, notice="3")
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None and result.errors[0].field == "notice"


def test_electronic_invoice_b_counts_each_physical_detail(remittance, beneficiary, monkeypatch):
    payment = pagfor.ItauElectronicInvoicePayment(beneficiary, date(2026, 12, 15), Decimal("1"), "NF", "2", "42")
    address = pagfor.PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    wrapped = pagfor.ItauAccountSegmentBPayment(payment, address)
    monkeypatch.setattr("pagfor.itau._MAX_DETAIL_RECORDS", 2)
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(wrapped, payment)))
    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize(("changes", "field"), [
    ({"identification_type": "4"}, "identification_type"),
    ({"identification_type": "1", "identification": "42"}, "identification"),
    ({"identification_type": "2", "identification": ""}, "identification"),
    ({"identification_type": "2", "identification": "123456789"}, "identification"),
    ({"identification_type": "3", "identification": "12345678000195"}, "identification"),
    ({"beneficiary": pagfor.IdentifiedParty("Cedente", "11222333000181")}, "bank_account"),
    ({"beneficiary": pagfor.Beneficiary("Cedente", "00000123000100", pagfor.BankAccount("341", "4321", " ", "54321", "7"))}, "beneficiary.tax_id"),
])
def test_invalid_input_is_rejected_with_reference(remittance, beneficiary, changes, field):
    payment = pagfor.ItauElectronicInvoicePayment(beneficiary, date(2026, 12, 15), Decimal("1"), "REF", "2", "42")
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(replace(payment, **changes),)))
    assert result.content is None and result.errors[0].field == field and result.errors[0].reference == "REF"


def test_form_32_return_preserved_for_manual_review():
    detail = change(change(a(), 178, "12345678" + " " * 6), 218, "2")
    content = file(lot(detail, form="32"))
    dedicated = pagfor.parse_itau_account_return(content, production=True).batches[0].payments[0]
    mixed = pagfor.parse_itau_return(content, production=True).batches[0].payments[0]
    for payment in (dedicated, mixed):
        assert not payment.is_settled
        assert payment.electronic_invoice.identification_type == "2"
        assert payment.electronic_invoice.identification == "12345678" + " " * 6
        assert payment.electronic_invoice.raw_segment == detail.decode("ascii")


@pytest.mark.parametrize(("action", "movement", "kwargs"), [
    ("cancel", "999", {}),
    ("reschedule", "519", {"new_payment_date": date(2026, 12, 20)}),
    ("change_amount", "517", {"new_payment_amount": Decimal("50")}),
])
def test_electronic_invoice_schedule_instructions(remittance, action, movement, kwargs):
    instruction = pagfor.ItauScheduleInstruction("32", "NOSSO-1", action, **kwargs)
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    _, batch, detail, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[7:16] == "1C2032040" and detail[13:17] == "A" + movement
    assert detail[134:149] == "NOSSO-1".ljust(15)
    assert detail[104:119] == "0" * 15 and detail[177:191] == "0" * 14 and detail[217] == "0"
    assert subtotal[23:41] == "0" * 18
