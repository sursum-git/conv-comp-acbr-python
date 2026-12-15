"""Regressões comuns dos perfis tributários herdados pelo ACBr."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import BankAccount, Company, GpsPayment, PaymentRemittance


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


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CresolPagForGenerator, "133", "087", "012"),
    (pagfor.SafraPagForGenerator, "422", "103", "000"),
])
def test_acbr_tax_profile_writes_gps_with_its_source_envelope(
    generator, bank, file_layout, batch_layout,
):
    result = generator().generate(_remittance(bank), tax_profile="acbr_compatibility")

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == file_layout
    assert batch[:17] == f"{bank}00011C2217{batch_layout} "
    assert detail[:17] == f"{bank}0001300001N000"
    assert detail[17:57] == "GPS-100".ljust(20) + "BANCO-100".ljust(20)
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + "000000000001625"
    assert detail[110:116] == "2100  "
    assert detail[116:118] == "03"
    assert detail[118:230] == (
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430"
        + "000000000000170" + "000000000000025" + " " * 45
    )
    assert subtotal[17:41] == "000003000000000000001625"
    assert trailer[17:29] == "000001000005"
