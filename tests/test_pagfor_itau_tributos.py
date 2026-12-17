from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pytest
import pagfor
import pagfor._itau_tributos as itau_tributos

from pagfor import (
    BankAccount, Company, ConcessionPayment, DarfPayment, DarfSimplesPayment, GareSpPayment,
    DarjPayment, DpvatPayment, FGTSPayment, GpsPayment, IpvaPayment, ItauPagForGenerator, LicensingPayment, PaymentRemittance,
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
IPVA = IpvaPayment("", CPF, "Joao", "2026", "123456789", "SP", "123", "ABC1D23", "1",
                   "", D("90.01"), DAY, "ipva", "")
DPVAT = DpvatPayment("", CPF, "Joao", "2026", "", "MG", "", "ABC1234", "12345678901",
                     D("15.12"), DAY, "dpvat", "")
LICENSE = LicensingPayment("", CNPJ, "Firma", "2026", "123456789", "SP", "123", "ABC1D23", "",
                          "", D("78.90"), DAY, "lic", "")
DARJ = DarjPayment("1234", CNPJ, "Firma", "12345678", "321", D("100"), D("2.01"), D("3.02"), D("4.03"),
                   DUE, "112026", DAY, "darj", "")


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


def test_gare_receipt_messages_follow_each_n_and_only_increase_physical_counts():
    first = replace(GARE, receipt_messages=("Inscrição 42", "", "X" * 40, "Quarta"))
    third = replace(GARE, receipt_messages=("Última",))
    result = generate(first, GARE, third)
    assert result.errors == ()
    _, _, n1, w1, n2, n3, w3, batch, trailer = result.content.decode("ascii").splitlines()
    assert [line[8:14] for line in (n1, w1, n2, n3, w3)] == [
        "00001N", "00001W", "00002N", "00003N", "00003W",
    ]
    assert w1 == ("3410001300001W  " + "INSCRICAO 42".ljust(40) + " " * 40
                  + "X" * 40 + "QUARTA".ljust(40) + " " * 64)
    assert w3 == ("3410001300003W  " + "ULTIMA").ljust(240)
    plain = generate(GARE, GARE, GARE).content.decode("ascii").splitlines()
    assert [n1, n2, n3] == plain[2:-2]
    assert batch[17:23] == "000007" and batch[23:] == plain[-2][23:]
    assert trailer[23:29] == "000009"


def tax_segment_b(*, tax_id=CPF, email="fiscal@empresa.test", number="123"):
    return pagfor.ItauTaxSegmentB(
        tax_id,
        pagfor.PostalAddress(
            "Rua São José", number, "Fortaleza", "60000000", "CE",
            complement="Sala 2", neighborhood="Centro",
        ),
        email,
    )


def test_itau_tax_segment_b_follows_n_with_acbr_logical_sequence_and_physical_counts():
    wrapped = pagfor.ItauTaxSegmentBPayment(GPS, (tax_segment_b(), tax_segment_b(tax_id=CNPJ, email="")))

    result = generate(wrapped)

    assert result.errors == ()
    _, batch, n, first_b, second_b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2217030 "
    assert [row[8:14] for row in (n, first_b, second_b)] == ["00001N", "00001B", "00001B"]
    assert first_b == (
        "3410001300001B" + " " * 3 + "1" + CPF.zfill(14)
        + "RUA SAO JOSE".ljust(30) + "00123" + "SALA 2".ljust(15) + "CENTRO".ljust(15)
        + "FORTALEZA".ljust(20) + "60000000CE" + "FISCAL@EMPRESA.TEST".ljust(100) + " " * 13
    )
    assert second_b[17:32] == "2" + CNPJ and second_b[127:227] == " " * 100
    assert subtotal[17:23] == "000005" and trailer[23:29] == "000007"


def test_itau_tax_segment_b_precedes_gare_receipt_message_and_can_mix_with_plain_guide():
    with_b = pagfor.ItauTaxSegmentBPayment(replace(GARE, receipt_messages=("Via B",)), (tax_segment_b(),))
    plain = replace(GARE, payer_reference="segunda")

    result = generate(with_b, plain)

    assert result.errors == ()
    _, _, n1, b1, w1, n2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in (n1, b1, w1, n2)] == ["00001N", "00001B", "00001W", "00002N"]
    assert subtotal[17:23] == "000006" and trailer[23:29] == "000008"


@pytest.mark.parametrize("guide,form", [
    (GPS, "17"), (DARF, "16"), (replace(SIMPLES, due_date=DUE), "18"), (GARE, "22"),
    (replace(IPVA, due_date=DUE), "25"), (DPVAT, "27"),
    (replace(LICENSE, due_date=DUE, payment_option="5"), "26"), (DARJ, "21"),
])
def test_itau_tax_segment_b_keeps_the_wrapped_tax_form(guide, form):
    result = generate(pagfor.ItauTaxSegmentBPayment(guide, (tax_segment_b(),)))

    assert result.errors == ()
    _, batch, n, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C22" + form + "030 "
    assert (n[13], b[13], n[8:13], b[8:13]) == ("N", "B", "00001", "00001")


