"""W informativo do escritor ACBr Itaú, com retorno apenas para conferência."""

from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_itau import concession, generate as generate_payment, remittance
from test_pagfor_itau_tributos import GPS, GARE, generate as generate_taxes, tax_segment_b
from test_pagfor_itau_account_return import b, file, z
from test_pagfor_itau_boleto_tax_return import batch as tax_batch, darf
from test_pagfor_itau_concession_return import batch as concession_batch, o


def test_tax_w_follows_n_without_changing_totals():
    wrapper = pagfor.ItauInformativeWPayment(GPS, (("Primeira", "Segunda"), ("",)))
    result = generate_taxes(wrapper, GPS)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001N", "00001W", "00001W", "00002N"]
    assert rows[3][14:176] == "  " + "Primeira".ljust(40) + "Segunda".ljust(40) + " " * 80
    assert rows[4][14:] == " " * 226
    plain = generate_taxes(GPS, GPS).content.decode("ascii").splitlines()
    assert rows[-2][17:23] == "000006" and rows[-2][23:] == plain[-2][23:]
    assert rows[-1][17:29] == "000001000008"


def test_w_follows_b_in_tax_remittance_and_return():
    guide = pagfor.ItauTaxSegmentBPayment(GPS, (tax_segment_b(),))
    result = generate_taxes(pagfor.ItauInformativeWPayment(guide, (("Complemento",),)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001N", "00001B", "00001W"]
    w = record((1, "3410001300001W"), (17, "INFORMACAO"))
    content = file(tax_batch(darf(), b(), w, z(), form="16", totals=(12000, 0, 345, 12345)))
    item = pagfor.parse_itau_tax_return(content, production=True, acbr_w_compatibility=True).batches[0].payments[0]
    assert item.raw_b_complements and item.raw_w_complements == (w.decode("ascii"),) and not item.is_settled


def test_w_preserves_existing_gare_messages():
    guide = replace(GARE, receipt_messages=("Guia",))
    result = generate_taxes(pagfor.ItauInformativeWPayment(guide, (("Extra",),)))
    assert not result.errors
    assert [row[13] for row in result.content.decode("ascii").splitlines()[2:-2]] == ["N", "W", "W"]


def test_concession_w_mixed_payments_and_atomic_validation(remittance, concession):
    entry = pagfor.ItauInformativeWPayment(concession, (("Dados",),))
    result = generate_payment(replace(remittance, payments=(entry, concession)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001O", "00001W", "00002O"]
    result = generate_payment(replace(remittance, payments=(entry, replace(entry, information=()))))
    assert result.content is None and result.errors[0].field == "information"


def test_return_w_opt_in_preserves_segments_and_never_settles():
    w1 = record((1, "3410001300001W"), (17, "INFORMACAO"))
    w2 = record((1, "3410001300001W"), (17, "OUTRA"))
    groups = ((pagfor.parse_itau_tax_return, tax_batch(darf(), w1, w2, z(), form="16", totals=(12000, 0, 345, 12345))),
              (pagfor.parse_itau_concession_return, concession_batch(o(), w1, w2, z())))
    for reader, group in groups:
        content = file(group)
        with pytest.raises(ValueError):
            reader(content, production=True)
        payment = reader(content, production=True, acbr_w_compatibility=True).batches[0].payments[0]
        assert payment.raw_w_complements == (w1.decode("ascii"), w2.decode("ascii")) and not payment.is_settled
        mixed = pagfor.parse_itau_return(content, production=True, acbr_w_compatibility=True)
        assert mixed.batches[0].payments[0].raw_w_complements == (w1.decode("ascii"), w2.decode("ascii"))


def test_w_after_z_is_rejected():
    w = record((1, "3410001300001W"), (17, "INFORMACAO"))
    content = file(concession_batch(o(), z(), w))
    with pytest.raises(ValueError):
        pagfor.parse_itau_concession_return(content, acbr_w_compatibility=True)
