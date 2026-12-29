from datetime import date
from decimal import Decimal

import pytest

import pagfor
from pagfor.banrisul_boleto_return import _payment
from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul_account_return import batch, content, z
from test_pagfor_caixa_boleto_return import barcode


def j(*changes, lot=1, seq=1, bank="041"):
    return record((1, f"041{lot:04}3{seq:05}J000"), (18, barcode(bank)), (62, "PAPELARIA SÃO JOSÉ"),
                  (92, "18122026" + f"{12345:015}" + "0"*30), (145, "10122026" + f"{12345:015}" + "0"*15),
                  (183, "FATURA-10"), (203, "BR123456"), (223, "09"), (231, "00"), *changes)


def supplement(*changes, seq=2, lot=1):
    return record((1, f"041{lot:04}3{seq:05}J 0152"), (20, "1000052998224725JOSÉ CLIENTE"),
                  (76, "2011222333000181PAPELARIA SÃO JOSÉ"), *changes)


def read(*details, form="30", production=True, payment_file=True, **options):
    return pagfor.parse_banrisul_boleto_return(content(batch(*details, form=form, **options)),
                                               production=production, payment_file=payment_file).batches[0].payments[0]


@pytest.mark.parametrize("form,bank", [("30", "041"), ("31", "237"), ("31", "520")])
def test_conventional_boleto_accepts_payer_other_than_agreement_owner(form, bank):
    item = read(j(bank=bank), supplement(), z(3), form=form)
    assert item.is_settled and item.payment_amount == item.title_amount == Decimal("123.45")
    assert item.payment_date == date(2026, 12, 10) and item.due_date == date(2026, 12, 18)
    assert item.beneficiary_name == "PAPELARIA SÃO JOSÉ" and item.j52.payer.name == "JOSÉ CLIENTE"
    assert item.j52.beneficiary.registration_number == "011222333000181" and item.j52.guarantor is None
    assert item.our_number == "BR123456" and item.authentication.tracking_index == "INDICE"
    assert item.raw_j52 == (supplement()[14:].decode("latin-1"),)
    assert item.pix_j52 is None


def test_malformed_guarantor_registration_is_not_treated_as_absent():
    item = read(j(), supplement((132, "0 00000000000000")), z(3))

    assert item.j52.guarantor is not None
    assert not item.is_settled


@pytest.mark.parametrize("details,options", [
    ((j(), supplement(), z(3)), {"production":False}), ((j(), supplement(), z(3)), {"payment_file":False}),
    ((j(), supplement()), {}), ((j((223,"00")), supplement(), z(3)), {}), ((j((231,"BD")), supplement(), z(3)), {}),
    ((j((231,"0000")), supplement(), z(3)), {}), ((j((15,"999")), supplement(), z(3)), {}),
    ((j((22,"0")), supplement(), z(3)), {}), ((j((92,"19122026")), supplement(), z(3)), {}),
    ((j((100,"0"*15)), supplement(), z(3)), {}), ((j((183,"---".ljust(20))), supplement(), z(3)), {}),
    ((j((145,"12122026")), supplement(), z(3)), {}), ((j(bank="341"), supplement(), z(3)), {}),
    ((j(), supplement((16,"00")), z(3)), {}), ((j(), supplement((20," "*56)), z(3)), {}),
    ((j(), supplement((21,"000052998224726")), z(3)), {}), ((j(), supplement((92,"OUTRO")), z(3)), {}),
    ((j(), supplement((132,"1")), z(3)), {}), ((j(), supplement((188,"X")), z(3)), {}),
    ((j((62,"0".ljust(30))), supplement((92,"0".ljust(40))), z(3)), {}),
    ((j(), supplement(), z(3, auth1="012345676543211012")), {}),
    ((j(), supplement(), z(3, auth2="202600000012344")), {}), ((j(), supplement(), z(3, codes="BD")), {}),
    ((j(), supplement(), z(3, auth1="000045671234561012")), {}),
    ((j(), supplement(), z(3, auth1="012300001234561012")), {}), ((j(), supplement(), z(3, codes="0000")), {}),
    ((j(), supplement(), z(3, auth1="012345671234561112")), {}),
    ((j(), supplement(), z(3, auth2="202500000012345")), {}),
    ((j(), supplement(), z(3)), {"total":12344}), ((j(), supplement(), z(3)), {"head":"BD"}),
])
def test_requires_complete_identity_financials_and_receipt(details, options):
    item = read(*details, **options)
    assert not item.is_settled and item.sequence == 1 and item.barcode == details[0][17:61].decode("ascii")


def test_qr_boleto_return_exposes_its_only_pix_j52_for_manual_review():
    pix_j52 = supplement((132, "pix.exemplo.com/cobranca/123"), (211, "TXID-BANRI-123"))

    item = read(j(), pix_j52, z(3), form="47")

    assert not item.is_settled
    assert item.j52 is None
    assert item.raw_j52 == (pix_j52[14:].decode("latin-1"),)
    assert isinstance(item.pix_j52, pagfor.BanrisulBoletoReturnPixJ52)
    assert item.pix_j52.sequence == 2
    assert item.pix_j52.payer.name == "JOSÉ CLIENTE"
    assert item.pix_j52.beneficiary.name == "PAPELARIA SÃO JOSÉ"
    assert item.pix_j52.pix_key == "pix.exemplo.com/cobranca/123"
    assert item.pix_j52.pix_txid == "TXID-BANRI-123"


