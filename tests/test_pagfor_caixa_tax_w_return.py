"""Retorno W tributário Caixa com compatibilidade ACBr explícita."""

import pagfor
import pytest

from test_pagfor_caixa_account_return import a, b, batch as account_batch
from test_pagfor_caixa_concession_return import batch, content, w, z
from test_pagfor_caixa_darj_return import n8
from test_pagfor_caixa_tax_return import file, n, n4, n567


@pytest.mark.parametrize("form", ["16", "17"])
def test_federal_tax_w_is_opt_in_and_never_settled(form):
    first_w, second_w = w(2, complement="PRIMEIRO"), w(3, complement="SEGUNDO")
    payload = file(n(form=form), first_w, second_w, z(4), form=form)
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(payload, production=True)

    payment, = pagfor.parse_caixa_tax_return(
        payload, production=True, acbr_w_compatibility=True,
    ).batches[0].payments
    assert payment.raw_w_complements == (first_w.decode("latin-1"), second_w.decode("latin-1"))
    assert payment.authentication.sequence == 4
    assert payment.is_settled is False

    plain = pagfor.parse_caixa_tax_return(
        file(n(form=form), z(), form=form), production=True, acbr_w_compatibility=True,
    ).batches[0].payments[0]
    assert plain.raw_w_complements == () and plain.is_settled


@pytest.mark.parametrize(("form", "detail"), [("21", n8()), ("22", n4()), ("25", n567())])
def test_acbr_w_is_preserved_in_structural_tax_returns(form, detail):
    complement = w()
    payment, = pagfor.parse_caixa_tax_return(
        file(detail, complement, form=form), acbr_w_compatibility=True,
    ).batches[0].payments
    assert payment.raw_w_complements == (complement.decode("latin-1"),)
    assert payment.is_settled is False


def test_mixed_return_associates_w_only_with_its_tax_payment():
    account = account_batch(a(), b())
    first = n(lot=2, p18="29".ljust(20))
    second = n(sequence=4, lot=2, p18="30".ljust(20))
    complement = w(2, lot=2)
    tax = batch(first, complement, z(3, lot=2), second, z(5, lot=2), lot=2, form="16", total=24690)
    result = pagfor.parse_caixa_return(content(account, tax), production=True, acbr_w_compatibility=True)
    assert result.batch_types == ("account", "tax")
    first_payment, second_payment = result.batches[1].payments
    assert first_payment.raw_w_complements == (complement.decode("latin-1"),)
    assert second_payment.raw_w_complements == ()
    assert not first_payment.is_settled
    assert result.batches[0].payments[0].is_settled


def test_acbr_w_rejects_orphans_invalid_order_and_nonboolean_option():
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(w(1)), acbr_w_compatibility=True)
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(n(), z(), w(3)), acbr_w_compatibility=True)
    with pytest.raises(TypeError):
        pagfor.parse_caixa_tax_return(file(n()), acbr_w_compatibility="yes")
    with pytest.raises(TypeError):
        pagfor.parse_caixa_return(file(n()), acbr_w_compatibility="yes")
