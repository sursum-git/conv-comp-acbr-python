from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_concession_return import BARCODE, MOD11_BARCODE
from test_pagfor_santander_boleto_return import COMPANY, content, detail, z


def o(*fields, lot=1, seq=1):
    return detail("O000", seq, lot, (18, BARCODE), (62, "CONCESSIONARIA"),
                  (92, "1812202615122026" + f"{3627:015}"), (123, "EMPRESA42"), (143, "BANCO24"),
                  (231, "00"), *fields)


def w1(*fields, lot=1, seq=2):
    return detail(
        "W19", seq, lot, (177, "01"), (179, "000000"), (185, "02"),
        (187, "12345678000195"), (201, "1234567890123456"), (217, "123456789"),
        (226, "01"), (231, "00"), *fields,
    )


def batch(*rows, number=1, profile="2211030", amount=3627, header=(), trailer=()):
    return [record((1, f"033{number:04}1C" + profile), (18, COMPANY), *header), *rows,
            record((1, f"033{number:04}5"), (18, f"{len(rows)+2:06}{amount:018}"+"0"*18+"000002"), *trailer)]


def parse(*lots, production=True, **fields):
    return pagfor.parse_santander_concession_return(content(*lots, **fields), production=production)


@pytest.mark.parametrize("barcode,cents", [(BARCODE,3627),(MOD11_BARCODE,12345)])
def test_confirmed_utility_from_movement_return(barcode,cents):
    lot = batch(o((18,barcode),(108,f"{cents:015}")), z(seq=2), amount=cents)
    result = parse(lot)
    group, = result.batches
    item, = group.payments
    assert (result.file_version, result.file_sequence, group.version, group.debit_notice) == ("060",22,"030","000002")
    assert group.total_amount == item.payment_amount == Decimal(cents)/100
    assert item.due_date == date(2026,12,18) and item.payment_date == date(2026,12,15)
    assert (item.barcode,item.payer_reference,item.our_number) == (barcode,"EMPRESA42","BANCO24")
    assert item.authentication.protocol == "PROTOCOLO" and item.occurrences == ("00",) and item.is_settled
    assert item.raw_w_complements == ()
    assert not parse(lot,production=False).batches[0].payments[0].is_settled


@pytest.mark.parametrize("primary,receipt,opts", [
    (o(),None,{}), (o((231,"BD")),z(seq=2),{}), (o((15,"300")),z(seq=2),{}),
    (o((18,"8461"+BARCODE[4:])),z(seq=2),{}), (o((108,f"{3628:015}")),z(seq=2),{"amount":3628}),
    (o((18,"84670000000362700060000000000000000000000000")),z(seq=2),{}),
    (o((18,"84650000000362700000002000102000000457986596")),z(seq=2),{}),
    (o((100,"01010001")),z(seq=2),{}), (o((92,"01010001")),z(seq=2),{}),
    (o((18,"85650000000362701810002000102000000457986596")),z(seq=2),{}),
    (o((18,"89650000000362701040002000102000000457986596")),z(seq=2),{}),
    (o((62," "*30)),z(seq=2),{}), (o((92,"32012026")),z(seq=2),{}), (o((100,"17122026")),z(seq=2),{}),
    (o((123," "*20)),z(seq=2),{}), (o((143," BANCO".ljust(20))),z(seq=2),{}),
    (o((163,"X")),z(seq=2),{}), (o(),z((104,"X"),seq=2),{}), (o(),z((231,"BD"),seq=2),{}),
    (o(),z((15," "*64),seq=2),{}), (o(),z((79,"0"*25),seq=2),{}),
    (o(),z(seq=2),{"profile":"2211010"}), (o(),z(seq=2),{"amount":3626}),
    (o(),z(seq=2),{"header":((231,"BD"),)}), (o(),z(seq=2),{"trailer":((60,"000000"),)}),
])
def test_unconfirmed_data_remain_for_reconciliation(primary,receipt,opts):
    rows = (primary,receipt) if receipt is not None else (primary,)
    item, = parse(batch(*rows,**opts)).batches[0].payments
    assert not item.is_settled and item.sequence == 1 and item.raw_reserved == primary[162:230].decode()