def test_qr_boleto_return_exposes_an_empty_optional_pix_txid():
    pix_j52 = supplement((132, "pix.exemplo.com/cobranca/123"))

    item = read(j(), pix_j52, form="47")

    assert item.pix_j52.pix_key == "pix.exemplo.com/cobranca/123"
    assert item.pix_j52.pix_txid == ""
    assert not item.is_settled


def test_qr_boleto_return_rejects_a_second_j52():
    with pytest.raises(ValueError, match="exatamente um J52 Pix"):
        read(j(), supplement(), supplement(seq=3), z(4), form="47")


def test_qr_boleto_return_rejects_j53():
    j53 = record((1, "0410001300003J 0153"), (20, "EXTRA"))

    with pytest.raises(ValueError, match="não aceita J53"):
        read(j(), supplement(), j53, z(4), form="47")


def test_qr_boleto_return_rejects_duplicate_z():
    with pytest.raises(ValueError):
        _payment([line.decode("latin-1") for line in (j(), supplement(), z(3), z(4))], "47", False, None)


def test_qr_boleto_return_rejects_z_before_j52():
    with pytest.raises(ValueError):
        _payment([line.decode("latin-1") for line in (j(), z(2), supplement(seq=3))], "47", False, None)


@pytest.mark.parametrize("form,bank", [("30", "041"), ("31", "237")])
def test_hybrid_pix_and_unknown_j53_preserved_for_review(form, bank):
    qr = supplement((132, "pix.exemplo.com/cobranca"), (211, "TXID-123"), seq=3)
    item = read(j(bank=bank), supplement(), qr, z(4), form=form)
    assert not item.is_settled and item.j52 is not None and "pix.exemplo.com" in item.raw_j52[1]
    assert item.pix_j52.sequence == 3
    assert item.pix_j52.pix_key == "pix.exemplo.com/cobranca"
    assert item.pix_j52.pix_txid == "TXID-123"
    unknown = read(j(), supplement(), record((1,"0410001300003J 0153"), (20,"EXTRA")), z(4))
    assert not unknown.is_settled and "EXTRA" in unknown.raw_j53


@pytest.mark.parametrize("receipt2", [
    z(3, lot=2, auth1="111122226543211012"), z(3, lot=2, tracking="OUTRO"),
])
def test_duplicate_tracking_or_authentication_blocks_both_lots(receipt2):
    first = batch(j(), supplement(), z(3), form="30")
    second_number = "BR"+receipt2[63:69].decode("ascii")
    second = batch(j((183,"OUTRA".ljust(20)), (203,second_number), lot=2, bank="237"), supplement(lot=2),
                   receipt2, form="31", lot=2)
    result = pagfor.parse_banrisul_boleto_return(content(first,second), production=True, payment_file=True)
    assert [lot.payments[0].is_settled for lot in result.batches] == [False, False]


@pytest.mark.parametrize("reference,number,bank,expected", [
    ("FATURA-11", "BR654321", "237", True), ("FATURA-10", "BR654321", "237", False),
    ("FATURA-11", "BR123456", "237", False), ("FATURA-11", "BR654321", "041", False),
])
def test_distinct_payments_and_duplicate_boleto_references(reference, number, bank, expected):
    first = batch(j(), supplement(), z(3), form="30")
    second = batch(j((183,reference.ljust(20)), (203,number), bank=bank, lot=2), supplement(lot=2),
                   z(3, lot=2, tracking="INDICE-2", auth1="45678901"+number[-6:]+"1012"),
                   lot=2, form="30" if bank=="041" else "31")
    result = pagfor.parse_banrisul_boleto_return(content(first,second), production=True, payment_file=True)
    assert [lot.payments[0].is_settled for lot in result.batches] == [expected, expected]


@pytest.mark.parametrize("file_indicator", ["message", "occurrence", "clock", "name"])
def test_bank_file_controls_keep_details_for_review(file_indicator):
    lot = batch(j(), supplement(), z(3), form="30")
    data = content(lot, message="CRITICA" if file_indicator == "message" else "",
                   codes="0000" if file_indicator == "occurrence" else "")
    if file_indicator == "clock":
        data = data[:151] + b"241201" + data[157:]
    if file_indicator == "name":
        data = data[:72] + b"OUTRO".ljust(30) + data[102:]
    result = pagfor.parse_banrisul_boleto_return(data, production=True, payment_file=True)
    item, = result.batches[0].payments
    assert item.j52.payer.name == "JOSÉ CLIENTE" and not item.is_settled


@pytest.mark.parametrize("details,opts", [((j(), z(2)), {}), ((j(), supplement(seq=3)), {}),
                                            ((supplement(seq=1),), {}), ((j(), supplement(),z(3),supplement(seq=4)), {}),
                                            ((j(),supplement()),{"version":"046"}), ((j(),supplement()),{"form":"45"})])
def test_rejects_incomplete_or_misordered_groups(details, opts):
    with pytest.raises(ValueError):
        read(*details, **opts)
