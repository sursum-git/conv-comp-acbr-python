from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, Company, ItauPagForGenerator,
    ItauPayrollPayment, ItauSalaryCardPayment, PaymentRemittance, PostalAddress,
)


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("341", "1234", " ", "78901", "5"), "")
    beneficiary = Beneficiary("Jose", "01234567890", BankAccount("341", "4321", " ", "112233", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("150.09"), "folha-1", "000")
    return PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), (payment,))


@pytest.mark.parametrize("wrapper,form", [(ItauPayrollPayment, "01"), (ItauSalaryCardPayment, "60")])
def test_salary_variable_history_activates_batch_and_identifies_each_payment(remittance, wrapper, form):
    first = wrapper(remittance.payments[0], history_code="HP07")
    second = wrapper(replace(remittance.payments[0], reference="folha-2"))
    result = ItauPagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert not result.errors
    _, batch, first_a, second_a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[11:13] == form and batch[32:36] == "1707"
    assert first_a[177:181] == "HP07" and second_a[177:181] == " " * 4
    assert subtotal[17:37] == "000004" + f"{30018:014d}"
    assert trailer[17:29] == "000001000006"


def test_payroll_optional_b_preserves_logical_sequence_and_totals(remittance):
    payment = remittance.payments[0]
    address = PostalAddress("Rua Principal", "12", "Sao Paulo", "01001000", "SP", "Sala 2", "Centro")
    first = ItauPayrollPayment(payment, address=address, email="funcionario@exemplo.com")
    second = ItauPayrollPayment(replace(payment, reference="folha-2", amount=Decimal("0.01")))
    result = ItauPagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert not result.errors
    _, batch, a, b, second_a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[11:13] == "01" and batch[32:36] == " " * 4
    assert [row[8:14] for row in (a, b, second_a)] == ["00001A", "00001B", "00002A"]
    assert a[229] == "0" and b[17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert b[32:62] == "RUA PRINCIPAL".ljust(30) and b[62:67] == "00012"
    assert b[117:127] == "01001000SP" and b[127:227] == "funcionario@exemplo.com".ljust(100)
    assert subtotal[17:37] == "000005" + f"{15010:014d}"
    assert trailer[17:29] == "000001000007"


@pytest.mark.parametrize("changes,field", [
    ({"history_code": "HP15"}, "history_code"),
    ({"email": "funcionario@exemplo.com"}, "address"),
    ({"address": "invalido"}, "address"),
])
def test_payroll_invalid_extras_are_atomic(remittance, changes, field):
    payroll = ItauPayrollPayment(remittance.payments[0], **changes)
    result = ItauPagForGenerator().generate(replace(remittance, payments=(payroll,)))
    assert result.content is None
    assert result.errors[0].field == field
    assert result.errors[0].reference == "folha-1"
