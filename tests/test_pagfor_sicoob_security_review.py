"""Ocorrência Sicoob BS em retornos de transferências."""

import pagfor

from test_pagfor_sicoob_account_return import a, b, batch, contents, payment, pix_b


def test_bs_identifies_statement_review_without_automatic_settlement():
    item = payment(a((231, "BS")), b())
    assert item.occurrences == ("BS",)
    assert item.requires_statement_review is True
    assert item.is_settled is False

    mixed = pagfor.parse_sicoob_return(contents(batch(a((231, "00BS")), b())), production=True)
    item = mixed.batches[0].payments[0]
    assert item.occurrences == ("00", "BS")
    assert item.requires_statement_review is True
    assert item.is_settled is False


def test_pix_and_confirmed_transfer_are_not_classified_as_bs_review():
    ordinary = payment(a(), b())
    assert ordinary.is_settled is True
    assert ordinary.requires_statement_review is False

    pix = payment(a((18, "009756"), (231, "BS")), pix_b(), form="45")
    assert pix.occurrences == ("BS",)
    assert pix.requires_statement_review is False
    assert pix.is_settled is False

    payroll = payment(a((231, "BS")), b(), service="30", header=((103, "FOLHA".ljust(40)),))
    assert payroll.occurrences == ("BS",)
    assert payroll.requires_statement_review is False
    assert payroll.is_settled is False
