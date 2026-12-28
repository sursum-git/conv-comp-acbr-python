from dataclasses import replace

import pytest

import pagfor
from pagfor.bb_pix_return import BBPixReturnBatch, parse_bb_pix_return
from pagfor_bb_return_fixtures import contents, z
from test_pagfor_banco_do_brasil import remittance
from test_pagfor_bb_account_return import account_with_references, batch
from test_pagfor_bb_pix_transfer import pix


def generated_return(remittance, *items):
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=items))
    assert not result.errors
    lines = result.content.splitlines()
    header = bytearray(lines[0])
    header[142:143] = b"2"
    header[180:191] = b"PROCESSAMEN"
    return [bytes(header), *lines[1:]]


@pytest.mark.parametrize("key", ["+5511998765432", "pix@empresa.com", "12345678901"])
def test_pix_return_preserves_segments_and_never_settles(remittance, key):
    rows = generated_return(remittance, pix(key, pix_txid="Pedido42"))
    data = b"\r\n".join(rows) + b"\r\n"
    standalone = parse_bb_pix_return(data)
    mixed = pagfor.parse_bb_return(data)
    assert standalone == type(standalone)(mixed.kind, mixed.batches)
    assert isinstance(mixed.batches[0], BBPixReturnBatch)
    item = mixed.batches[0].payments[0]
    assert not item.is_settled
    assert item.payer_reference == "12345678901200001234"
    assert item.raw_a.encode("ascii") == rows[2]
    assert item.raw_b.encode("ascii") == rows[3]
    assert item.raw_c == () and item.raw_z is None
    assert item.registration_type is item.registration_number is item.ispb is None


def test_mixed_pix_and_account_duplicate_reference_does_not_settle(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    pix_batch = rows[1:-1]
    account = account_with_references(1, 2, "12345678901200001234", "BANK-2")
    result = pagfor.parse_bb_return(contents(pix_batch, batch(account, number=2), stage="PROCESSAMEN"))
    assert [lot.payments[0].is_settled for lot in result.batches] == [False, False]


def test_pix_return_can_read_a_only_and_authentication(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    a = rows[2]
    item = parse_bb_pix_return(contents(batch(a, z(sequence=2), form="45"), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_b is None and item.raw_z.encode("ascii") == z(sequence=2)
    assert item.authentication is None
    assert not item.is_settled


def test_repeated_pix_b_are_preserved_in_order_by_both_readers(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    first_b = rows[3]
    second_b = first_b[:8] + b"00003" + first_b[13:32] + b"SEGUNDO" + first_b[39:]
    data = contents(batch(rows[2], first_b, second_b, form="45"), stage="PROCESSAMEN")

    for result in (parse_bb_pix_return(data), pagfor.parse_bb_return(data)):
        payment, = result.batches[0].payments
        assert payment.raw_b_complements == (first_b.decode("ascii"), second_b.decode("ascii"))
        # raw_b historicamente expõe o último B, inclusive quando há repetição.
        assert payment.raw_b == second_b.decode("ascii")
        assert not payment.is_settled


def test_pix_z_forces_other_batches_to_manual_review(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    pix_lot = batch(rows[2], rows[3], z(sequence=3), form="45")
    account = account_with_references(1, 2, "PAYER-2", "BANK-2")
    account_lot = batch(account, number=2)
    with_z = pagfor.parse_bb_return(contents(pix_lot, account_lot, stage="PROCESSAMEN"))
    assert [lot.payments[0].is_settled for lot in with_z.batches] == [False, False]
    no_z = pagfor.parse_bb_return(contents(batch(rows[2], rows[3], form="45"), account_lot,
                                            stage="PROCESSAMEN"))
    assert [lot.payments[0].is_settled for lot in no_z.batches] == [False, True]


def test_pix_keeps_unverified_b_and_c_fields_raw_without_interpreting_them(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    c = bytearray(b" " * 240)
    c[:14] = b"0010001300003C"
    c[17:32] = b"NOT-NUMERIC-DAT"
    c[127:147] = b"UNKNOWN PIX CONTENT "
    item = parse_bb_pix_return(contents(batch(rows[2], rows[3], bytes(c), form="45"),
                                        stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_b.encode("ascii") == rows[3]
    assert item.raw_c == (bytes(c).decode("ascii"),)
    assert item.raw_c_complements == item.raw_c
    assert item.ispb is None and item.credited_payment_account is None and item.retentions == ()
    assert not item.is_settled


def test_pix_return_rejects_orphan_or_out_of_sequence_complement(remittance):
    rows = generated_return(remittance, pix("pix@empresa.com"))
    with pytest.raises(ValueError):
        parse_bb_pix_return(contents(batch(rows[3], form="45"), stage="PROCESSAMEN"))
    broken = rows[3][:8] + b"00003" + rows[3][13:]
    with pytest.raises(ValueError):
        parse_bb_pix_return(contents(batch(rows[2], broken, form="45"), stage="PROCESSAMEN"))
