from datetime import date
from decimal import Decimal

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_boleto_return import barcode
from test_pagfor_sicoob_account_return import ORIGIN, contents, entry, z


def j(*changes, bank="756", seq=1, lot=1):
    return entry("J", (15, "000"), (18, barcode(bank)), (62, "LOJA DO SUL"), (92, "18122026"),
                 (100, f"{12345:015}" + "0" * 30), (145, "09122026" + f"{12345:015}" + "0" * 15),
                 (183, "FAT-01"), (203, "SICOOB-01"), (223, "09"), (231, "00"), *changes, seq=seq, lot=lot)


def j52(*changes, seq=2, lot=1):
    return entry("J", (15, " 0152"), (20, "20" + ORIGIN[1:15] + "EMPRESA"),
                 (76, "20CD345678000195LOJA DO SUL"), *changes, seq=seq, lot=lot)


def batch(*details, form="30", lot=1, header=(), trailer=()):
    return [record((1, f"756{lot:04d}1C20{form}040"), (18, ORIGIN), *header), *details,
            record((1, f"756{lot:04d}5"), (18, f"{len(details)+2:06}{12345:018}" + "0"*24), *trailer)]


def parse(*lots, production=True, **options):
    return pagfor.parse_sicoob_boleto_return(contents(*lots, **options), production=production)


@pytest.mark.parametrize("form,bank", [("30", "756"), ("31", "341"), ("31", "520")])
def test_conventional_boleto_with_receipt(form, bank):
    lot, = parse(batch(j(bank=bank), j52(), z(), form=form)).batches
    item, = lot.payments
    assert lot.version == "040" and lot.total_amount == item.payment_amount == Decimal("123.45")
    assert item.is_settled and item.payer_reference == "FAT-01" and item.our_number == "SICOOB-01"
    assert item.due_date == date(2026, 12, 18) and item.payment_date == date(2026, 12, 9)
    assert item.j52.beneficiary.registration_number == "0CD345678000195"
    assert item.j52.payer.name == "EMPRESA" and item.j52.guarantor is None and item.authentication.protocol == "P"*25
    assert item.pix_j52 is None


@pytest.mark.parametrize("detail,supplement,receipt", [
    (j(), j52(), None), (j(), j52((16, "00")), z()), (j(), j52((16, "  ")), z()), (j(), None, z(seq=2)),
    (j((15, "999")), j52(), z()), (j((231, "00BD")), j52(), z()), (j((223, "00")), j52(), z()),
    (j((92, "17122026")), j52(), z()), (j((145, "11122026")), j52(), z()), (j((145, "01010001")), j52(), z()),
    (j((115, "1")), j52(), z()), (j((153, "0"*15)), j52(), z()), (j((22, "0")), j52(), z()),
    (j((27, "0"*10)), j52(), z()), (j(bank="237"), j52(), z()), (j((183, " "*20)), j52(), z()),
    (j((203, "0"*20)), j52(), z()), (j((225, "X")), j52(), z()),
    (j(), j52((36, "OUTRO")), z()), (j(), j52((77, "0"*15)), z()), (j(), j52((92, "OUTRO")), z()),
    (j(), j52((132, "1")), z()), (j(), j52((188, "X")), z()), (j(), j52(), z((79, " "*25))),
    (j(), j52(), z((104, "X"))), (j(), j52(), z((231, "AJ"))),
])
def test_ambiguous_payment_is_preserved(detail, supplement, receipt):
    rows = [row for row in (detail, supplement, receipt) if row is not None]
    item, = parse(batch(*rows)).batches[0].payments
    assert not item.is_settled and item.sequence == 1


