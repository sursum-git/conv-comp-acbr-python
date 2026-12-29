from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, CaixaPagForConfig, CaixaPagForGenerator,
    CaixaPayrollPayment, Company, DarjPayment, PaymentRemittance, PostalAddress,
)


@pytest.fixture
def setup_remittances():
    account = BankAccount("104", "123", "4", "000300000133", "5")
    company = Company("Empresa", "01234567000189", account, "001234010098")
    beneficiary = Beneficiary("Empregado", "01234567890", BankAccount("104", "12", "3", "000100000456", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "1", "000")
    remittance = PaymentRemittance(company, 8, datetime(2026, 12, 10, 9, 3, 2), (payment,), True)
    employee = CaixaPayrollPayment(payment, PostalAddress("Rua", "12", "Fortaleza", "60000000", "CE", "Sala", "Centro"))
    payroll = replace(remittance, company=replace(company, agreement_code="001234020098"), payments=(employee,))
    return remittance, payroll


@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
def test_unrepresented_company_account_is_rejected_in_all_header_paths(setup_remittances, field, value):
    remittance, payroll = setup_remittances
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))

    def invalid(remittance):
        company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, **{field: value}))
        return replace(remittance, company=company)

    account = invalid(remittance)
    payroll = invalid(payroll)
    darj = DarjPayment(
        "59", "01234567890", "Nome", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "1", "",
    )
    options = {"original_agreement_code": remittance.company.agreement_code, "last_file_sequence": 7}
    results = (
        generator.generate(account),
        generator.generate(replace(account, payments=(darj,)), darj_profile="acbr_compatibility"),
        generator.generate_payroll(payroll),
        generator.generate_account_cancellation(account, **options),
        generator.generate_batches((account, account)),
        generator.generate_cancellation_batches((account,), operations=("account",), **options),
    )
    for result in results:
        assert result.content is None
        assert result.errors[0].field == field


def test_explicit_current_type_preserves_header_bytes(setup_remittances):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    for remittance, generate in zip(setup_remittances, (generator.generate, generator.generate_payroll)):
        updated = replace(remittance, company=replace(remittance.company, bank_account=replace(
            remittance.company.bank_account, account_type="01",
        )))
        baseline = generate(remittance)
        assert not baseline.errors
        assert generate(updated).content == baseline.content
