"""Informação 2 do segmento A em pagamentos Sicoob."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_sicoob import external, generate, pix, remittance
from test_pagfor_sicoob_account_return import a, b, payment


def test_message_preserves_rich_b_c_and_financial_totals(remittance):
    base, = remittance.payments
    address = pagfor.PostalAddress("Rua Um", "12", "Porto Alegre", "90000000", "RS")
    segment = pagfor.AcbrSupplierSegmentB(base.beneficiary.tax_id, address, due_date=date(2026, 12, 15))
    b_payment = pagfor.AcbrSupplierSegmentBPayment(base, (segment,))
    payment_with_c = pagfor.AcbrSupplierSegmentCPayment(b_payment, (pagfor.Cnab240Retention(income_tax=Decimal("1.00")),))
    generator = pagfor.SicoobPagForGenerator()
    plain = generator.generate(replace(remittance, payments=(payment_with_c,)))
    wrapped = pagfor.SicoobAccountMessagePayment(payment_with_c, "Nota Fiscal 42")
    result = generator.generate(replace(remittance, payments=(wrapped,)))
    assert not plain.errors and not result.errors
    before, after = (value.content.decode("ascii").splitlines() for value in (plain, result))
    assert after[2][177:217] == "Nota Fiscal 42".ljust(40)
    assert after[2][:177] == before[2][:177] and after[2][217:] == before[2][217:]
    assert after[3:] == before[3:]


def test_ted_savings_message_does_not_overwrite_pp_and_multilot(remittance):
    base, = remittance.payments
    ted = external(base, "TED", "018", "00010")
    ted = replace(ted, beneficiary=replace(ted.beneficiary, bank_account=replace(ted.beneficiary.bank_account, account_type="03")))
    wrapped = pagfor.SicoobAccountMessagePayment(ted, "Pagamento")
    generator = pagfor.SicoobPagForGenerator()
    result = generator.generate_batches((remittance, replace(remittance, payments=(wrapped,))))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    a = next(row for row in rows if row[3:8] == "00023" and row[13] == "A")
    assert a[177:217] == "Pagamento".ljust(40)
    assert a[219:226] == "00010PP"


def test_message_payroll_and_incompatible_pix_siape(remittance, pix):
    base, = remittance.payments
    generator = pagfor.SicoobPagForGenerator()
    wrapped = pagfor.SicoobAccountMessagePayment(base, "Salario")
    result = generator.generate_payroll(replace(remittance, payments=(wrapped,)), payroll_name="FOLHA")
    assert not result.errors and result.content.decode("ascii").splitlines()[2][177:217] == "Salario".ljust(40)
    siape = pagfor.SicoobSiapePayrollPayment(base, "12345", "123456789", "123456", "1")
    result = generator.generate_payroll(replace(remittance, payments=(replace(wrapped, payment=siape),)), payroll_name="FOLHA")
    assert result.content is None and result.errors
    result = generator.generate(replace(remittance, payments=(replace(wrapped, payment=pix),)))
    assert result.content is None and result.errors[0].field == "payment"


@pytest.mark.parametrize("message", ["", "x" * 41, "linha\noutra", "nao ASCII: é"])
def test_bad_messages_reject_whole_file(remittance, message):
    base, = remittance.payments
    result = generate(replace(remittance, payments=(base, pagfor.SicoobAccountMessagePayment(base, message))))
    assert result.content is None and result.errors[0].field == "message"


def test_return_preserves_information_without_changing_settlement():
    ordinary = payment(a(), b())
    message = "Mensagem recebida".ljust(40)
    informed = payment(a((178, message)), b())
    assert ordinary.is_settled
    assert informed.raw_information == message
    assert not informed.is_settled
