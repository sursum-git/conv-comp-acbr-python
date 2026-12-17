from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    BankAccount,
    Company,
    DarfPayment,
    DarfSimplesPayment,
    GpsPayment,
    PaymentRemittance,
    SicrediPagForGenerator,
)


COMPANY = Company(
    "Comércio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42",
)


def generate(payment):
    return SicrediPagForGenerator().generate(
        PaymentRemittance(COMPANY, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,)),
        concession_layout="current_089_012",
    )


@pytest.mark.parametrize(("payment", "form", "total", "complement"), [
    (
        GpsPayment(
            "2100", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("12.34"), Decimal("0"),
            Decimal("0"), date(2026, 12, 15), "gps-1", "",
        ),
        "17",
        1234,
        "01" + "12345678000195" + "17" + "112026" + "000000000001234" + "0" * 30 + " " * 45,
    ),
    (
        DarfPayment(
            "0561", "12345678000195", "Empresa", date(2026, 11, 30), "23", Decimal("10"),
            Decimal("2.10"), Decimal("0.33"), date(2026, 12, 18), date(2026, 12, 15), "darf-1", "",
        ),
        "16",
        1243,
        "01" + "12345678000195" + "16" + "30112026" + "0" * 15 + "23"
        + "000000000001000" + "000000000000210" + "000000000000033" + "18122026" + " " * 18,
    ),
    (
        DarfSimplesPayment(
            "12345678000195", "Empresa", date(2026, 11, 30), Decimal("845.76"), Decimal("2.58"),
            Decimal("10"), Decimal("2.10"), Decimal("0.33"), date(2026, 12, 15), "simples-1", "",
        ),
        "18",
        1243,
        "01" + "12345678000195" + "18" + "30112026" + "000000000084576" + "0000258"
        + "000000000001000" + "000000000000210" + "000000000000033" + " " * 21,
    ),
])
def test_sicredi_current_tax_profile_writes_documented_n_forms(payment, form, total, complement):
    """Catches the documented current N profile falling back to 082/042 or a wrong tax form."""
    result = generate(payment)

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[32:52] == batch[32:52] == "0a42" + " " * 16
    assert header[163:171] == "08901600"
    assert batch[:17] == f"74800011C22{form}012 "
    assert batch[220:224] == "  01"
    assert n == (
        "7480001300001N000" + payment.payer_reference.ljust(20) + " " * 20 + "EMPRESA".ljust(30)
        + "15122026" + f"{total:015d}" + ("6106  " if form == "18" else payment.revenue_code.zfill(4) + "  ")
        + complement + " " * 10
    )
    assert subtotal == "74800015" + " " * 9 + f"000003{total:018d}" + "0" * 18 + " " * 181
    assert trailer == "74899999" + " " * 9 + "000001000005" + "0" * 6 + " " * 205


def test_sicredi_current_tax_profile_rejects_a_mixed_lot():
    """Catches a current C/22 N header being shared by two incompatible tax forms."""
    gps = GpsPayment(
        "2100", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("1"), Decimal("0"),
        Decimal("0"), date(2026, 12, 15), "gps-1", "",
    )
    darf = DarfPayment(
        "0561", "12345678000195", "Empresa", date(2026, 11, 30), "23", Decimal("1"), Decimal("0"),
        Decimal("0"), date(2026, 12, 18), date(2026, 12, 15), "darf-1", "",
    )
    remittance = PaymentRemittance(COMPANY, 78, datetime(2026, 12, 10, 9, 5, 3), (gps, darf))

    result = SicrediPagForGenerator().generate(remittance, concession_layout="current_089_012")

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "darf-1")]


@pytest.mark.parametrize(("payment", "field"), [
    (
        GpsPayment(
            "0000", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("1"), Decimal("0"),
            Decimal("0"), date(2026, 12, 15), "gps-1", "",
        ),
        "revenue_code",
    ),
    (
        DarfPayment(
            "0000", "12345678000195", "Empresa", date(2026, 11, 30), "23", Decimal("1"), Decimal("0"),
            Decimal("0"), date(2026, 12, 18), date(2026, 12, 15), "darf-zero", "",
        ),
        "revenue_code",
    ),
    (
        DarfPayment(
            "6106", "12345678000195", "Empresa", date(2026, 11, 30), "23", Decimal("1"), Decimal("0"),
            Decimal("0"), date(2026, 12, 18), date(2026, 12, 15), "darf-simples", "",
        ),
        "revenue_code",
    ),
    (
        DarfSimplesPayment(
            "12345678000195", "Empresa", date(2026, 11, 30), Decimal("1"), Decimal("1"), Decimal("1"),
            Decimal("0"), Decimal("0"), date(2026, 12, 15), "simples-1", "", date(2026, 12, 18),
        ),
        "due_date",
    ),
])
def test_sicredi_current_tax_profile_rejects_fields_without_documented_n_positions(payment, field):
    """Catches values that the current N1--N3 layout would silently discard or misclassify."""
    result = generate(payment)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, payment.payer_reference)]
