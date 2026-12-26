import pytest

import pagfor
from pagfor_bb_return_fixtures import contents, z
from test_pagfor_bb_account_return import account, account_with_references, batch as account_batch
from test_pagfor_bb_boleto_tax_return import boleto, j52, lot as fiscal_batch, tax
from test_pagfor_bb_concession_return import lot as concession_batch, payment as concession


def refs(row, offset, bank_offset, payer, bank):
    return row[:offset] + payer.encode().ljust(20) + row[offset + 20:bank_offset] + bank.encode().ljust(20) + row[bank_offset + 20:]


def lots():
    a = account_batch(account_with_references(1, 1, "A-PAYER", "A-BANK"))
    j = fiscal_batch(refs(boleto(batch=2), 182, 202, "J-PAYER", "J-BANK"), j52(batch=2), number=2)
    o = concession_batch(refs(concession(batch=3), 122, 142, "O-PAYER", "O-BANK"), batch=3)
    n = fiscal_batch(refs(tax(batch=4), 17, 37, "N-PAYER", "N-BANK"), number=4, form="16")
    return a, j, o, n


def test_mixed_return_preserves_family_payments_and_processing_rules():
    result = pagfor.parse_bb_return(contents(*lots(), stage="PROCESSAMEN"))
    assert result.kind == "PROCESSAMEN"
    assert [batch.number for batch in result.batches] == [1, 2, 3, 4]
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True, True, True]
    assert not any(batch.payments[0].is_settled for batch in pagfor.parse_bb_return(contents(*lots(), stage="PREVIA")).batches)


@pytest.mark.parametrize("field", ["payer", "bank", "authentication", "protocol"])
def test_identifiers_duplicated_across_families_prevent_settlement(field):
    a = account_with_references(1, 1, "PAYER-A", "BANK-A")
    o = refs(concession(batch=2), 122, 142, "PAYER-O", "BANK-O")
    a_z = z(batch=1)
    o_z = bytearray(z(batch=2))
    if field == "payer":
        o = refs(o, 122, 142, "PAYER-A", "BANK-O")
    elif field == "bank":
        o = refs(o, 122, 142, "PAYER-O", "BANK-A")
    else:
        o_z[14:78] = b"B" * 64
        o_z[78:103] = b"Q" * 25
        if field == "authentication":
            o_z[14:78] = b"A" * 64
        else:
            o_z[78:103] = b"P" * 25
    result = pagfor.parse_bb_return(contents(account_batch(a, a_z), concession_batch(o, bytes(o_z), batch=2), stage="PROCESSAMEN"))
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_barcode_collision_across_boleto_batches_remains_for_review():
    one = fiscal_batch(refs(boleto(), 182, 202, "J1", "B1"), j52())
    two = fiscal_batch(refs(boleto(batch=2), 182, 202, "J2", "B2"), j52(batch=2), number=2)
    result = pagfor.parse_bb_return(contents(one, two, stage="PROCESSAMEN"))
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_j_marker_requires_a_boleto_or_concession_batch():
    a, j, _, _ = lots()
    result = pagfor.parse_bb_return(contents(a, j))
    assert result.kind == "PROCESSAMEN"
    assert not result.batches[0].payments[0].is_settled
    assert result.batches[1].payments[0].is_settled
    with pytest.raises(ValueError):
        pagfor.parse_bb_return(contents(a))


def test_j_marker_keeps_tax_for_manual_review():
    a, j, o, n = lots()
    result = pagfor.parse_bb_return(contents(a, j, o, n))
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, True, True, False]


def test_rejects_pix_transfer_45_and_invalid_later_batch():
    a, j, _, _ = lots()
    a45 = account_batch(account(), form="45")
    with pytest.raises(ValueError):
        pagfor.parse_bb_return(contents(a45, stage="PROCESSAMEN"))
    bad = list(j)
    bad[0] = bad[0][:9] + b"99" + bad[0][11:]
    with pytest.raises(ValueError):
        pagfor.parse_bb_return(contents(a, bad, stage="PROCESSAMEN"))
