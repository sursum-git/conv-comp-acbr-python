from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    CaixaPagForConfig,
    CaixaPagForGenerator,
    Company,
    PaymentRemittance,
)


def payroll_remittance(*, commitment="02", payments=None, test_mode=True, sequence=7):
    company = Company(
        "Serviços Ceará", "01234567000189",
        BankAccount("104", "123", "4", "000300000133", "5"), f"001234{commitment}0098",
    )
    beneficiary = Beneficiary(
        "João", "01234567890", BankAccount("104", "12", "3", "000100000456", "7", account_type="01"),
    )
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "000001", "000")
    return PaymentRemittance(
        company, sequence, datetime(2026, 12, 10, 9, 3, 2), (payment,) if payments is None else payments, test_mode,
    )


def generate(remittance, *, parameter="07", environment="T"):
    return CaixaPagForGenerator(CaixaPagForConfig(parameter, environment)).generate_payroll(remittance)


@pytest.mark.parametrize("commitment", ["02", "06"])
def test_caixa_payroll_writes_salary_profile_a_b_and_controls(commitment):
    result = generate(payroll_remittance(commitment=commitment))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[:8] == "10400000" and header[32:41] == "00123407T"
    assert header[142] == "1" and header[163:171] == "08001600"
    assert batch[:17] == "10400011C3001041 "
    assert batch[17:46] == "201234567000189001234" + commitment + "009807"
    assert a[:17] == "1040001300001A000" and a[17:23] == "000104"
    assert a[73:93] == "000001" + " " * 13 + "1"
    assert a[93:104] == "15122026BRL" and a[104:134] == "0" * 15 + "000000000012345"
    assert a[217:219] == "00"
    assert b[:17] == "1040001300002B   " and b[17:32] == "1" + "01234567890".zfill(14)
    assert b[127:135] == "15122026" and b[135:210] == "0" * 75 and b[210:] == " " * 30
    assert subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


def test_caixa_payroll_keeps_supplier_route_on_commitment_01_only():
    remittance = payroll_remittance()
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate(remittance)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("agreement_code", None)]


@pytest.mark.parametrize(("change", "field"), [
    (lambda payment: replace(payment, clearing_house_code="018"), "clearing_house_code"),
    (lambda payment: replace(payment, transfer_method="TED", clearing_house_code="018"), "transfer_method"),
    (lambda payment: replace(payment, transfer_code="01"), "transfer_code"),
    (lambda payment: replace(payment, ispb="12345678"), "ispb"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="001"),
    )), "bank_code"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type="03"),
    )), "account_type"),
])
def test_caixa_payroll_rejects_non_salary_transfers(change, field):
    payment, = payroll_remittance().payments
    result = generate(payroll_remittance(payments=(change(payment),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "000001")]


@pytest.mark.parametrize("commitment", ["01", "03", "99"])
def test_caixa_payroll_requires_salary_commitment(commitment):
    result = generate(payroll_remittance(commitment=commitment))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("agreement_code", None)]


@pytest.mark.parametrize(("reference", "field"), [("0", "reference"), ("ABC", "reference"), ("0000001", "reference")])
def test_caixa_payroll_requires_positive_six_digit_reference(reference, field):
    payment, = payroll_remittance().payments
    result = generate(payroll_remittance(payments=(replace(payment, reference=reference),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_caixa_payroll_is_atomic_and_requires_consecutive_references():
    first, = payroll_remittance().payments
    second = replace(first, reference="000003", amount=Decimal("1.00"))
    result = generate(payroll_remittance(payments=(first, second)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("reference", "000003")]


def test_caixa_payroll_rejects_late_invalid_employee_without_partial_file():
    first, = payroll_remittance().payments
    invalid = replace(
        first, reference="000002", beneficiary=replace(
            first.beneficiary, bank_account=replace(first.beneficiary.bank_account, bank_code="001"),
        ),
    )
    result = generate(payroll_remittance(payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("bank_code", "000002")]


def test_caixa_payroll_reuses_environment_and_nsa_validation():
    environment = generate(payroll_remittance(), environment="P")
    sequence = generate(payroll_remittance(sequence=0))

    assert [(error.field, error.reference) for error in environment.errors] == [("test_mode", None)]
    assert [(error.field, error.reference) for error in sequence.errors] == [("sequence", None)]