def test_itau_tax_segment_b_preserves_darj_trailer():
    result = generate(pagfor.ItauTaxSegmentBPayment(DARJ, (tax_segment_b(),)))

    assert result.errors == ()
    _, _, _, _, subtotal, _ = result.content.decode("ascii").splitlines()
    assert subtotal == "34100015" + " " * 9 + "000004000000000000010906" + "0" * 18 + " " * 181


@pytest.mark.parametrize("kind,field", [
    ("empty", "segments_b"), ("object", "segments_b"), ("invalid_number", "address.number"),
])
def test_itau_tax_segment_b_rejects_invalid_complement_atomically(kind, field):
    segments = {
        "empty": (), "object": (object(),), "invalid_number": (tax_segment_b(number="A"),),
    }[kind]
    wrapped = pagfor.ItauTaxSegmentBPayment(GPS, segments)

    result = generate(wrapped)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, GPS.payer_reference)]


def test_itau_tax_segment_b_rejects_physical_detail_overflow_atomically(monkeypatch):
    monkeypatch.setattr(itau_tributos, "_MAX_DETAIL_RECORDS", 2, raising=False)

    result = generate(pagfor.ItauTaxSegmentBPayment(GPS, (tax_segment_b(), tax_segment_b())))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", GPS.payer_reference)]


@pytest.mark.parametrize("messages", [
    "texto", None, ("1",) * 5, ("A" * 41,), ("quebra\nlinha",), ("", ""), (3,),
])
def test_invalid_gare_receipt_messages_reject_batch(messages):
    bad = replace(GARE, payer_reference="guia-2", receipt_messages=messages)
    result = generate(GARE, bad)
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("receipt_messages", "guia-2")]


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


@pytest.mark.parametrize("guide,form,vehicle,values,dates,new_renavam,totals", [
    (IPVA, "25", "07    1000123456789012026123456789SP00123ABC1D231",
     "000000000100000000000000099900000000009001", "1812202610122026", "000000000000",
     "00000000020000000000000019980000000000000000000000018002"),
    (DPVAT, "27", "08    1000123456789012026000000000MG00000ABC12340",
     "000000000015120000000000000000000000001512", "0000000010122026", "012345678901",
     "00000000003024000000000000000000000000000000000000003024"),
    (LICENSE, "26", "      2012345670001892026123456789SP00123ABC1D235",
     "000000000078900000000000000000000000007890", "1812202610122026", "000000000000",
     "00000000015780000000000000000000000000000000000000015780"),
])
def test_vehicle_records_match_acbr_and_trailer_per_guide(guide, form, vehicle, values, dates, new_renavam, totals):
    if guide is IPVA:
        guide = replace(guide, due_date=DUE, discount=D("9.99"))
    if guide is LICENSE:
        guide = replace(guide, due_date=DUE, payment_option="5")
    result = generate(guide, replace(guide, payer_reference="segunda"))
    assert result.errors == ()
    header, batch, n1, n2, sub, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, n1, n2, sub, trailer))
    assert batch[:17] == "34100011C22" + form + "030 "
    assert n1[:165] == "3410001300001N000" + vehicle + values + dates + " " * 29 + new_renavam
    assert n1[165:] == guide.taxpayer_name.ljust(30) + guide.payer_reference.ljust(20) + " " * 25
    assert n2[:17] == "3410001300002N000"
    assert sub == "34100015" + " " * 9 + "000004" + totals + " " * 161
    assert trailer[17:29] == "000001000006"


def test_darj_matches_acbr_n8_and_its_standard_batch_trailer():
    result = generate(DARJ, replace(DARJ, payer_reference="segunda", period_or_installment="2"))
    assert result.errors == ()
    _, batch, n1, n2, sub, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2221030 "
    assert n1[:63] == "3410001300001N000041234201234567000189123456780000000000000321 "
    assert n1[63:133] == "0000000001000000000000000201000000000003020000000000040300000000010906"
    assert n1[133:] == "1812202610122026112026" + " " * 10 + "Firma".ljust(30) + "darj".ljust(20) + " " * 25
    assert n2[149:155] == "000002"
    assert sub == "34100015" + " " * 9 + "000004000000000000021812" + "0" * 18 + " " * 181
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("guide,changes,field", [
    (IPVA, {"due_date": None}, "due_date"), (IPVA, {"payment_option": "9"}, "payment_option"),
    (IPVA, {"payment_option": "2", "state": "MG"}, "payment_option"),
    (IPVA, {"discount": D("-0.01")}, "discount"), (IPVA, {"discount": D("0.001")}, "discount"),
    (IPVA, {"discount": D("999999999999.99")}, "total"),
    (IPVA, {"municipality": "123456"}, "municipality"), (IPVA, {"revenue_code": "1234"}, "revenue_code"),
    (IPVA, {"plate": "!!!1234"}, "plate"), (DPVAT, {"new_renavam": ""}, "renavam"),
    (DPVAT, {"renavam": "1234"}, "renavam"), (DPVAT, {"municipality": "456"}, "municipality"),
    (DPVAT, {"state": "RJ"}, "state"), (LICENSE, {"withdrawal_option": "1"}, "withdrawal_option"),
    (DARJ, {"origin_document": "12345678901234567"}, "origin_document"),
    (DARJ, {"period_or_installment": "1234567"}, "period_or_installment"),
    (DARJ, {"monetary_update_amount": D("-1")}, "monetary_update_amount"),
])
def test_vehicle_or_darj_invalid_second_guide_is_atomic(guide, changes, field):
    if guide is IPVA or guide is LICENSE:
        guide = replace(guide, due_date=DUE)
    result = generate(guide, replace(guide, payer_reference="segunda", **changes))
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [(field, "segunda")]


