from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_itau_boleto_return, parse_itau_tax_return
from pagfor_bb_return_fixtures import record
from test_pagfor_itau_account_return import b, c, change, file, lot, z


def batch(*rows, form="31", totals=(12345,)):
    tax = form not in ("30", "31", "47")
    group = lot(*rows)
    group[0] = change(group[0], 10, ("22" if tax else "20") + form + "030")
    total = "".join(f"{value:014d}" for value in totals) if tax else f"{totals[0]:018d}" + "0" * 18
    group[-1] = change(group[-1], 24, total)
    return group


def j(barcode="52996123400000125451101234567880057123457000", codes="00"):
    return record((1, "3410001300001J000"), (18, barcode), (62, "Credor"), (92, "11122026"),
                  (100, f"{12545:015d}{300:015d}{100:015d}"), (145, "10122026"),
                  (153, f"{12345:015d}" + "0" * 15), (183, "000Abc"), (216, "000BancoNumero1"), (231, codes))


def j52():
    return record((1, "3410001300001J00052"), (20, "2012345678000195"), (36, "Pagador"),
                  (76, "1000001234567890"), (92, "Credor"), (132, "0" * 16))


def n(code, body):
    return record((1, "3410001300001N000"), (18, code + body),
                  (196, "000Abc"), (216, "000BancoNumero1"), (231, "00"))


def money(*values):
    return "".join(f"{v:014d}" for v in values)


def darf(subtype="02"):
    specific = "0" * 17 if subtype == "02" else "0" * 13 + " " * 4
    return n(subtype, ("0561" if subtype == "02" else "6106") + "1" + "01234567890   "
             + "01122026" + specific + money(12000, 200, 145, 12345) + "1112202610122026" + " " * 30 + "Empresa")


GPS = n("01", "210012202612345678000195" + money(12000, 200, 145, 12345) + "10122026" + " " * 58 + "Empresa")
GARE = n("05", "0123" + "2" + "12345678000195" + "0" * 25 + "122026" + "0" * 13
         + money(12000, 200, 145, 12345) + "1112202610122026" + " " * 11 + "Empresa")


def test_j_j52_uses_itau_references_and_logical_sequence_including_barcode_starting_52():
    out = parse_itau_boleto_return(file(batch(j(), j52(), z())), production=True)
    p = out.batches[0].payments[0]
    assert out.file_version == "080" and p.is_settled
    assert (p.payer_reference, p.our_number, p.payment_amount) == ("000Abc", "000BancoNumero1", Decimal("123.45"))
    assert p.j52.beneficiary.registration_number == "000001234567890" and p.j52.payer.name == "Pagador"
    assert p.authentication.code == "A" * 64 and p.title_amount == Decimal("125.45")


@pytest.mark.parametrize("codes,settled", [("", True), ("00", True), ("RJ", False)])
def test_boleto_invoice_exposes_its_own_occurrences(codes, settled):
    receiver = change(b(), 18, "100001234567890")
    invoice = change(c("NF", 12345), 231, codes)
    p = parse_itau_boleto_return(file(batch(j(), j52(), receiver, invoice)), production=True).batches[0].payments[0]
    assert p.invoices[0].occurrences == ((codes,) if codes else ()) and p.is_settled == settled


@pytest.mark.parametrize("j_type,b_type", [("1", "2"), ("2", "1")])
def test_beneficiary_with_same_digits_but_different_registration_type_is_manual(j_type, b_type):
    supplement = change(j52(), 76, j_type)
    receiver = change(b(), 18, b_type + "00001234567890")
    item = parse_itau_boleto_return(file(batch(j(), supplement, receiver)), production=True).batches[0].payments[0]
    assert item.j52.beneficiary.registration_type == j_type
    assert item.beneficiary_information.registration_type == b_type
    assert not item.is_settled


def test_qr_and_missing_conventional_identity_preserve_raw_information():
    qr = change(j52(), 132, "Caixa@exemplo.com".ljust(77) + "AaZ".ljust(32))
    item = parse_itau_boleto_return(file(batch(j("0" * 44), qr, form="47")), production=True).batches[0].payments[0]
    assert not item.is_settled and (item.j52.pix_key, item.j52.pix_txid) == ("Caixa@exemplo.com", "AaZ")


@pytest.mark.parametrize("origin,settled", [("2", True), ("1", False)])
def test_default_j52_payer_uses_batch_cnpj_only(origin, settled):
    group = batch(j(), change(j52(), 20, "0" * 16))
    group[0] = change(group[0], 18, origin + "00012345678901")
    assert parse_itau_boleto_return(file(group), production=True).batches[0].payments[0].is_settled == settled


@pytest.mark.parametrize("form,subtype", [("25", "07"), ("27", "08")])
def test_vehicle_return_compares_the_two_renavam_copies(form, subtype):
    discount = 200 if form == "25" else 0
    option = "1" if form == "25" else "0"
    line = n(subtype, "    2123456780001952026123456789SP12345ABC1D23" + option
             + money(12345 + discount, discount, 12345) + "1112202610122026" + " " * 29 + "012345678901Empresa")
    totals = (12345 + discount, discount, 0, 12345)
    p = parse_itau_tax_return(file(batch(line, form=form, totals=totals)), production=True).batches[0].payments[0]
    assert p.is_settled and p.payment_amount == Decimal("123.45")
    line = change(line, 43, "987654321")
    p = parse_itau_tax_return(file(batch(line, form=form, totals=totals)), production=True).batches[0].payments[0]
    assert not p.is_settled


