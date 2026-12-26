import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul_account_return import a, b, batch, content, read, z


def institution_batch(*rows, form="03", service="23"):
    group = batch(*rows, form=form)
    group[0] = group[0][:9] + service.encode("ascii") + group[0][11:]
    return group


def institution_c(seq=3, value="00000000000000123456"):
    return record((1, f"04100013{seq:05d}C"), (128, value))


@pytest.mark.parametrize("production,payment_file", [(True, True), (False, True), (True, False)])
def test_service_23_reads_a_b_c_without_automatic_settlement(production, payment_file):
    c = institution_c()
    result = read(content(institution_batch(a(), b(), c)), production=production, payment_file=payment_file)
    group, = result.batches
    item, = group.payments
    assert (group.service, group.form) == ("23", "03")
    assert item.payer_reference == "NF-123" and item.beneficiary_document == "00012345678901"
    assert item.replacement_account.payment_account == "00000000000000123456"
    assert item.replacement_account.raw_complement == c[14:].decode("latin-1")
    assert item.is_settled is False


@pytest.mark.parametrize("rows", [(a(),), (a(), b()), (a(), institution_c(2)),
                                   (a(), b(), institution_c(), z(4))])
def test_service_23_accepts_return_without_optional_complements(rows):
    item, = read(content(institution_batch(*rows))).batches[0].payments
    assert item.is_settled is False


@pytest.mark.parametrize("service,form", [("23", "01"), ("23", "31"), ("22", "03")])
def test_unknown_service_or_form_remains_rejected(service, form):
    with pytest.raises(ValueError):
        read(content(institution_batch(a(), form=form, service=service)))


def test_existing_service_20_remains_distinguishable():
    group, = read(content(batch(a()))).batches
    assert (group.service, group.form) == ("20", "01")
    assert group.payments[0].is_settled is True


def test_service_23_rejects_unordered_complements():
    with pytest.raises(ValueError):
        read(content(institution_batch(a(), institution_c(2), b(3))))


@pytest.mark.parametrize("authentication", [False, True])
def test_service_23_pix_b05_exposes_account_type_and_payment_account(authentication):
    pix_b = record((1, "0410001300002B05 "), (18, "100012345678901"),
                   (33, "PIX-ID"), (68, "02"), (233, "01234567"))
    c = institution_c()
    rows = (a(p18="009000"), pix_b, c, z(4)) if authentication else (a(p18="009000"), pix_b, c)
    group, = read(content(institution_batch(*rows, form="45"))).batches
    item, = group.payments
    assert (group.service, group.form) == ("23", "45")
    assert (item.pix_initiation, item.pix_txid, item.pix_account_type, item.ispb) == ("05", "PIX-ID", "02", "01234567")
    assert item.replacement_account.payment_account == "00000000000000123456"
    assert (item.authentication is not None) is authentication
    assert item.is_settled is False


def test_service_20_pix_b05_retains_account_type_and_remains_manual():
    pix_b = record((1, "0410001300002B05 "), (18, "100012345678901"), (68, "02"))
    item, = read(content(batch(a(), pix_b, form="45"))).batches[0].payments
    assert item.pix_initiation == "05" and item.pix_account_type == "02"
    assert item.is_settled is False
