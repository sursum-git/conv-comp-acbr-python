import pytest

from pagfor import parse_itau_account_return, parse_itau_return
from pagfor_bb_return_fixtures import record
from test_pagfor_itau_account_return import a, change, file, lot, z


def pix_a(model="04"):
    return change(change(a(), 18, "009"), 113, model)


def pix_b():
    return record((1, "3410001300001B01 "), (18, "212345678000195"),
                  (33, "TXID-EXEMPLO"), (63, "PAGAMENTO"), (128, "+5511999999999"), (231, "00"))


def test_key_pix_exposes_b_and_remains_manual_even_in_production():
    raw = pix_b()
    content = file(lot(pix_a(), raw, z(), form="45"))
    for parse in (parse_itau_account_return, parse_itau_return):
        payment = parse(content, production=True).batches[0].payments[0]
        assert not payment.is_settled
        assert payment.pix.initiation == "01"
        assert payment.pix_transfer_type == "04"
        assert payment.raw_pix_a == pix_a()[14:].decode()
        assert payment.pix.registration_number == "12345678000195"
        assert payment.pix.transaction_id == "TXID-EXEMPLO"
        assert payment.pix.message == "PAGAMENTO"
        assert payment.pix.key == "+5511999999999"
        assert payment.pix.occurrences == ("00",)
        assert payment.pix.raw_segment == raw[14:].decode()
        assert payment.authentication.code == "A" * 64


@pytest.mark.parametrize("model", ["01", "04"])
def test_return_without_b_is_preserved_for_review(model):
    payment = parse_itau_account_return(file(lot(pix_a(model), form="45"))).batches[0].payments[0]
    assert payment.pix is None and not payment.is_settled


@pytest.mark.parametrize("details", [(pix_a(), pix_b(), pix_b()), (pix_a(), z(), pix_b())])
def test_pix_rejects_duplicate_or_misordered_b(details):
    with pytest.raises(ValueError, match="duplicado ou fora de ordem"):
        parse_itau_return(file(lot(*details, form="45")), production=True)


def test_mixed_pix_and_non_pix_never_settles_other_payments():
    first = lot(a())
    pix = [change(row, 4, "0002") for row in lot(pix_a(), pix_b(), form="45")]
    result = parse_itau_return(file(first, pix), production=True)
    assert not any(batch.payments[0].is_settled for batch in result.batches)
