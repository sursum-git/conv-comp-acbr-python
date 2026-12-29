from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, BBAccountScheduleCancellation, Beneficiary, Company, IdentifiedParty, PagForGenerator,
    PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("001", "123", "X", "45678", "9"), "23456")
    beneficiary = Beneficiary("Joao", "01234567890", BankAccount("001", "12", "3", "456", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 8), Decimal("123.45"), "FOLHA-1", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 5, 9, 3, 2), (payment,))


@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
def test_unrepresented_origin_is_rejected_in_supplier_payroll_and_multilots(remittance, field, value):
    generator = PagForGenerator()
    origin = replace(remittance.company.bank_account, **{field: value})
    invalid = replace(remittance, company=replace(remittance.company, bank_account=origin))
    pix = PixTransferPayment(IdentifiedParty("Favorecido", "12345678901"), date(2026, 12, 8),
                             Decimal("1"), "PIX-1", "pix@example.com")
    results = (
        generator.generate(invalid),
        generator.generate(replace(invalid, payments=(pix,))),
        generator.generate_payroll(invalid),
        generator.generate_payroll_cancellation(replace(invalid, payments=(BBAccountScheduleCancellation(invalid.payments[0]),))),
        generator.generate_batches((invalid, invalid)),
        generator.generate_batches((invalid,), payroll_batches=(1,)),
    )
    for result in results:
        assert result.content is None
        assert result.errors[0].field == field


def test_current_origin_type_preserves_file_and_destination_savings(remittance):
    generator = PagForGenerator()
    destination = replace(remittance.payments[0].beneficiary.bank_account, account_type="03")
    beneficiary = replace(remittance.payments[0].beneficiary, bank_account=destination)
    savings = replace(remittance, payments=(replace(remittance.payments[0], beneficiary=beneficiary),))
    origin = replace(savings.company.bank_account, account_type="01")
    updated = replace(savings, company=replace(savings.company, bank_account=origin))
    for generate in (generator.generate, generator.generate_payroll):
        baseline = generate(savings)
        assert not baseline.errors
        assert generate(updated).content == baseline.content
