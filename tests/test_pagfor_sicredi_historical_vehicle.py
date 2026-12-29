"""Veículos no perfil histórico Sicredi: estrutura, controles e conferência."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest


COMMON = dict(
    revenue_code="59", taxpayer_tax_id="52998224725", taxpayer_name="Contribuinte",
    exercise="2026", renavam="123456789", state="SP", municipality="35503", plate="ABC1234",
    new_renavam="123456789012", amount=Decimal("123.45"), payment_date=date(2026, 12, 18),
    payer_reference="GUIA-1", our_number="",
)
COMPANY = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("748", "1", " ", "7", "3"), "123")


def remittance(*payments):
    return pagfor.PaymentRemittance(COMPANY, 3, datetime(2026, 12, 1), payments)


@pytest.mark.parametrize("payment,form,option,withdrawal", [
    (pagfor.IpvaPayment(**COMMON, payment_option="3"), "25", "3", None),
    (pagfor.DpvatPayment(**COMMON), "27", "5", None),
    (pagfor.LicensingPayment(**COMMON, withdrawal_option="2"), "26", "5", "2"),
])
def test_historical_vehicle_layout_and_return(payment, form, option, withdrawal):
    result = pagfor.SicrediPagForGenerator().generate(remittance(payment), historical_taxes=True)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    header, batch, detail, subtotal, trailer = rows
    assert all(len(row) == 240 for row in rows)
    assert header[163:166] == "082"
    assert batch[:17] == "74800011C22" + form + "042 "
    assert detail[:17] == "7480001300001N000"
    assert detail[110:134] == "0059  0200052998224725" + form
    assert detail[134:162] == "2026123456789SP35503ABC1234" + option
    if withdrawal:
        assert detail[162:175] == withdrawal + "123456789012"
    else:
        assert detail[162:174] == "123456789012"
    assert detail[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000012345"
    assert trailer[17:29] == "000001000005"

    # O retorno sintético mantém o mesmo N, mas precisa ser explicitamente de retorno.
    rows[0] = header[:142] + "2" + header[143:]
    response = ("\r\n".join(rows) + "\r\n").encode("ascii")
    entry, = pagfor.parse_sicredi_historical_tax_return(response).batches[0].payments
    assert entry.is_settled is False
    assert (entry.guide.revenue_code, entry.guide.tax_code) == ("0059  ", form)
    assert (entry.guide.vehicle.plate, entry.guide.vehicle.withdrawal_option) == ("ABC1234", withdrawal)
    mixed = pagfor.parse_sicredi_legacy_return(response)
    assert mixed.batch_types == ("tax",)
    assert mixed.batches[0].payments[0].is_settled is False


def test_historical_vehicle_requires_opt_in_and_rejects_mixed_batch():
    ipva = pagfor.IpvaPayment(**COMMON, payment_option="1")
    dpvat = pagfor.DpvatPayment(**{**COMMON, "payer_reference": "GUIA-2"})
    generator = pagfor.SicrediPagForGenerator()
    assert generator.generate(remittance(ipva)).content is None
    mixed = generator.generate(remittance(ipva, dpvat), historical_taxes=True)
    assert mixed.content is None
    assert (mixed.errors[0].field, mixed.errors[0].reference) == ("payments", "GUIA-2")
    invalid = generator.generate(remittance(replace(ipva, our_number="1")), historical_taxes=True)
    assert invalid.content is None and invalid.errors[0].field == "our_number"


@pytest.mark.parametrize("revenue,expected", [("00059", b"0059  "), ("12345", b"12345 "), ("123456", b"123456")])
def test_revenue_uses_minimum_four_digits_then_right_padding(revenue, expected):
    payment = pagfor.IpvaPayment(**{**COMMON, "revenue_code": revenue}, payment_option="1")
    result = pagfor.SicrediPagForGenerator().generate(remittance(payment), historical_taxes=True)
    assert not result.errors
    assert result.content.split(b"\r\n")[2][110:116] == expected
