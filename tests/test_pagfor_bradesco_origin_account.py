from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BradescoPagForGenerator, Company, DarjPayment,
    PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123")
    beneficiary = Beneficiary("Joao", "52998224725", BankAccount("237", "12", "3", "456", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "FOLHA-01", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,))


@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
def test_unrepresented_origin_is_rejected_in_supplier_payroll_and_multilots(remittance, field, value):
    generator = BradescoPagForGenerator()
    origin = replace(remittance.company.bank_account, **{field: value})
    invalid = replace(remittance, company=replace(remittance.company, bank_account=origin))
    payment, = invalid.payments
    pix_account = replace(payment.beneficiary.bank_account, account_type="01")
    pix = PixTransferPayment(replace(payment.beneficiary, bank_account=pix_account), payment.payment_date,
                             payment.amount, "PIX-1", "pix@example.com", ispb="00000000")
    darj = DarjPayment(
        "59", "01234567890", "Nome", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "1", "",
    )
    results = (
        generator.generate(invalid),
        generator.generate(replace(invalid, payments=(pix,))),
        generator.generate(replace(invalid, payments=(darj,)), darj_profile="acbr_compatibility"),
        generator.generate_payroll(invalid),
        generator.generate_batches((invalid, invalid)),
        generator.generate_batches((invalid,), payroll_batches=(1,)),
    )
    for result in results:
        assert result.content is None
        assert result.errors[0].field == field


def test_current_origin_type_preserves_file_and_destination_savings(remittance):
    generator = BradescoPagForGenerator()
    destination = replace(remittance.payments[0].beneficiary.bank_account, account_type="03")
    beneficiary = replace(remittance.payments[0].beneficiary, bank_account=destination)
    payment = replace(remittance.payments[0], beneficiary=beneficiary)
    savings = replace(remittance, payments=(payment,))
    for source, generate in ((savings, generator.generate), (remittance, generator.generate_payroll)):
        origin = replace(source.company.bank_account, account_type="01")
        updated = replace(source, company=replace(source.company, bank_account=origin))
        baseline = generate(source)
        assert not baseline.errors
        assert generate(updated).content == baseline.content