def test_w_complements_preserved_without_inventing_a_santander_layout():
    extras = (detail("W",2,1,(15,"PRIMEIRO")), detail("W",3,1,(15,"SEGUNDO")))
    result = parse(batch(o(), *extras, z(seq=4)))
    item, = result.batches[0].payments
    assert item.raw_w_complements == tuple(row.decode("ascii") for row in extras)
    assert item.authentication.sequence == 4 and not item.is_settled


def test_santander_o_exposes_fgts_w1_alongside_raw_return_evidence():
    """Catches dropping Santander W1 evidence or inventing its local values."""
    supplement = w1()
    item, = parse(batch(o(), supplement, z(seq=3))).batches[0].payments

    fgts, = item.fgts_w1_complements
    assert (fgts.sequence, fgts.tax_identifier, fgts.revenue_code) == (2, "01", "000000")
    assert (fgts.contributor_type, fgts.contributor_id) == ("02", "12345678000195")
    assert (fgts.fgts_identifier, fgts.seal_number, fgts.seal_digit, fgts.occurrences) == (
        "1234567890123456", "123456789", "01", ("00",),
    )
    assert item.raw_w_complements == (supplement.decode("ascii"),)
    assert not item.is_settled


def test_santander_o_keeps_only_confirmed_fgts_w1s_structured_and_in_physical_order():
    """Catches false FGTS decoding while retaining CEI and unknown W evidence."""
    cei = w1((185, "04"), (187, "00123456789012"), seq=2)
    unknown_tax = w1((177, "02"), seq=3)
    unknown_subtype = detail("W11", 4, 1, (177, "01"))
    cnpj = w1(seq=5)
    item, = parse(batch(o(), cei, unknown_tax, unknown_subtype, cnpj, z(seq=6))).batches[0].payments

    assert [(entry.sequence, entry.revenue_code, entry.contributor_type, entry.contributor_id)
            for entry in item.fgts_w1_complements] == [
        (2, "000000", "04", "00123456789012"), (5, "000000", "02", "12345678000195"),
    ]
    assert item.raw_w_complements == tuple(
        row.decode("ascii") for row in (cei, unknown_tax, unknown_subtype, cnpj)
    )
    assert item.authentication.sequence == 6 and not item.is_settled


def test_malformed_fgts_w1_does_not_discard_following_santander_payment():
    """Catches aborting a batch when one W1 occurrence is malformed."""
    malformed = w1((231, "0 "), seq=2)
    valid = w1(seq=5)
    result = parse(batch(
        o(), malformed, z(seq=3),
        o((123, "SEGUNDO".ljust(20)), seq=4), valid, z(seq=6), amount=7254,
    ))
    first, second = result.batches[0].payments

    assert first.raw_w_complements == (malformed.decode("ascii"),)
    assert first.fgts_w1_complements == () and not first.is_settled
    assert [item.sequence for item in second.fgts_w1_complements] == [5]
    assert not second.is_settled


@pytest.mark.parametrize("key", ["reference","number","barcode","code","protocol"])
def test_duplicate_identity_across_batches_preserves_both(key):
    first = batch(o(), z(seq=2))
    other = o((18,BARCODE if key=="barcode" else "84630000000362700060002000102000000457986599"),
              (123,(" EMPRESA42" if key=="reference" else "EMPRESA43").ljust(20)),
              (143,(" BANCO24" if key=="number" else "BANCO25").ljust(20)),lot=2)
    auth = z((15,(" RECIBO" if key=="code" else "SEGUNDO").ljust(64)),
             (79,(" PROTOCOLO" if key=="protocol" else "OUTRO").ljust(25)),lot=2,seq=2)
    result = parse(first, batch(other,auth,number=2))
    assert [p.payments[0].is_settled for p in result.batches]==[False,False]


@pytest.mark.parametrize("lot", [batch(), batch(z(seq=1)), batch(o(),z()), batch(o(),z(seq=2),z(seq=3)),
                                batch(o(),z(seq=2),detail("W",3,1)), batch(o(),detail("5",2,1)),
                                batch(o(),profile="2011030"), batch(o(),profile="2216010"), batch(o(),profile="2211045")])
def test_invalid_profile_and_shape(lot):
    with pytest.raises(ValueError):
        parse(lot)
