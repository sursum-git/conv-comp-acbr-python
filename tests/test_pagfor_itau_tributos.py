from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pytest

from pagfor import (
    BankAccount, Company, ConcessionPayment, DarfPayment, DarfSimplesPayment, GareSpPayment,
    GpsPayment, ItauPagForGenerator, PaymentRemittance,
)


DAY = date(2026, 12, 10)
DUE = date(2026, 12, 18)
PERIOD = date(2026, 11, 30)
CPF = "12345678901"
CNPJ = "01234567000189"
GPS = GpsPayment("1007", "NIT_PIS_PASEP", CPF, "Joao", "112026", D("12.34"), D("5"), D("0.32"), DAY, "gps-1", "")
DARF = DarfPayment("0561", CPF, "Maria", PERIOD, "23", D("10"), D("2.10"), D("0.33"), DUE, DAY, "darf-1", "")
SIMPLES = DarfSimplesPayment(CNPJ, "Firma", PERIOD, D("845.76"), D("2.58"), D("10"), D("2.10"), D("0.33"),
                             DAY, "simp-1", "")
GARE = GareSpPayment("ICMS", "0462", CNPJ, "Firma", DUE, "123456789012", "81", "112026", "2",
                     D("10"), D("2.10"), D("0.33"), DAY, "gare-1", "")


def generate(*guides):
    company = Company("Empresa", CNPJ, BankAccount("341", "1234", " ", "67891", "2"), "")
    rem = PaymentRemittance(company, 1, datetime(2026, 12, 1), guides)
    return ItauPagForGenerator().generate(rem)


@pytest.mark.parametrize("guide,form,head,expected_amounts,dates,name,totals", [
    (GPS, "17", "01100711202600012345678901",
     "00000000001234000000000005000000000000003200000000001766", "10122026", "Joao",
     "00000000002468000000000010000000000000006400000000003532"),
    (DARF, "16", "0205611000123456789013011202600000000000000023",
     "00000000001000000000000002100000000000003300000000001243", "1812202610122026", "Maria",
     "00000000002000000000000000000000000000048600000000002486"),
    (SIMPLES, "18", "036106201234567000189301120260000845760258    ",
     "00000000001000000000000002100000000000003300000000001243", "1812202610122026", "Firma",
     "00000000002000000000000000000000000000048600000000002486"),
    (GARE, "22", "05046220123456700018912345678901200000000000811120260000000000002",
     "00000000001000000000000000330000000000021000000000001243", "1812202610122026", "Firma",
     "00000000002000000000000000000000000000048600000000002486"),
])
def test_tax_batch_matches_sispag_positions_and_four_totals(guide, form, head, expected_amounts, dates, name, totals):
    if guide is SIMPLES:
        guide = replace(guide, due_date=DUE)
    result = generate(guide, replace(guide, payer_reference="Outra-2"))
    assert result.errors == ()
    header, batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(rec) == 240 for rec in (header, batch, n1, n2, subtotal, trailer))
    assert batch[:17] == "34100011C22" + form + "030 "
    assert n1[:165] == ("3410001300001N000" + head + expected_amounts + dates).ljust(165)
    assert n1[165:] == name.ljust(30) + guide.payer_reference.ljust(20) + " " * 25
    assert n2[:17] == "3410001300002N000"
    assert n2[195:215] == "Outra-2".ljust(20)
    assert subtotal == "34100015" + " " * 9 + "000004" + totals + " " * 161
    assert trailer == "34199999" + " " * 9 + "000001000006" + " " * 211


@pytest.mark.parametrize("guide,changes,field", [
    (GPS, {"contributor_type": "CNPJ"}, "contributor_type"),
    (GPS, {"contributor_id": "42"}, "contributor_id"),
    (GPS, {"revenue_code": "abcd"}, "revenue_code"),
    (GPS, {"competence": "002026"}, "competence"),
    (GPS, {"other_entities_amount": D("0.001")}, "other_entities_amount"),
    (DARF, {"our_number": "ignorar"}, "our_number"),
    (DARF, {"revenue_code": "12345"}, "revenue_code"),
    (DARF, {"taxpayer_tax_id": "123"}, "taxpayer_tax_id"),
    (DARF, {"interest_amount": D("-0.01")}, "interest_amount"),
    (DARF, {"principal_amount": D("999999999999.99")}, "total"),
    (GARE, {"tax_type": "DR"}, "tax_type"),
    (GARE, {"reference": "142026"}, "reference"),
])
def test_bad_second_guide_rejects_entire_tax_batch(guide, changes, field):
    bad = replace(guide, payer_reference="invalida", **changes)
    result = generate(guide, bad)
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [(field, "invalida")]


def test_darf_simples_itau_requires_due_date():
    result = generate(SIMPLES)
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("due_date", "simp-1")]


@pytest.mark.parametrize("changes,field", [
    ({"gross_revenue": D("10000000")}, "gross_revenue"),
    ({"percentage": D("100")}, "percentage"),
])
def test_darf_simples_amount_widths(changes, field):
    guide = replace(SIMPLES, due_date=DUE, **changes)
    result = generate(guide)
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [(field, "simp-1")]


def test_tax_trailer_overflow_rejects_remittance():
    guide = replace(GPS, tax_amount=D("500000000000"))
    result = generate(guide, guide)
    assert result.content is None
    assert result.errors[0].field == "total"


def test_mixed_batches_report_offending_guide():
    bill = ConcessionPayment("8"*44, "Fornecedor", DUE, DAY, D("1"), "conta")
    for first, second in ((GPS, DARF), (GPS, bill), (bill, GPS)):
        result = generate(first, second)
        assert result.content is None
        assert [(err.field, err.reference) for err in result.errors] == [("payments", second.payer_reference)]
