from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount,
    BBAccountScheduleCancellation, BBRetentionPayment, BBTedPayment, Beneficiary,
    Cnab240Retention, Company, PagForGenerator, PaymentRemittance, PostalAddress,
    SantanderPagForGenerator,
)


@pytest.fixture
def remittance():
    company = Company("Empresa", "12345678000195", BankAccount("001", "1234", "5", "12345", "6"), "1234")
    beneficiary = Beneficiary("Fornecedor", "12345678901", BankAccount("237", "1234", "5", "23456", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("12.34"), "TED-001", "018", "TED", "00010")
    return PaymentRemittance(company, 1, datetime(2026, 12, 10, 10), (payment,))


@pytest.mark.parametrize("form", ["41", "43"])
@pytest.mark.parametrize("cancel", [False, True])
def test_ted_explicit_form_and_cancellation(remittance, form, cancel):
    payment = remittance.payments[0]
    if form == "43":
        payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=remittance.company.tax_id))
    wrapped = BBTedPayment(payment, form)
    entry = BBAccountScheduleCancellation(wrapped) if cancel else wrapped
    result = PagForGenerator().generate(replace(remittance, payments=(entry,)))
    assert not result.errors, result.errors
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "003"
    assert detail[13:20] == ("A999018" if cancel else "A000018")
    assert detail[119:134] == "000000000001234"
    assert subtotal[17:41] == "000003000000000000001234" and trailer[17:29] == "000001000005"


def test_default_03_and_reject_wrong_form_or_owner(remittance):
    generator = PagForGenerator()
    payment = remittance.payments[0]
    default = generator.generate(remittance)
    assert not default.errors
    assert default.content.decode("ascii").splitlines()[1][11:13] == "03"
    for wrapped in (BBTedPayment(payment, "43"), BBTedPayment(payment, "03"),
                    BBTedPayment(replace(payment, clearing_house_code="988", ispb="12345678"), "41")):
        result = generator.generate(replace(remittance, payments=(wrapped,)))
        assert result.errors and result.content is None


def test_b_and_multibatch_preserve_form(remittance):
    payment = replace(remittance.payments[0], bb_conventional_b=True)
    wrapped = BBTedPayment(payment, "41")
    remit = replace(remittance, payments=(wrapped,))
    result = PagForGenerator().generate_batches((remit, remit))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[11:13] for row in rows if row[7] == "1"] == ["41", "41"]
    assert [row[13] for row in rows if row[7] == "3"] == ["A", "B", "A", "B"]


def test_rich_b_retention_and_other_bank_rejection(remittance):
    payment = remittance.payments[0]
    rich = AcbrSupplierSegmentB(payment.beneficiary.tax_id, PostalAddress("Rua", "10", "Cidade", "12345000", "SP"))
    wrapped = BBRetentionPayment(AcbrSupplierSegmentBPayment(BBTedPayment(payment, "41"), (rich,)),
                                 (Cnab240Retention(income_tax=Decimal("1.00")),))
    result = PagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:13] == "41"
    assert [row[13] for row in rows if row[7] == "3"] == ["A", "B", "C"]
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, bank_code="033"),
                      agreement_code="00331234000000003984")
    other = SantanderPagForGenerator().generate(replace(remittance, company=company, payments=(BBTedPayment(payment, "41"),)))
    assert other.errors and other.content is None
