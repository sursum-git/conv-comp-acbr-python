from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, CaixaPagForConfig, CaixaPagForGenerator, Company, GareSpPayment,
    PaymentRemittance,
)


@pytest.fixture
def remittance():
    company = Company(
        "Serviços Ceará", "01234567000189",
        BankAccount("104", "123", "4", "000300000133", "5"), "001234010098",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (), True)


@pytest.fixture
def gare_sp():
    return GareSpPayment(
        "ICMS", "1234", "52998224725", "Ana", date(2026, 12, 20), "123456789012", "1234567890123",
        "122026", "1", Decimal("1234.56"), Decimal("7.89"), Decimal("0.42"), date(2026, 12, 15),
        "28", "NOSSO-GARE",
    )


def generate(remittance):
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate(remittance)


@pytest.mark.parametrize(("tax_type", "form"), [("ICMS", "22"), ("DR", "23"), ("ITCMD", "24")])
def test_caixa_gare_sp_writes_generic_n4_and_acbr_forms(remittance, gare_sp, tax_type, form):
    """Catches an unsupported GARE, wrong local form, or swapped multa/juros values."""
    payment = replace(gare_sp, tax_type=tax_type)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "08001600"
    assert batch[:17] == f"10400011C22{form}041 "
    assert n[:17] == "1040001300001N000"
    assert n[17:57] == "28".ljust(20) + "NOSSO-GARE".ljust(20)
    assert n[57:110] == "ANA".ljust(30) + "15122026" + "000000000124287"
    assert n[110:230] == (
        "1234  " + "02" + "00052998224725" + form + "20122026" + "123456789012" + "1234567890123"
        + "122026" + "0000000000001" + "000000000123456" + "00000000000789" + "00000000000042" + " "
    )
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000124287"
    assert trailer[17:29] == "000001000005"


def test_caixa_gare_sp_marks_cnpj_with_acbr_n4_indicator(remittance, gare_sp):
    cnpj = replace(gare_sp, taxpayer_tax_id="12345678000195")

    result = generate(replace(remittance, payments=(cnpj,)))

    assert result.errors == ()
    n = result.content.decode("ascii").split("\r\n")[2]
    assert n[116:132] == "01" + "12345678000195"


def test_caixa_gare_sp_keeps_consecutive_references_sequences_and_totals(remittance, gare_sp):
    """Catches N4 changing the Caixa document sequence, physical sequence, or total."""
    second = replace(
        gare_sp, payer_reference="29", revenue_amount=Decimal("1.00"), penalty_amount=Decimal("0"),
        interest_amount=Decimal("0"), our_number="",
    )

    result = generate(replace(remittance, payments=(gare_sp, second)))

    assert result.errors == ()
    _, batch, first, last, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "10400011C2222041 "
    assert [first[8:17], last[8:17]] == ["00001N000", "00002N000"]
    assert last[17:57] == "29".ljust(20) + " " * 20
    assert subtotal[17:41] == "000004000000000000124387"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize(("changes", "field"), [
    ({"tax_type": "IPVA"}, "tax_type"),
    ({"taxpayer_tax_id": "1234567890"}, "taxpayer_tax_id"),
    ({"reference": "132026"}, "reference"),
    ({"revenue_amount": Decimal("1.001")}, "revenue_amount"),
    ({"receipt_messages": ("comprovante",)}, "receipt_messages"),
    ({"payer_reference": "GARE-29"}, "payer_reference"),
    ({"payer_reference": "0"}, "payer_reference"),
    ({"our_number": "N" * 21}, "our_number"),
])
def test_caixa_gare_sp_rejects_fields_without_a_serializable_n4(remittance, gare_sp, changes, field):
    invalid = replace(gare_sp, **changes)

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_caixa_gare_sp_requires_one_tax_type_per_lot(remittance, gare_sp):
    dr = replace(gare_sp, tax_type="DR", payer_reference="29")

    result = generate(replace(remittance, payments=(gare_sp, dr)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "29")]


def test_caixa_gare_sp_rejects_mixed_payment_batches(remittance, gare_sp):
    other = AccountPayment(
        Beneficiary("Ana", "52998224725", BankAccount("104", "12", "3", "000100000456", "7")),
        date(2026, 12, 15), Decimal("1.00"), "29", "000",
    )

    result = generate(replace(remittance, payments=(gare_sp, other)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "29")]


@pytest.mark.parametrize(("tax_type", "form"), [("ICMS", "22"), ("DR", "23"), ("ITCMD", "24")])
def test_caixa_tax_cancellation_preserves_gare_sp(remittance, gare_sp, tax_type, form):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    remittance = replace(remittance, payments=(replace(gare_sp, tax_type=tax_type, our_number=""),))
    inclusion = generator.generate(remittance)
    result = generator.generate_tax_cancellation(
        remittance, original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert not inclusion.errors and not result.errors
    original, cancelled = inclusion.content.splitlines(), result.content.splitlines()
    assert cancelled[1][9:16] == f"22{form}041".encode()
    assert cancelled[2][:14] + b"000" + cancelled[2][17:] == original[2]
    assert cancelled[3][23:41] == b"0" * 18


def test_caixa_tax_cancellation_rejects_duplicate_or_mixed_gare_atomically(remittance, gare_sp):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    gare_sp = replace(gare_sp, our_number="")
    for second in (gare_sp, replace(gare_sp, tax_type="DR", payer_reference="29")):
        result = generator.generate_tax_cancellation(
            replace(remittance, payments=(gare_sp, second)),
            original_agreement_code="001234010098", last_file_sequence=6,
        )
        assert result.content is None and result.errors


def test_caixa_tax_cancellation_requires_blank_bank_reference(remittance, gare_sp):
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_tax_cancellation(
        replace(remittance, payments=(gare_sp,)),
        original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("our_number", "28")]
