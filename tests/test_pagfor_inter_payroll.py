from dataclasses import replace
from datetime import date
from decimal import Decimal

from pagfor import (AccountPayment, BankAccount, Beneficiary, InterPagForGenerator, InterPayrollPayment,
                    PostalAddress, parse_inter_payroll_return, parse_inter_return)
from test_pagfor_inter import PIX, pix_remittance


def payroll():
    account = BankAccount("077", "1", "9", "12345", "X")
    beneficiary = Beneficiary("Funcionario", "01234567890", account)
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("50.25"), "FOLHA-1", "000")
    return InterPayrollPayment(payment, date(2026, 12, 16), PostalAddress("Rua", "10A", "Cidade", "12345678", "SP"))


def test_payroll_positions_preserve_credit_date_and_alphanumeric_digits():
    generator = InterPagForGenerator()
    remittance = pix_remittance(payroll())
    origin = replace(remittance.company.bank_account, account_digit="X")
    remittance = replace(remittance, company=replace(remittance.company, bank_account=origin, agreement_code="FOLHA123"))
    result = generator.generate_payroll(remittance)
    assert not result.errors
    header, batch, a, b, subtotal, end = result.content.decode("ascii").splitlines()
    assert header[70] == batch[70] == "X" and batch[7:16] == "1C3001046"
    assert header[32:52] == "FOLHA123".ljust(20) and batch[32:52] == " " * 20
    assert a[20:43] == "077000019000000012345X "
    assert a[93:101] == "15122026" and a[154:162] == "16122026"
    assert a[162:219] == " " * 57 and a[219:224] == "00004"
    assert b[13:32] == "B   1" + "00001234567890" and b[232:240] == "00416968"
    assert subtotal[17:41] == "000004" + "000000000000005025"
    assert end[17:29] == "000001000006" and all(len(row) == 240 for row in (header, batch, a, b, subtotal, end))


def test_payroll_mixed_with_pix_and_input_not_discarded():
    generator = InterPagForGenerator()
    result = generator.generate_batches((pix_remittance(payroll()), pix_remittance(PIX)), layout="current_107")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[7:16] for row in rows if row[7] == "1"] == ["1C3001046", "1C2045046"]
    invalid = replace(payroll(), payment=replace(payroll().payment, transfer_code="00010"))
    assert generator.generate_payroll(pix_remittance(invalid)).errors[0].field == "transfer_code"
    invalid_agreement = replace(pix_remittance(payroll()), company=replace(pix_remittance(payroll()).company, agreement_code="X" * 21))
    assert generator.generate_payroll(invalid_agreement).errors[0].field == "agreement_code"
    invalid_agreement = replace(invalid_agreement, company=replace(invalid_agreement.company, agreement_code=" ?"))
    assert generator.generate_payroll(invalid_agreement).errors[0].field == "agreement_code"
    invalid = replace(payroll(), credit_date=date(2026, 12, 19))
    assert generator.generate_payroll(pix_remittance(invalid)).errors[0].field == "payment_date"


def test_payroll_return_a_only_is_available_for_manual_review():
    result = InterPagForGenerator().generate_payroll(pix_remittance(payroll()))
    header, batch, a, _, subtotal, end = result.content.decode("ascii").splitlines()
    header = header[:142] + "2" + header[143:]
    a = a[:162] + "000000000005025" + a[177:230] + "00" + " " * 8
    subtotal = subtotal[:17] + "000003" + subtotal[23:]
    end = end[:23] + "000005" + end[29:]
    content = ("\r\n".join((header, batch, a, subtotal, end)) + "\r\n").encode("ascii")
    item = parse_inter_payroll_return(content, production=True).batches[0].payments[0]
    mixed = parse_inter_return(content, production=True)
    assert item.effective_amount == Decimal("50.25") and item.occurrences == ("00",) and not item.is_settled
    assert mixed.batch_types == ("payroll",) and not mixed.batches[0].payments[0].is_settled


def test_mixed_return_preserves_payroll_and_pix_order_without_settlement():
    generated = InterPagForGenerator().generate_batches((pix_remittance(payroll()), pix_remittance(PIX)), layout="current_107")
    assert not generated.errors
    rows = generated.content.decode("ascii").splitlines()
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    del rows[3]  # No retorno de folha a ficha v2.1 contém somente A.
    rows[3] = rows[3][:17] + "000003" + rows[3][23:]
    rows[-1] = rows[-1][:23] + f"{len(rows):06d}" + rows[-1][29:]
    content = ("\r\n".join(rows) + "\r\n").encode("ascii")
    mixed = parse_inter_return(content, production=True)
    assert mixed.batch_types == ("payroll", "account")
    assert all(not payment.is_settled for batch in mixed.batches for payment in batch.payments)
