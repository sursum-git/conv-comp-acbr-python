from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import BankAccount, Company, ItauPagForGenerator, ItauScheduleInstruction, PaymentRemittance
from test_pagfor_itau_payroll_return import a as returned_a, change, file as return_file, lot as return_lot
from pagfor import parse_itau_payroll_return


def remittance(*payments):
    company = Company("Empresa", "12345678000195", BankAccount("341", "1", " ", "234", "5"), "")
    return PaymentRemittance(company, 1, datetime(2026, 12, 1), payments)


@pytest.mark.parametrize("form", ["01", "60"])
def test_payroll_maintenance_uses_salary_service_and_zero_financial_total(form):
    payments = (
        ItauScheduleInstruction(form, "CANCELAR", "cancel", payroll=True),
        ItauScheduleInstruction(form, "DATA", "reschedule", date(2026, 12, 15), payroll=True),
        ItauScheduleInstruction(form, "VALOR", "change_amount", new_payment_amount=Decimal("125.50"), payroll=True),
    )
    result = ItauPagForGenerator().generate(remittance(*payments), file_layout="080")
    assert not result.errors
    header, batch, cancel, reschedule, changed, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[14:17] == "080"
    assert batch[:17] == "34100011C30" + form + "040 "
    assert [row[13:17] for row in (cancel, reschedule, changed)] == ["A999", "A519", "A517"]
    assert [row[134:149].strip() for row in (cancel, reschedule, changed)] == ["CANCELAR", "DATA", "VALOR"]
    assert reschedule[93:101] == "15122026"
    assert changed[119:134] == "000000000012550"
    assert subtotal[17:] == "000005" + "0" * 56 + " " * 161
    assert trailer[17:29] == "000001000007"
    assert all(len(row) == 240 for row in (header, batch, cancel, reschedule, changed, subtotal, trailer))


@pytest.mark.parametrize("payments,field", [
    ((ItauScheduleInstruction("60", "N1", "cancel"),), "payment_form"),
    ((ItauScheduleInstruction("41", "N1", "cancel", payroll=True),), "payment_form"),
    ((ItauScheduleInstruction("01", "N1", "cancel", payroll="sim"),), "payroll"),
    ((ItauScheduleInstruction("01", "N1", "cancel", payroll=True),
      ItauScheduleInstruction("01", "N2", "cancel")), "payroll"),
    ((ItauScheduleInstruction("01", "N1", "cancel", payroll=True),
      ItauScheduleInstruction("60", "N2", "cancel", payroll=True)), "payment_form"),
])
def test_payroll_maintenance_rejects_incompatible_batches(payments, field):
    result = ItauPagForGenerator().generate(remittance(*payments))
    assert result.content is None
    assert result.errors[0].field == field


def test_payroll_and_supplier_maintenance_can_share_file_in_separate_batches():
    supplier = remittance(ItauScheduleInstruction("01", "FORNECEDOR", "cancel"))
    payroll = remittance(ItauScheduleInstruction("01", "FOLHA", "cancel", payroll=True))
    result = ItauPagForGenerator().generate_batches((supplier, payroll))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C2001040"
    assert rows[4][7:16] == "1C3001040"
    assert rows[-1][17:29] == "000002000008"


@pytest.mark.parametrize("form", ["01", "60"])
def test_payroll_maintenance_return_stays_for_manual_review(form):
    detail = change(returned_a(), 15, "999")
    content = return_file(return_lot(detail, form=form, total=0))
    payment, = parse_itau_payroll_return(content, production=True).batches[0].payments
    assert payment.movement == "999"
    assert not payment.is_settled
