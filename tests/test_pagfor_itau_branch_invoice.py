from dataclasses import replace
from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_itau_order_payment import order_payment, remittance


@pytest.mark.parametrize("kind,form", [("order", "10"), ("check", "02")])
def test_branch_invoice_preserves_a_and_counts_c_records(remittance, order_payment, kind, form):
    payment = order_payment if kind == "order" else pagfor.ItauCheckPayment(
        order_payment.beneficiary, order_payment.withdrawal_branch, order_payment.payment_date,
        order_payment.amount, order_payment.reference,
    )
    invoice = pagfor.ItauInvoice("FAT-01", date(2026, 12, 20), Decimal("12.56"))
    other_invoice = replace(invoice, reference="FAT-02", nominal_amount=Decimal("12.57"))
    address = pagfor.PostalAddress("Rua Um", "10", "Sao Paulo", "01001000", "SP")
    second = replace(payment, reference="SEM-C", amount=Decimal("0.01"))
    generator = pagfor.ItauPagForGenerator()
    details = pagfor.ItauAccountSegmentBPayment(pagfor.ItauInvoicePayment(payment, (invoice, other_invoice)),
                                               address, "cliente@example.com", "3")
    result = generator.generate(replace(remittance, payments=(details, second)))
    basic = generator.generate(replace(remittance, payments=(payment,)))
    assert result.errors == basic.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "20" + form + "040"
    original_a = basic.content.decode("ascii").splitlines()[2]
    assert rows[2] == original_a[:229] + "3" + original_a[230:]
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00001B", "00001C", "00001C", "00002A"]
    assert rows[3][17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert rows[3][127:227] == "cliente@example.com".ljust(100)
    assert rows[4][37:60] == "20122026" + "000000000001256"
    assert rows[4][210:230] == "FAT-01".ljust(20)
    assert rows[-2][17:41] == "000007000000000000002514"
    assert rows[-1][17:29] == "000001000009"


def test_branch_invoice_rejects_invalid_or_mixed_forms_atomically(remittance, order_payment):
    invoice = pagfor.ItauInvoice("FAT", date(2026, 12, 20), Decimal("25.13"))
    check = pagfor.ItauCheckPayment(order_payment.beneficiary, "1234", order_payment.payment_date,
                                    order_payment.amount, "CHEQUE")
    generator = pagfor.ItauPagForGenerator()
    bad = generator.generate(replace(remittance, payments=(order_payment, pagfor.ItauInvoicePayment(check, (invoice,)))))
    assert bad.content is None and bad.errors[0].field == "payments"
    empty = generator.generate(replace(remittance, payments=(pagfor.ItauInvoicePayment(order_payment, ()),)))
    assert empty.content is None and empty.errors[0].field == "invoices"
    invalid = replace(invoice, nominal_amount=Decimal("-1"))
    address = pagfor.PostalAddress("Rua Um", "10", "Sao Paulo", "01001000", "SP")
    invalid_item = pagfor.ItauAccountSegmentBPayment(pagfor.ItauInvoicePayment(order_payment, (invalid,)), address)
    bad_invoice = generator.generate(replace(remittance, payments=(order_payment, invalid_item)))
    assert bad_invoice.content is None and bad_invoice.errors[0].field == "invoice.nominal_amount"


def test_branch_invoice_requires_b_and_notice_matches_form(remittance, order_payment):
    invoice = pagfor.ItauInvoice("FAT", date(2026, 12, 20), Decimal("25.13"))
    address = pagfor.PostalAddress("Rua Um", "10", "Sao Paulo", "01001000", "SP")
    generator = pagfor.ItauPagForGenerator()
    missing = generator.generate(replace(remittance, payments=(pagfor.ItauInvoicePayment(order_payment, (invoice,)),)))
    assert missing.content is None and missing.errors[0].field == "payment"
    invalid_notice = pagfor.ItauAccountSegmentBPayment(order_payment, address, notice="5")
    result = generator.generate(replace(remittance, payments=(invalid_notice,)))
    assert result.content is None and result.errors[0].field == "notice"


@pytest.mark.parametrize("kind", ["order", "check"])
def test_branch_cnpj_with_five_leading_zeros_requires_identifying_b(remittance, order_payment, kind):
    beneficiary = pagfor.IdentifiedParty("Empresa", "00000123456789")
    order = replace(order_payment, beneficiary=beneficiary)
    payment = order if kind == "order" else pagfor.ItauCheckPayment(
        beneficiary, order.withdrawal_branch, order.payment_date, order.amount, order.reference,
    )
    generator = pagfor.ItauPagForGenerator()
    no_b = generator.generate(replace(remittance, payments=(payment,)))
    assert no_b.content is None and no_b.errors[0].field == "payment"
    address = pagfor.PostalAddress("Rua Um", "10", "Sao Paulo", "01001000", "SP")
    with_b = generator.generate(replace(remittance, payments=(pagfor.ItauAccountSegmentBPayment(payment, address),)))
    assert with_b.errors == ()
    assert with_b.content.splitlines()[3][17:32] == b"2" + beneficiary.tax_id.encode("ascii")
