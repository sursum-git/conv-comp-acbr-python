from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import BankAccount, Company, GareSpPayment, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company(
        "Comércio CE", "01234567000189", BankAccount("033", "1234", "5", "318", "9"),
        "00331234000000003984",
    )
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (), False)


@pytest.fixture
def gare_sp():
    return GareSpPayment(
        "ICMS", "1234", "52998224725", "Ana", date(2026, 12, 20), "123456789012", "1234567890123",
        "122026", "1", Decimal("1234.56"), Decimal("7.89"), Decimal("0.42"), date(2026, 12, 15),
        "GARE-01", "NOSSO-GARE",
    )


def generate(remittance):
    return pagfor.SantanderPagForGenerator().generate(remittance)


@pytest.mark.parametrize(("tax_type", "form"), [("ICMS", "22"), ("DR", "23"), ("ITCMD", "24")])
def test_santander_gare_sp_writes_generic_n4_and_acbr_forms(remittance, gare_sp, tax_type, form):
    """Catches an unsupported GARE, wrong local form, or the Bradesco-only juros/multa order."""
    payment = replace(gare_sp, tax_type=tax_type)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == f"03300011C22{form}030 "
    assert n[:17] == "0330001300001N000"
    assert n[17:57] == "GARE-01".ljust(20) + "NOSSO-GARE".ljust(20)
    assert n[57:110] == "ANA".ljust(30) + "15122026" + "000000000124287"
    assert n[110:230] == (
        "1234  " + "02" + "00052998224725" + form + "20122026" + "123456789012" + "1234567890123"
        + "122026" + "0000000000001" + "000000000123456" + "00000000000789" + "00000000000042" + " "
    )
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000124287"
    assert trailer[17:29] == "000001000005"


def test_santander_gare_sp_keeps_physical_sequences_and_financial_total(remittance, gare_sp):
    """Catches N4 entries changing their sequence, batch count, or monetary total."""
    second = replace(
        gare_sp, payer_reference="GARE-02", revenue_amount=Decimal("1.00"), penalty_amount=Decimal("0"),
        interest_amount=Decimal("0"), our_number="",
    )

    result = generate(replace(remittance, payments=(gare_sp, second)))

    assert result.errors == ()
    _, batch, first, last, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2222030 "
    assert [first[8:17], last[8:17]] == ["00001N000", "00002N000"]
    assert last[17:37] == "GARE-02".ljust(20)
    assert subtotal[17:41] == "000004000000000000124387"
    assert trailer[17:29] == "000001000006"


def test_santander_gare_sp_marks_cnpj_with_acbr_n4_indicator(remittance, gare_sp):
    """Catches the CPF/CNPJ indicator being reversed in the generic ACBr N4."""
    cnpj = replace(gare_sp, taxpayer_tax_id="12345678000195")

    result = generate(replace(remittance, payments=(cnpj,)))

    assert result.errors == ()
    n = result.content.decode("ascii").split("\r\n")[2]
    assert n[116:132] == "01" + "12345678000195"


@pytest.mark.parametrize(("changes", "field"), [
    ({"tax_type": "IPVA"}, "tax_type"),
    ({"taxpayer_tax_id": "1234567890"}, "taxpayer_tax_id"),
    ({"reference": "132026"}, "reference"),
    ({"revenue_amount": Decimal("1.001")}, "revenue_amount"),
    ({"receipt_messages": ("comprovante",)}, "receipt_messages"),
])
def test_santander_gare_sp_rejects_fields_without_a_serializable_n4(remittance, gare_sp, changes, field):
    """Catches invalid tax data or a W-message being silently serialized without a Santander contract."""
    invalid = replace(gare_sp, **changes)

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "GARE-01")]


def test_santander_gare_sp_requires_one_tax_type_per_lot(remittance, gare_sp):
    """Catches ICMS and DR sharing a Santander N4 batch with only one form in its header."""
    dr = replace(gare_sp, tax_type="DR", payer_reference="GARE-DR")

    result = generate(replace(remittance, payments=(gare_sp, dr)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "GARE-DR")]


def test_santander_gare_sp_rejects_mixed_payment_batches(remittance, gare_sp):
    """Catches a GARE N4 being emitted in an account batch whose header has another service and form."""
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("Ana", "52998224725", BankAccount("033", "123", "4", "567", "8")),
        date(2026, 12, 15), Decimal("1.00"), "NF-01", "000",
    )

    result = generate(replace(remittance, payments=(gare_sp, account)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "NF-01")]
