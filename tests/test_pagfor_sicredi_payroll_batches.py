from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, SicrediPagForGenerator


@pytest.fixture
def remittance():
    company = Company("Comercio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42")
    beneficiary = Beneficiary("Jose", "01234567890", BankAccount("748", "4321", "5", "123", "8", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "EMP001", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def test_single_payroll_batch_matches_existing_api(remittance):
    generator = SicrediPagForGenerator()
    assert generator.generate_payroll_batches((remittance,)).content == generator.generate_payroll(remittance).content
    assert generator.generate_payroll_batches((remittance,), operations=("cancel",)).content == generator.generate_payroll_cancellation(remittance).content


@pytest.mark.parametrize(("operation", "movement"), [("include", "A000"), ("cancel", "A999")])
def test_payroll_batches_same_operation_and_update_trailers(remittance, operation, movement):
    second = replace(remittance, payments=(replace(remittance.payments[0], reference="EMP002", amount=Decimal("25.00")),))
    result = SicrediPagForGenerator().generate_payroll_batches((remittance, second), operations=(operation, operation))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 10
    assert [rows[i][3:8] for i in (1, 2, 3, 4, 5, 6, 7, 8)] == ["00011", "00013", "00013", "00015", "00021", "00023", "00023", "00025"]
    assert rows[2][13:17] == movement and rows[6][13:17] == movement
    assert rows[4][17:41] == "000004000000000000001995"
    assert rows[8][17:41] == "000004000000000000002500"
    assert rows[9][17:29] == "000002000010"


def test_payroll_batches_reject_mixed_include_and_cancel(remittance):
    second = replace(remittance, payments=(replace(remittance.payments[0], reference="EMP002"),))
    result = SicrediPagForGenerator().generate_payroll_batches((remittance, second), operations=("include", "cancel"))
    assert result.content is None and result.errors[0].field == "operations"


def test_duplicate_reference_and_invalid_later_batch_are_atomic(remittance):
    generator = SicrediPagForGenerator()
    result = generator.generate_payroll_batches((remittance, remittance))
    assert result.errors and result.content is None
    assert result.errors[0].field == "reference"
    invalid = replace(remittance, payments=(replace(remittance.payments[0], reference="EMP002", clearing_house_code="018"),))
    result = generator.generate_payroll_batches((remittance, invalid))
    assert result.errors and result.content is None


def test_payroll_batch_limits_and_context(remittance):
    generator = SicrediPagForGenerator()
    assert generator.generate_payroll_batches((remittance,) * 71).errors[0].field == "remittances"
    assert generator.generate_payroll_batches((remittance,), operations=("invalid",)).errors[0].field == "operations"
    assert generator.generate_payroll_batches((remittance, replace(remittance, sequence=79))).errors
    too_many = replace(remittance, payments=remittance.payments * 10001)
    assert generator.generate_payroll_batches((too_many,)).errors[0].field == "payments"


def test_file_physical_limit_checked_before_serialization(remittance):
    repeated = replace(remittance, payments=remittance.payments * 10000)
    result = SicrediPagForGenerator().generate_payroll_batches((repeated,) * 50)
    assert result.errors and result.errors[0].field == "remittances" and result.content is None
