from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_boleto_return import barcode
from test_pagfor_sicredi_account_return import ORIGIN, return_file, z


def j(*changes, bank="748", lot=1, seq=1):
    return record((1, f"748{lot:04d}3{seq:05d}J000"), (18, barcode(bank)), (62, "LOJA DO SUL"),
                  (92, "18122026"), (100, f"{12345:015}" + "0"*30), (145, "09122026" + f"{12345:015}" + "0"*15),
                  (183, "FAT-01"), (223, "09"), (231, "00"), *changes)


def j52(*changes, lot=1, seq=2):
    return record((1, f"748{lot:04d}3{seq:05d}J 0052"), (20, "20" + ORIGIN[1:15] + "Empresa"),
                  (76, "1000012345678909LOJA DO SUL"), (132, "0"*16), *changes)


def batch(*details, form="30", service="01", version="040", lot=1, head=(), tail=()):
    return [record((1, f"748{lot:04d}1C{service}{form}{version}"), (18, ORIGIN), *head), *details,
            record((1, f"748{lot:04d}5"), (18, f"{len(details)+2:06}{12345:018}" + "0"*18), *tail)]


def parse(*lots, production=True, **kw):
    return pagfor.parse_sicredi_boleto_return(return_file(*lots, **kw), production=production)


@pytest.mark.parametrize("form,bank,indicator", [("30","748","  "), ("31","341","01"), ("31","520","  ")])
def test_reads_return_service_01_and_confirms_with_blank_bank_reference(form, bank, indicator):
    doc = j52((132, "20" + ORIGIN[1:15] + "FIADOR"))
    group = batch(j(bank=bank), doc, z(), form=form, head=((223,indicator),))
    data = parse(group)
    item, = data.batches[0].payments
    assert (data.file_version, data.batches[0].version, data.generated_on) == ("089", "040", date(2026,12,11))
    assert item.is_settled and item.payer_reference == "FAT-01" and item.our_number == ""
    assert item.payment_date == date(2026,12,9) and item.payment_amount == data.batches[0].total_amount == Decimal("123.45")
    assert item.j52.beneficiary.registration_number == "000012345678909" and item.j52.guarantor.name == "FIADOR"
    assert item.j52.instruction == "00" and item.authentication.sequence == 3 and item.raw_j52 == doc[14:].decode()
    assert not parse(group, production=False).batches[0].payments[0].is_settled


@pytest.mark.parametrize("row,supplement,receipt", [
    (j((231,"BD")),j52(),z()), (j((15,"999"),(231,"BF")),j52(),z()), (j((231,"00AA")),j52(),z()),
    (j((203,"BANCO-01")),j52(),z()), (j((183," "*20)),j52(),z()), (j((223,"00")),j52(),z()),
    (j((22,"X")),j52(),z()), (j((92,"17122026")),j52(),z()), (j((100,"0"*15)),j52(),z()),
    (j((145,"12122026")),j52(),z()), (j((115,"1")),j52(),z()), (j((225,"X")),j52(),z()),
    (j(),j52((16,"01")),z()), (j(),j52((20,"1")),z()), (j(),j52((36,"Outra")),z()),
    (j(),j52((91,"8")),z()), (j(),j52((92,"OUTRA")),z()), (j(),j52((132," "*16)),z()),
    (j(),j52((148,"NOME")),z()), (j(),j52((188,"X")),z()), (j(),None,z(2)),
    (j(),j52(),None), (j(),j52(),z(protocol="0-"*8)), (j(),j52(),z(filler="X")), (j(),j52(),z(codes="BF")),
])
def test_raw_fields_survive_inconsistent_or_unconfirmed_entries(row, supplement, receipt):
    group = batch(*(line for line in (row,supplement,receipt) if line is not None))
    item, = parse(group).batches[0].payments
    assert not item.is_settled and item.our_number == row[202:222].decode().rstrip()
    assert item.raw_j52 == (supplement[14:].decode() if supplement else None)


@pytest.mark.parametrize("slot", range(5))
def test_only_first_occurrence_slot_can_confirm_the_boleto(slot):
    received = ("  " * slot + "00").ljust(10)
    item, = parse(batch(j((231, received)), j52(), z())).batches[0].payments
    assert item.is_settled is (slot == 0)
    assert item.occurrences == ("00",) and item.raw_occurrences == received
    assert item.authentication is not None and item.payer_reference == "FAT-01"


@pytest.mark.parametrize("opts", [
    {"head":((223,"02"),)}, {"head":((225,"X"),)}, {"head":((231,"BD"),)}, {"tail":((24,"0"*18),)},
    {"head":((33,"%"),)}, {"tail":((60,"111111"),)}, {"tail":((231,"BD"),)}, {"head":((73,"Outra"),)},
])
def test_batch_controls(opts):
    assert not parse(batch(j(),j52(),z(),**opts)).batches[0].payments[0].is_settled


def test_controls_the_bank_branch_digit_even_if_the_file_and_batch_agree():
    rows = return_file(batch(j(), j52(), z())).splitlines()
    for index in (0, 1):
        rows[index] = rows[index][:57] + b"\x01" + rows[index][58:]
    result = pagfor.parse_sicredi_boleto_return(b"\r\n".join(rows), production=True)
    assert not result.batches[0].payments[0].is_settled


@pytest.mark.parametrize("bank,reference,auth,protocol,settled", [
    ("341", "FAT-02", "NOVO", "OUTRO", True), ("748", "FAT-02", "NOVO", "OUTRO", False),
    ("341", "FAT-01", "NOVO", "OUTRO", False), ("341", "FAT-02", "A"*64, "OUTRO", False),
    ("341", "FAT-02", "NOVO", "P"*25, False),
])
def test_cross_batch_duplicates_and_independent_blank_bank_references(bank, reference, auth, protocol, settled):
    other = batch(j((183,reference),bank=bank,lot=2),j52(lot=2),z(lot=2,authentication=auth,protocol=protocol),
                  lot=2,form="30" if bank=="748" else "31")
    assert [b.payments[0].is_settled for b in parse(batch(j(),j52(),z()),other).batches] == [settled,settled]


@pytest.mark.parametrize("group", [batch(), batch(j(),j52(),z(),service="03"), batch(j(),j52(),z(),version="042"),
                                   batch(j(),z(2),form="47"), batch(j(),j52(seq=3)), batch(j(),z(2),j52(seq=3))])
def test_rejects_unknown_or_invalid_layout(group):
    with pytest.raises(ValueError):
        parse(group)


@pytest.mark.parametrize("receipt", [True, False])
def test_pix_qr_return_exposes_j52_without_automatic_settlement(receipt):
    location = "pix.example.com.br/qr/abc123"
    txid = "ABC12345678901234567890123"
    pix = j52((132, location.ljust(79) + txid.ljust(30)))
    group = batch(j((18, " " * 44)), pix, *((z(),) if receipt else ()), form="47")
    payment, = parse(group).batches[0].payments
    assert not payment.is_settled
    assert payment.j52 is None
    assert payment.raw_j52 == pix[14:].decode()
    assert payment.pix_j52.pix_location == location
    assert payment.pix_j52.pix_txid == txid
    assert payment.pix_j52.payer.name == "Empresa"
    assert payment.pix_j52.beneficiary.name == "LOJA DO SUL"
    assert (payment.authentication is not None) is receipt


def test_pix_qr_requires_j52_in_order():
    with pytest.raises(ValueError):
        parse(batch(j(), z(2), form="47"))
