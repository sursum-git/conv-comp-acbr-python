from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, BradescoPagForGenerator, Company, DarjPayment, PaymentRemittance, PixTransferPayment


@pytest.fixture
def remittance():
    company = Company("Empresa", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123")
    employee = AccountPayment(Beneficiary("Joao", "52998224725", BankAccount("237", "12", "3", "456", "X")),
                              date(2026, 12, 15), Decimal("25.13"), "FOLHA-01", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (employee,))


def test_one_payroll_lot_matches_existing_generator(remittance):
    generator = BradescoPagForGenerator()
    result = generator.generate_batches((remittance,), payroll_batches=(1,))
    assert result.errors == ()
    assert result.content == generator.generate_payroll(remittance).content


def test_supplier_and_payroll_lots_keep_details_and_totals(remittance):
    generator = BradescoPagForGenerator()
    supplier = replace(remittance, payments=(replace(remittance.payments[0], reference="NF-01"),))
    result = generator.generate_batches((supplier, remittance), payroll_batches=(2,))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert [line[9:13] for line in lines if line[7] == "1"] == ["2001", "3001"]
    assert [line[3:7] for line in lines if line[7] == "3"] == ["0001", "0001", "0002", "0002"]
    assert lines[-1][17:29] == "000002000010"
    assert [line[17:41] for line in lines if line[7] == "5"] == ["000004000000000000002513"] * 2


def test_payroll_and_acbr_darj_preserve_each_lot(remittance):
    generator = BradescoPagForGenerator()
    payment = DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 10), "DARJ-01", "",
    )
    darj = replace(remittance, payments=(payment,))
    payroll_result = generator.generate_payroll(remittance)
    darj_result = generator.generate(darj, darj_profile="acbr_compatibility")
    result = generator.generate_batches((remittance, darj), payroll_batches=(1,), darj_profile="acbr_compatibility")

    assert payroll_result.errors == darj_result.errors == result.errors == ()
    payroll_rows = payroll_result.content.decode("ascii").splitlines()
    darj_rows = darj_result.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    renumbered_darj = [row[:3] + "0002" + row[7:] for row in darj_rows[1:-1]]
    assert rows[1:-1] == payroll_rows[1:-1] + renumbered_darj
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"


def test_payroll_rejects_divergent_file_context(remittance):
    other = replace(remittance, sequence=remittance.sequence + 1)
    result = BradescoPagForGenerator().generate_batches((remittance, other), payroll_batches=(2,))
    assert result.content is None
    assert result.errors[0].field == "sequence"


@pytest.mark.parametrize("indices", [None, [1], (0,), (2,), (True,), (1, 1)])
def test_invalid_payroll_lot_selection_is_atomic(remittance, indices):
    result = BradescoPagForGenerator().generate_batches((remittance,), payroll_batches=indices)
    assert result.content is None
    assert result.errors[0].field == "payroll_batches"


def test_payroll_does_not_accept_dda_or_pix_file(remittance):
    generator = BradescoPagForGenerator()
    assert generator.generate_batches((remittance,), payroll_batches=(1,), dda=True).errors
    beneficiary = Beneficiary("Jose", "01234567890", BankAccount("001", "34", "X", "765", "2", account_type="01"))
    pix = PixTransferPayment(beneficiary, date(2026, 12, 15), Decimal("1"), "PIX-01", "chave@example.com", ispb="00000000")
    pix_remittance = replace(remittance, payments=(pix,))
    assert generator.generate(pix_remittance).errors == ()
    result = generator.generate_batches((remittance, pix_remittance), payroll_batches=(1,))
    assert result.content is None
    assert result.errors