def test_discount_cannot_hide_a_vehicle_principal_trailer_overflow():
    guide = replace(IPVA, due_date=DUE, amount=D("1"), discount=D("500000000000"))
    result = generate(guide, replace(guide, payer_reference="segunda"))
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("total", "segunda")]


def test_ipva_sp_single_installment_without_discount():
    guide = replace(IPVA, state="SP", payment_option="2", due_date=DUE, discount=D("0"))
    assert generate(guide).errors == ()
    result = generate(guide, replace(guide, discount=D("0.01"), payer_reference="segunda"))
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("discount", "segunda")]


def test_vehicle_darj_mixed_tax_batch_is_atomic():
    for first, second in [(DPVAT, DARJ), (DARJ, DPVAT)]:
        result = generate(first, second)
        assert result.content is None
        assert [(err.field, err.reference) for err in result.errors] == [("payments", second.payer_reference)]


def fgts():
    return FGTSPayment(
        revenue_code="115", contributor_type="CNPJ", contributor_id=CNPJ, contributor_name="Firma Exemplo",
        barcode="8580" + "1234567890" * 4, fgts_identifier="1234567890123456", seal_number="713",
        seal_digit="2", payment_date=DAY, payment_amount=D("25.60"), payer_reference="Fg-1",
    )


def test_itau_tax_segment_b_keeps_fgts_n9_form():
    result = generate(pagfor.ItauTaxSegmentBPayment(fgts(), (tax_segment_b(),)))

    assert result.errors == ()
    _, batch, n, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2235030 "
    assert (n[13], b[13], n[8:13], b[8:13]) == ("N", "B", "00001", "00001")


def test_fgts_itau_document_codes_barcode_name_and_trailer():
    first = fgts()
    second = replace(first, contributor_type="CEI", contributor_id="123456789012", payer_reference="Fg-2",
                     barcode="8580" + "12345678901" * 4, payment_amount=D("0.01"))
    result = generate(first, second)
    assert result.errors == ()
    header, batch, n1, n2, sub, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, n1, n2, sub, trailer))
    assert batch[:17] == "34100011C2235030 "
    assert n1[:38] == "3410001300001N0001101151" + CNPJ
    assert n1[38:86] == first.barcode + "    "
    assert n1[86:113] == "123456789012345600000071302"
    assert n1[113:165] == "Firma Exemplo".ljust(30) + "1012202600000000002560"
    assert n1[165:] == " " * 30 + "Fg-1".ljust(20) + " " * 25
    assert n2[:38] == "3410001300002N000110115200123456789012"
    assert n2[38:86] == second.barcode
    assert sub == "34100015" + " " * 9 + "00000400000000002561" + "0" * 28 + "00000000002561" + " " * 161
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"revenue_code": "12345"}, "revenue_code"), ({"contributor_type": "CPF"}, "contributor_type"),
    ({"contributor_id": "12345678901"}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": CNPJ}, "contributor_id"),
    ({"barcode": "0" * 44}, "barcode"), ({"barcode": "8" * 47}, "barcode"), ({"barcode": "8" + "X" * 43}, "barcode"),
    ({"fgts_identifier": "1" * 17}, "fgts_identifier"), ({"seal_number": "1" * 10}, "seal_number"),
    ({"seal_digit": "X"}, "seal_digit"), ({"contributor_name": ""}, "contributor_name"),
    ({"payment_date": None}, "payment_date"), ({"payment_amount": D("0")}, "payment_amount"),
    ({"payment_amount": D("0.001")}, "payment_amount"),
])
def test_fgts_invalid_second_payment_rejects_whole_batch(changes, field):
    guide = fgts()
    result = generate(guide, replace(guide, payer_reference="erro", **changes))
    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [(field, "erro")]


def test_fgts_rejects_mixed_batch_in_both_orders_and_overflow():
    guide = fgts()
    large = replace(guide, payment_amount=D("999999999999.99"))
    for first, second, field in [(GPS, guide, "payments"), (guide, GPS, "payments"), (large, guide, "total")]:
        result = generate(first, second)
        assert result.content is None
        assert [(err.field, err.reference) for err in result.errors] == [(field, second.payer_reference)]
