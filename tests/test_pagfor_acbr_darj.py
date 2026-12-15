from datetime import date
from decimal import Decimal as D

import pytest

from pagfor import DarfPayment, DarjPayment
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_darj import _acbr_darj_batch_details, _require_acbr_darj_payments


DAY = date(2026, 12, 10)
DARJ = DarjPayment(
    "59", "01234567890", "José", "12345678", "ABC123", D("10.75"), D("0.22"), D("1.03"), D("0.34"),
    date(2026, 12, 20), "3", DAY, "", "",
)


def test_acbr_darj_shared_details_use_generic_n8_with_blank_references():
    details, form, total = _acbr_darj_batch_details(
        (DARJ,), "033", mixed_message="DARJ exige lote exclusivo.",
    )

    detail, = details
    assert form == "21"
    assert total == 1234
    assert len(detail) == 240
    assert detail[:17] == "0330001300001N000"
    assert detail[17:57] == " " * 40
    assert detail[57:87] == "JOSE".ljust(30)
    assert detail[87:110] == "10122026" + "000000000001234"
    assert detail[110:116] == "0059  "
    assert detail[116:132] == "02" + "01234567890".zfill(14)
    assert detail[132:156] == "12345678" + "0000000000ABC123"
    assert detail[156:216] == (
        "000000000001075" + "000000000000022" + "000000000000103" + "000000000000034"
    )
    assert detail[216:240] == "20122026" + "000003" + " " * 10


def test_acbr_darj_shared_guard_rejects_mixed_batch_with_late_reference():
    other = DarfPayment(
        "561", "01234567890", "José", date(2026, 11, 30), "23", D("10"), D("0"), D("0"),
        date(2026, 12, 18), DAY, "DARF-200", "",
    )

    with pytest.raises(_InvalidField) as captured:
        _require_acbr_darj_payments((DARJ, other), mixed_message="DARJ exige lote exclusivo.")

    assert captured.value.field == "payments"
    assert captured.value.reference == "DARF-200"
