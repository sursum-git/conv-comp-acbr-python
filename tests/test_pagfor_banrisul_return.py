import pagfor
import pytest

from test_pagfor_banrisul_account_return import a, batch as account_batch, content, z
from test_pagfor_banrisul_boleto_return import j, supplement
from test_pagfor_banrisul_concession_return import batch as concession_batch, o
from test_pagfor_banrisul_tax_return import batch as tax_batch, n


def test_mixed_financial_batches_keep_order_and_existing_settlement():
    account = account_batch(a(p135="CONTA-01"))
    boleto = account_batch(j(lot=2), supplement(lot=2), z(3, lot=2), form="30", lot=2)
    concession = concession_batch(o(lot=3), lot=3)
    tax = tax_batch(n(lot=4), lot=4)
    payload = content(account, boleto, concession, tax)
    result = pagfor.parse_banrisul_return(payload, production=True, payment_file=True)
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert [batch.number for batch in result.batches] == [1, 2, 3, 4]
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True, False, False]
    for options in ({}, {"production": True}, {"payment_file": True}):
        assert not any(batch.payments[0].is_settled for batch in pagfor.parse_banrisul_return(payload, **options).batches)


@pytest.mark.parametrize("auth1,tracking", [("112345671234561012", "INDICE"),
                                            ("012345671234561012", "OUTRO-INDICE")])
def test_cross_family_authentication_collision_prevents_settlement(auth1, tracking):
    account = account_batch(a(), z(2, tracking=tracking, auth1=auth1))
    boleto = account_batch(j(lot=2), supplement(lot=2), z(3, lot=2), form="30", lot=2)
    assert pagfor.parse_banrisul_account_return(content(account), production=True, payment_file=True).batches[0].payments[0].is_settled
    single_boleto = account_batch(j(), supplement(), z(3), form="30")
    assert pagfor.parse_banrisul_boleto_return(content(single_boleto), production=True, payment_file=True).batches[0].payments[0].is_settled
    result = pagfor.parse_banrisul_return(content(account, boleto), production=True, payment_file=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_pix_remains_for_review_and_invalid_later_lot_is_rejected():
    qr = account_batch(j(), supplement((132, "pix.exemplo.com/cobranca/123")), z(3), form="47")
    parsed = pagfor.parse_banrisul_return(content(qr), production=True, payment_file=True)
    assert parsed.batches[0].payments[0].pix_j52 is not None
    assert not parsed.batches[0].payments[0].is_settled
    unsupported = account_batch(a(lot=2), form="99", lot=2)
    with pytest.raises(ValueError):
        pagfor.parse_banrisul_return(content(account_batch(a()), unsupported), production=True, payment_file=True)


def test_flags_are_explicit_booleans():
    with pytest.raises(TypeError):
        pagfor.parse_banrisul_return(content(account_batch(a())), production="yes", payment_file=True)
