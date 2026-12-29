import pytest

from pagfor import parse_itau_account_return, parse_itau_payroll_return
from test_pagfor_itau_account_return import a, change, file, lot
from test_pagfor_itau_payroll_return import a as payroll_a
from test_pagfor_itau_payroll_return import change as payroll_change
from test_pagfor_itau_payroll_return import file as payroll_file
from test_pagfor_itau_payroll_return import lot as payroll_lot
from test_pagfor_itau_pix_return import pix_a


@pytest.mark.parametrize("form,bank", [("03", "033"), ("41", "033"), ("43", "033"), ("01", "341")])
def test_itau_return_preserves_account_details_without_changing_settlement(form, bank):
    base = change(a(), 21, bank)
    if bank != "341":
        base = change(base, 42, "X7")
    line = change(change(change(change(base, 178, "PAGAMENTO DE SERVICO".ljust(20)), 218, "07"), 220, "00123"), 230, "3")
    result = parse_itau_account_return(file(lot(line, form=form)), production=True).batches[0].payments[0]
    original = parse_itau_account_return(file(lot(base, form=form)), production=True).batches[0].payments[0]

    assert result.is_settled == original.is_settled
    assert result.raw_segment_a == line.decode("latin-1")
    assert result.payment_information == "PAGAMENTO DE SERVICO"
    assert result.beneficiary_notice == "3"
    assert result.doc_purpose == ("07" if form == "03" else None)
    assert result.ted_purpose == ("00123" if form in ("41", "43") else None)
    assert result.employee_status is None


def test_itau_payroll_return_exposes_employee_status_with_original_segment():
    line = payroll_change(payroll_change(payroll_a(), 178, "FOLHA MENSAL".ljust(20)), 218, "21")
    payment = parse_itau_payroll_return(payroll_file(payroll_lot(line))).batches[0].payments[0]

    assert payment.raw_segment_a == line.decode("latin-1")
    assert payment.payment_information == "FOLHA MENSAL"
    assert payment.employee_status == "21"
    assert payment.doc_purpose is payment.ted_purpose is None
    assert not payment.is_settled


def test_itau_electronic_invoice_preserves_original_a_without_conventional_interpretation():
    line = change(a(), 178, "12345678".ljust(14))
    payment = parse_itau_account_return(file(lot(line, form="32"))).batches[0].payments[0]

    assert payment.raw_segment_a == line.decode("latin-1")
    assert payment.payment_information is payment.doc_purpose is payment.employee_status is None
    assert payment.ted_purpose is payment.beneficiary_notice is None
    assert not payment.is_settled


def test_itau_pix_preserves_payment_information_and_notice():
    line = change(change(pix_a(), 178, "PAGAMENTO PIX".ljust(20)), 230, "3")
    payment = parse_itau_account_return(file(lot(line, form="45"))).batches[0].payments[0]

    assert payment.raw_segment_a == line.decode("latin-1")
    assert payment.payment_information == "PAGAMENTO PIX"
    assert payment.beneficiary_notice == "3"
    assert payment.doc_purpose is payment.employee_status is payment.ted_purpose is None
    assert not payment.is_settled
