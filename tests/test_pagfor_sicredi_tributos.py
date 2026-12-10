from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pytest

from pagfor import (
    BankAccount, Company, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment, PaymentRemittance,
    SicrediPagForGenerator,
)


DAY = date(2026, 12, 10)
PERIOD = date(2026, 11, 30)
CNPJ = "01234567000189"
CPF = "01234567890"
GPS = GpsPayment("1007", "NIT_PIS_PASEP", CPF, "José", "112026", D("12.34"), D(0), D(0), DAY, "g-01", "")
DARF = DarfPayment("561", CPF, "José", PERIOD, "23", D("10"), D("2.10"), D("0.33"),
                   date(2026, 12, 18), DAY, "d-01", "")
SIMPLES = DarfSimplesPayment(CNPJ, "José", PERIOD, D("845.76"), D("2.58"), D("10"),
                             D("2.10"), D("0.33"), DAY, "s-01", "")


DARJ = DarjPayment("59", CPF, "José", "12345678", "ABC123", D("10.75"), D("0.22"), D("1.03"), D("0.34"),
                   date(2026, 12, 20), "3", DAY, "dJ-1", "")


def generate(*payments, **options):
    company = Company("Empresa", CNPJ, BankAccount("748", "1", " ", "7", "3"), "123")
    return SicrediPagForGenerator().generate(PaymentRemittance(company, 3, datetime(2026, 12, 1), payments), **options)


def test_historical_darj_acbr_layout_and_totals():
    result = generate(DARJ, replace(DARJ, payer_reference="", taxpayer_tax_id=CNPJ), historical_taxes=True)
    assert result.errors == ()
    header, batch, first, second, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, first, second, subtotal, trailer))
    assert header[163:166] == "082"
    assert batch[:17] == "74800011C2221042 "
    assert first == ("7480001300001N000" + "dJ-1".ljust(40) + "JOSE".ljust(30) + "10122026"
                     + "0000000000012340059  0200001234567890123456780000000000ABC123"
                     + "000000000001075000000000000022000000000000103000000000000034"
                     + "20122026000003" + " " * 10)
    assert second[:57] == "7480001300002N000" + " " * 40
    assert second[116:132] == "01" + CNPJ
    assert subtotal[17:41] == "000004000000000000002468"
    assert trailer[17:29] == "000001000006"


def test_darj_requires_historical_profile():
    assert generate(DARJ).content is None


@pytest.mark.parametrize("code,field", [("00059", b"0059  "), ("12345", b"12345 "), ("123456", b"123456")])
def test_historical_darj_numeric_revenue_has_four_to_six_digits(code, field):
    result = generate(replace(DARJ, revenue_code=code), historical_taxes=True)
    assert result.errors == ()
    assert result.content.split(b"\r\n")[2][110:116] == field


@pytest.mark.parametrize("invalid,field", [
    (replace(DARJ, revenue_code="1234567"), "revenue_code"),
    (replace(DARJ, origin_document="12\n3"), "origin_document"),
    (replace(DARJ, period_or_installment="0000003"), "period_or_installment"),
    (replace(DARJ, principal_amount=D("9999999999999.99")), "total"),
    (replace(DARJ, our_number="321"), "our_number"),
    (DARF, "payments"),
])
def test_historical_darj_atomic_errors(invalid, field):
    result = generate(DARJ, replace(invalid, payer_reference="err-2"), historical_taxes=True)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "err-2")


@pytest.mark.parametrize("guide,form,complement,total", [
    (GPS, "17", "1007  030000123456789017112026" + "000000000001234" + "0" * 30 + " " * 45, 1234),
    (DARF, "16", "0561  02000012345678901630112026" + "00000000000000023"
     + "00000000000100000000000000021000000000000003318122026" + " " * 18, 1243),
    (SIMPLES, "18", "6106  01" + CNPJ + "1830112026" + "0000000000845760000258"
     + "000000000001000000000000000210000000000000033" + " " * 21, 1243),
])
def test_federal_tax_layout(guide, form, complement, total):
    result = generate(guide, replace(guide, payer_reference=""))
    assert result.errors == ()
    header, batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, n1, n2, subtotal, trailer))
    assert header[163:166] == "082"
    assert batch[:17] == "74800011C22" + form + "042 "
    assert n1 == ("7480001300001N000" + guide.payer_reference.ljust(40) + "JOSE".ljust(30)
                  + "10122026" + f"{total:015d}" + complement + " " * 10)
    assert n2[:57] == "7480001300002N000" + " " * 40
    assert subtotal[17:41] == "000004" + f"{2 * total:018d}"
    assert trailer[17:29] == "000001000006"


def test_gps_thirteenth_salary_competence():
    result = generate(GPS, replace(GPS, competence="132026"))
    assert result.errors == ()
    details = result.content.split(b"\r\n")[2:4]
    assert [record[134:140] for record in details] == [b"112026", b"132026"]


@pytest.mark.parametrize("first,second,field", [
    (GPS, replace(GPS, revenue_code="10070"), "revenue_code"),
    (GPS, replace(GPS, contributor_type="CNPJ"), "contributor_id"),
    (GPS, replace(GPS, competence="002026"), "competence"),
    (GPS, replace(GPS, competence="142026"), "competence"),
    (GPS, replace(GPS, competence="13A026"), "competence"),
    (GPS, replace(GPS, competence="13202"), "competence"),
    (GPS, replace(GPS, other_entities_amount=D("1")), "other_entities_amount"),
    (GPS, replace(GPS, monetary_update_amount=D("1")), "monetary_update_amount"),
    (GPS, replace(GPS, other_entities_amount=D("sNaN")), "other_entities_amount"),
    (DARF, replace(DARF, our_number="X"), "our_number"),
    (DARF, replace(DARF, principal_amount=D("9999999999999.99")), "total"),
    (SIMPLES, replace(SIMPLES, percentage=D("1.001")), "percentage"),
    (GPS, DARF, "payments"),
])
def test_rejects_entire_tax_batch(first, second, field):
    result = generate(first, replace(second, payer_reference="Guia-2"))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "Guia-2")


def test_limit_of_ten_thousand_guides():
    assert generate(*(GPS,) * 10000).content is not None
    result = generate(*(GPS,) * 10001)
    assert result.content is None
    assert result.errors[0].field == "payments"
