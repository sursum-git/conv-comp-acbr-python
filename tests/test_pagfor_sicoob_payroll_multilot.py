from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, DarjPayment, PaymentRemittance, SicoobPagForGenerator


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("756", "1234", "5", "318", "9"), "3984")
    beneficiary = Beneficiary("Joao", "01234567890", BankAccount("756", "123", "4", "4567", "8", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "EMP-1", "000")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def test_mixed_supplier_and_payroll_lots_preserve_unitary_details(remittance):
    generator = SicoobPagForGenerator()
    supplier = replace(remittance, payments=(replace(remittance.payments[0], reference="NF-1"),))
    payroll = replace(remittance, payments=(replace(remittance.payments[0], reference="FOLHA-1"),))
    result = generator.generate_batches((supplier, payroll), payroll_names={2: "Folha dezembro"})
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    expected_supplier = generator.generate(supplier).content.decode("ascii").splitlines()
    expected_payroll = generator.generate_payroll(payroll, payroll_name="Folha dezembro").content.decode("ascii").splitlines()
    assert rows[1:5] == expected_supplier[1:-1]
    assert rows[5:9] == [row[:3] + "0002" + row[7:] for row in expected_payroll[1:-1]]
    assert rows[-1][17:29] == "000002000010"
    assert generator.generate_batches((payroll,), payroll_names={1: "Folha dezembro"}).content == (
        generator.generate_payroll(payroll, payroll_name="Folha dezembro").content
    )


@pytest.mark.parametrize("names", [{0: "Folha"}, {2: "Folha"}, {True: "Folha"}, ["Folha"], {1: ""}])
def test_invalid_payroll_specification_fails_without_content(remittance, names):
    result = SicoobPagForGenerator().generate_batches((remittance,), payroll_names=names)
    assert result.content is None
    assert result.errors


def test_invalid_later_payroll_is_atomic(remittance):
    invalid = replace(remittance.payments[0], transfer_method="TED")
    result = SicoobPagForGenerator().generate_batches(
        (remittance, replace(remittance, payments=(invalid,))), payroll_names={2: "Folha"},
    )
    assert result.content is None
    assert result.errors


def test_payroll_and_darj_keep_their_individual_profiles(remittance):
    guide = DarjPayment(
        "59", "01234567890", "Jose", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 10), "", "",
    )
    darj = replace(remittance, payments=(guide,))
    result = SicoobPagForGenerator().generate_batches(
        (remittance, darj), payroll_names={1: "Folha"}, darj_profile="acbr_compatibility",
    )
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "3001045"
    assert rows[5][9:16] == "2221012"
    assert rows[-2][41:] == " " * 199


def test_supplier_payroll_and_darj_share_file_without_changing_profiles(remittance):
    guide = DarjPayment(
        "59", "01234567890", "Jose", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 10), "", "",
    )
    darj = replace(remittance, payments=(guide,))
    generator = SicoobPagForGenerator()
    result = generator.generate_batches(
        (remittance, remittance, darj), payroll_names={2: "Folha"}, darj_profile="acbr_compatibility",
    )
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    headers = [row[9:16] for row in rows if row[7] == "1"]
    assert headers == ["2001045", "3001045", "2221012"]
    assert rows[-2][41:] == " " * 199
    assert rows[-1][17:23] == "000003"