@pytest.mark.parametrize("payer,receiver,guarantor,settled", [
    ("EMPRESA", "0-0", "FIADOR", False), ("EMPRESA", "!!!", "FIADOR", False),
    ("EMPRESA", "0"*30 + " LOJA", "FIADOR", False), ("EMPRESA", "LOJA", "000", False),
    ("EMPRESA", "LOJA", "***", False), ("0-00", "LOJA", "FIADOR", False), ("???", "LOJA", "FIADOR", False),
    ("EMPRESA SÃO JOSÉ", "AÇO & CIA.", "ÁLVARO D'ÁVILA", True),
])
def test_names_need_identifying_content_and_preserve_accents(payer, receiver, guarantor, settled):
    origin_name = ((73, payer.ljust(30)),)
    supplement = j52((36, payer.ljust(40)), (92, receiver.ljust(40)), (132, "1000052998224725" + guarantor))
    item, = parse(batch(j((62, receiver[:30].ljust(30))), supplement, z(), header=origin_name),
                  header=origin_name).batches[0].payments
    assert (item.j52.payer.name, item.j52.beneficiary.name, item.j52.guarantor.name) == (payer, receiver, guarantor)
    assert item.raw_j52 == supplement[14:].decode("latin-1") and item.beneficiary_name == receiver[:30]
    assert item.is_settled is settled


def test_pix_and_j53_preserve_the_received_complement():
    qrcode = j52((132, "https://pix.example/01"), (211, "TXID-SICOOB-01"))
    item, = parse(batch(j(), qrcode, z(), form="47")).batches[0].payments
    assert not item.is_settled and item.j52 is None and "https://pix.example/01" in item.raw_j52
    assert isinstance(item.pix_j52, pagfor.SicoobBoletoReturnPixJ52)
    assert item.pix_j52.sequence == 2
    assert item.pix_j52.payer.name == "EMPRESA"
    assert item.pix_j52.beneficiary.name == "LOJA DO SUL"
    assert item.pix_j52.pix_key == "https://pix.example/01"
    assert item.pix_j52.pix_txid == "TXID-SICOOB-01"
    extra = entry("J", (15, " 0153"), (20, "DADOS"), seq=3)
    item, = parse(batch(j(), j52(), extra, z(seq=4))).batches[0].payments
    assert not item.is_settled and "DADOS" in item.raw_j53


@pytest.mark.parametrize("head,tail", [(((223, "01"),), ()), (((18, "1"),), ()), (((231, "BD"),), ()),
                                         ((), ((24, "0"*18),)), ((), ((42, " "*18),)), ((), ((60, "XYZ"),)),
                                         ((), ((66, "X"),)), ((), ((231, "BD"),))])
def test_envelope_and_totals(head, tail):
    item, = parse(batch(j(), j52(), z(), header=head, trailer=tail)).batches[0].payments
    assert not item.is_settled


def test_production_flag_and_duplicate_identity():
    first = batch(j(), j52(), z())
    item, = pagfor.parse_sicoob_boleto_return(contents(first)).batches[0].payments
    assert not item.is_settled
    other = batch(j((183, "FAT-02"), (203, "SICOOB-02"), lot=2), j52(lot=2),
                  z((15, "NOVO".ljust(64)), (79, "OUTRO".ljust(25)), lot=2), lot=2)
    assert [lot.payments[0].is_settled for lot in parse(first, other).batches] == [False, False]


@pytest.mark.parametrize("reference,ours,auth,protocol,settled", [
    ("FAT-02", "SICOOB-02", "OUTRA", "OUTRO", True),
    ("FAT-01", "SICOOB-02", "OUTRA", "OUTRO", False),
    ("FAT-02", "SICOOB-01", "OUTRA", "OUTRO", False),
    ("FAT-02", "SICOOB-02", "A"*64, "OUTRO", False),
    ("FAT-02", "SICOOB-02", "OUTRA", "P"*25, False),
])
def test_independent_duplicate_controls(reference, ours, auth, protocol, settled):
    first = batch(j(), j52(), z())
    other = batch(j((183, reference), (203, ours.ljust(20)), bank="341", lot=2), j52(lot=2),
                  z((15, auth.ljust(64)), (79, protocol.ljust(25)), lot=2), form="31", lot=2)
    assert [lot.payments[0].is_settled for lot in parse(first, other).batches] == [settled, settled]


@pytest.mark.parametrize("lot", [batch(z(seq=1)), batch(j(), z(seq=2), j52(seq=3)),
                                  batch(j(), j52(), z(seq=4)), batch(j(), j52(), header=((14, "041"),)),
                                  batch(j(), j52(), trailer=((18, "000099"),))])
def test_rejects_invalid_physical_layout(lot):
    with pytest.raises(ValueError):
        parse(lot)
