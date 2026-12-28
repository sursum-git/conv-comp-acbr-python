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
    CaixaPayrollPayment,
    Company,
    PaymentRemittance,
    PostalAddress,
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
    employee = CaixaPayrollPayment(
        payment, PostalAddress("Rua do Empregado", "12", "Fortaleza", "60000000", "CE", "Sala 3", "Centro"),
    )
    return PaymentRemittance(
        company, sequence, datetime(2026, 12, 10, 9, 3, 2), (employee,) if payments is None else payments, test_mode,
    )


def generate(remittance, *, parameter="07", environment="T"):
    return CaixaPagForGenerator(CaixaPagForConfig(parameter, environment)).generate_payroll(remittance)


@pytest.mark.parametrize("commitment", ["02", "06"])
def test_payroll_cancellation_preserves_original_data_and_updates_movement(commitment):
    remittance = payroll_remittance(commitment=commitment)
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    included = generator.generate_payroll(remittance).content.decode("ascii").splitlines()
    cancel = generator.generate_payroll_cancellation(
        replace(remittance, sequence=8), original_agreement_code=remittance.company.agreement_code, last_file_sequence=7,
    )
    assert cancel.errors == ()
    rows = cancel.content.decode("ascii").splitlines()
    assert rows[0][:157] == included[0][:157] and rows[0][157:163] == "000008"
    assert rows[1] == included[1]
    assert rows[2][:14] + "000" + rows[2][17:] == included[2]
    assert rows[2][14:17] == "900"
    assert rows[3:] == included[3:]


def test_payroll_cancellation_accepts_nonconsecutive_selection_and_rejects_duplicate():
    remittance = payroll_remittance(sequence=8)
    employee, = remittance.payments
    third = replace(employee, payment=replace(employee.payment, reference="3"))
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    kwargs = {"original_agreement_code": remittance.company.agreement_code, "last_file_sequence": 7}
    result = generator.generate_payroll_cancellation(replace(remittance, payments=(employee, third)), **kwargs)
    assert result.errors == ()
    duplicate = generator.generate_payroll_cancellation(replace(remittance, payments=(employee, employee)), **kwargs)
    assert duplicate.content is None and duplicate.errors[0].field == "reference"


def test_payroll_cancellation_rejects_wrong_agreement_and_sequence():
    remittance = payroll_remittance(sequence=8)
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    wrong_agreement = generator.generate_payroll_cancellation(
        remittance, original_agreement_code="001234020099", last_file_sequence=7,
    )
    wrong_sequence = generator.generate_payroll_cancellation(
        remittance, original_agreement_code=remittance.company.agreement_code, last_file_sequence=6,
    )
    assert wrong_agreement.content is None and wrong_agreement.errors[0].field == "original_agreement_code"
    assert wrong_sequence.content is None and wrong_sequence.errors[0].field == "sequence"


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
    assert b[32:62] == "RUA DO EMPREGADO".ljust(30) and b[62:67] == "00012"
    assert b[67:82] == "SALA 3".ljust(15) and b[82:97] == "CENTRO".ljust(15)
    assert b[97:117] == "FORTALEZA".ljust(20) and b[117:127] == "60000000CE"
    assert b[127:135] == "15122026" and b[135:210] == "0" * 75 and b[210:] == " " * 30
    assert subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


def test_caixa_payroll_keeps_supplier_route_on_commitment_01_only():
    remittance = payroll_remittance()
    employee, = remittance.payments
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate(replace(remittance, payments=(employee.payment,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("agreement_code", None)]


@pytest.mark.parametrize(("change", "field"), [
    (lambda payment: replace(payment, clearing_house_code="018"), "clearing_house_code"),
    (lambda payment: replace(payment, transfer_method="TED", clearing_house_code="018"), "transfer_method"),
    (lambda payment: replace(payment, transfer_code="01"), "transfer_code"),
    (lambda payment: replace(payment, ispb="12345678"), "ispb"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary,
        bank_account=replace(payment.beneficiary.bank_account, payment_account_number="000100000456"),
    )), "payment_account_number"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="001"),
    )), "bank_code"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type="03"),
    )), "account_type"),
])
def test_caixa_payroll_rejects_non_salary_transfers(change, field):
    employee, = payroll_remittance().payments
    result = generate(payroll_remittance(payments=(replace(employee, payment=change(employee.payment)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "000001")]


@pytest.mark.parametrize("commitment", ["01", "03", "99"])
def test_caixa_payroll_requires_salary_commitment(commitment):
    result = generate(payroll_remittance(commitment=commitment))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("agreement_code", None)]


@pytest.mark.parametrize(("reference", "field"), [("0", "reference"), ("ABC", "reference"), ("0000001", "reference")])
def test_caixa_payroll_requires_positive_six_digit_reference(reference, field):
    employee, = payroll_remittance().payments
    result = generate(payroll_remittance(payments=(replace(employee, payment=replace(employee.payment, reference=reference)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_caixa_payroll_is_atomic_and_requires_consecutive_references():
    first, = payroll_remittance().payments
    second = replace(first, payment=replace(first.payment, reference="000003", amount=Decimal("1.00")))
    result = generate(payroll_remittance(payments=(first, second)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("reference", "000003")]


def test_caixa_payroll_rejects_late_invalid_employee_without_partial_file():
    first, = payroll_remittance().payments
    invalid = replace(
        first, payment=replace(first.payment, reference="000002", beneficiary=replace(
            first.payment.beneficiary, bank_account=replace(first.payment.beneficiary.bank_account, bank_code="001"),
        )),
    )
    result = generate(payroll_remittance(payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("bank_code", "000002")]


@pytest.mark.parametrize(("change", "field"), [
    (lambda employee: employee.payment, "payments"),
    (lambda employee: replace(employee, address=None), "address"),
    (lambda employee: replace(employee, address=replace(employee.address, postal_code="00000000")), "postal_code"),
])
def test_caixa_payroll_requires_employee_wrapper_and_complete_address(change, field):
    employee, = payroll_remittance().payments
    result = generate(payroll_remittance(payments=(change(employee),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "000001")]


def test_caixa_payroll_reuses_environment_and_nsa_validation():
    environment = generate(payroll_remittance(), environment="P")
    sequence = generate(payroll_remittance(sequence=0))

    assert [(error.field, error.reference) for error in environment.errors] == [("test_mode", None)]
    assert [(error.field, error.reference) for error in sequence.errors] == [("sequence", None)]
