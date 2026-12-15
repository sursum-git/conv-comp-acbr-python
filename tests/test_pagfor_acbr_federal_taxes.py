"""Regressões comuns dos perfis tributários herdados pelo ACBr."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import BankAccount, Company, DarfPayment, DarfSimplesPayment, GpsPayment, PaymentRemittance


DAY = date(2026, 12, 15)


def _remittance(bank: str) -> PaymentRemittance:
    account = BankAccount(bank, "1234", "0", "547", "6")
    if bank == "422":
        account = replace(account, account_type="000001")
    company = Company(
        "Comércio Exemplo", "12345678000195", account, "Conv-42",
    )
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (_gps(),))


def _gps() -> GpsPayment:
    return GpsPayment(
        "2100", "NIT_PIS_PASEP", "12345678901", "Comércio Sul", "112026", Decimal("14.30"),
        Decimal("1.70"), Decimal("0.25"), DAY, "GPS-100", "BANCO-100",
    )


def _darf() -> DarfPayment:
    return DarfPayment(
        "0561", "12345678000195", "Comércio Sul", date(2026, 11, 30), "00000000000012345",
        Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), DAY,
        "DARF-100", "BANCO-101",
    )


def _darf_simples() -> DarfSimplesPayment:
    return DarfSimplesPayment(
        "12345678000195", "Comércio Sul", date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
        Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), DAY, "DAS-100", "BANCO-102",
    )


def _assert_tax_records(result, bank: str, file_layout: str, batch_layout: str, form: str, payment, total: int,
                        revenue: str, registration: str, complement: str) -> None:
    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == file_layout
    assert batch[:17] == f"{bank}00011C22{form}{batch_layout} "
    assert detail[:17] == f"{bank}0001300001N000"
    assert detail[17:57] == payment.payer_reference.ljust(20) + payment.our_number.ljust(20)
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:116] == revenue
    assert detail[116:118] == registration
    assert detail[118:230] == complement
    if bank == "269":
        assert subtotal[17:41] == f"000003   {total:015d}"
    else:
        assert subtotal[17:41] == f"000003{total:018d}"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CresolPagForGenerator, "133", "087", "012"),
    (pagfor.SafraPagForGenerator, "422", "103", "000"),
])
def test_acbr_tax_profile_writes_gps_with_its_source_envelope(
    generator, bank, file_layout, batch_layout,
):
    result = generator().generate(_remittance(bank), tax_profile="acbr_compatibility")

    _assert_tax_records(
        result, bank, file_layout, batch_layout, "17", _gps(), 1625, "2100  ", "03",
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45,
    )


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CecredPagForGenerator, "085", "088", "045"),
    (pagfor.UnicredCooperativaPagForGenerator, "136", "103", "042"),
    (pagfor.HsbcPagForGenerator, "269", "020", "020"),
])
@pytest.mark.parametrize(("payment_factory", "form", "total", "revenue", "registration", "complement"), [
    (
        _gps, "17", 1625, "2100  ", "03",
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45,
    ),
    (
        _darf, "16", 2050, "0561  ", "01",
        "12345678000195" + "16" + "30112026" + "00000000000012345" + "000000000002000"
        + "000000000000030" + "000000000000020" + "12122026" + " " * 18,
    ),
    (
        _darf_simples, "18", 60200, "6106  ", "01",
        "12345678000195" + "18" + "30112026" + "000000001000000" + "0000600" + "000000000060000"
        + "000000000000120" + "000000000000080" + " " * 21,
    ),
])
def test_acbr_tax_profile_writes_all_guides_in_the_source_envelopes(
    generator, bank, file_layout, batch_layout, payment_factory, form, total, revenue, registration, complement,
):
    payment = payment_factory()
    result = generator().generate(
        replace(_remittance(bank), payments=(payment,)), tax_profile="acbr_compatibility",
    )

    _assert_tax_records(
        result, bank, file_layout, batch_layout, form, payment, total, revenue, registration, complement,
    )