@pytest.mark.parametrize("option", ["8", "X"])
def test_dpvat_with_incompatible_payment_option_preserves_guide_for_review(option):
    line = n("08", "    2123456780001952026123456789SP12345ABC1D23" + option
             + money(12345, 0, 12345) + "1112202610122026" + " " * 29 + "012345678901Empresa")
    item = parse_itau_tax_return(file(batch(line, form="27", totals=(12345, 0, 0, 12345))),
                                 production=True).batches[0].payments[0]
    assert item.raw_tax_data == line[17:195].decode() and item.payment_amount == Decimal("123.45")
    assert not item.is_settled


@pytest.mark.parametrize("barcode,confirmed", [
    ("85650000001234501231234567890123456789012345", True),
    ("85800000001234501231234567890123456789012345", True),
    ("856500000018234501231232456789012345567890123456", True),
    ("856500000018234501231239456789012345567890123456", False),
    ("85640000001234501231234567890123456789012345", False),
    ("858" + "1" * 41, False),
])
def test_fgts_uses_specific_identity_and_payment_positions(barcode, confirmed):
    line = n("11", "0123112345678000195" + barcode.ljust(48)
             + "1" * 16 + "2" * 9 + "09" + "Empresa".ljust(30) + "10122026" + money(12345))
    for row, settled in [(line, confirmed), (change(line, 87, "0" * 16), False)]:
        p = parse_itau_tax_return(file(batch(row, form="35", totals=(12345, 0, 0, 12345))), production=True).batches[0].payments[0]
        assert p.is_settled == settled and p.payment_amount == Decimal("123.45")


@pytest.mark.parametrize("form,line,totals,document", [
    ("17", GPS, (12000, 200, 145, 12345), "12345678000195"),
    ("16", darf(), (12000, 0, 345, 12345), "01234567890"),
    ("18", darf("03"), (12000, 0, 345, 12345), "01234567890"),
    ("22", GARE, (12000, 0, 345, 12345), "12345678000195"),
])
def test_confirmed_tax_guides_use_annex_c_and_four_trailer_totals(form, line, totals, document):
    group = batch(line, z(), form=form, totals=totals)
    p = parse_itau_tax_return(file(group), production=True).batches[0].payments[0]
    assert p.is_settled and p.taxpayer_document == document and p.payment_date == date(2026, 12, 10)
    assert p.payment_amount == Decimal("123.45") and p.raw_tax_data == line[17:195].decode()
    assert p.payer_reference == "000Abc" and p.our_number == p.authentication.our_number == "000BancoNumero1"
    for index in range(4):
        incorrect = list(totals)
        incorrect[index] += 1
        group = batch(line, form=form, totals=incorrect)
        assert not parse_itau_tax_return(file(group), production=True).batches[0].payments[0].is_settled


@pytest.mark.parametrize("reader,group", [
    (parse_itau_boleto_return, batch(j(codes="BD"), j52())), (parse_itau_boleto_return, batch(j())),
    (parse_itau_boleto_return, batch(j(barcode="0" * 44), j52())), (parse_itau_boleto_return, batch(j(), j52(), form="30")),
    (parse_itau_boleto_return, batch(j(), change(j52(), 77, "0" * 15))),
    (parse_itau_boleto_return, batch(change(j(), 216, " " * 15), j52())),
    (parse_itau_boleto_return, batch(j(), j52(), change(z(), 119, "!"))),
    (parse_itau_tax_return, batch(darf(), form="17", totals=(12000, 0, 345, 12345))),
    (parse_itau_tax_return, batch(change(darf(), 25, "00001234567890"), form="16", totals=(12000, 0, 345, 12345))),
    (parse_itau_tax_return, batch(change(darf(), 20, "0000"), form="16", totals=(12000, 0, 345, 12345))),
    (parse_itau_tax_return, batch(change(GPS, 30, "0" * 14), form="17", totals=(12000, 200, 145, 12345))),
    (parse_itau_tax_return, batch(change(GPS, 100, "12122026"), form="17", totals=(12000, 200, 145, 12345))),
    (parse_itau_tax_return, batch(darf(), form="21", totals=(12000, 0, 345, 12345))),
])
def test_missing_or_conflicting_evidence_is_manual(reader, group):
    item = reader(file(group), production=True).batches[0].payments[0]
    assert not item.is_settled


@pytest.mark.parametrize("reader,group", [(parse_itau_boleto_return, batch(j(), j52())),
    (parse_itau_tax_return, batch(darf(), form="16", totals=(12000, 0, 345, 12345)))])
def test_preview_and_acbr_version_are_manual(reader, group):
    assert not reader(file(group)).batches[0].payments[0].is_settled
    assert not reader(file(group, version="081"), production=True).batches[0].payments[0].is_settled


@pytest.mark.parametrize("reader,group", [
    (parse_itau_boleto_return, batch(j52())), (parse_itau_boleto_return, batch(j(), change(j52(), 9, "00002"))),
    (parse_itau_boleto_return, batch(j(), z(), j52())), (parse_itau_boleto_return, batch(j(), j(), j52())),
    (parse_itau_tax_return, batch(darf(), change(z(), 14, "W"), form="16", totals=(12000, 0, 345, 12345))),
    (parse_itau_tax_return, batch(j(), j52())), (parse_itau_boleto_return, batch()),
])
def test_incompatible_structure_has_no_partial_result(reader, group):
    with pytest.raises(ValueError):
        reader(file(group))
