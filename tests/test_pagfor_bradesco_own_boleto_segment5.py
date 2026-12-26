from dataclasses import replace

import pytest

import pagfor.bradesco as bradesco
from pagfor import BradescoSegment5Payment
from test_pagfor_bradesco import boleto, generate, remittance, segment5


@pytest.mark.parametrize("dda", [False, True])
def test_own_boleto_segment5_follows_j52_and_optional_j53(remittance, boleto, segment5, dda):
    wrapped = BradescoSegment5Payment(boleto, segment5)
    result = generate(replace(remittance, payments=(wrapped,)), dda=dda)
    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2030040 "
    assert [detail[13:19] for detail in details] == (
        ["J00023", "J 0052", "J 0053", "5   00"] if dda else ["J00023", "J 0052", "5   00"]
    )
    assert [detail[8:13] for detail in details] == [f"{number:05d}" for number in range(1, len(details) + 1)]
    five = details[-1]
    assert five[17:42] == "0000001230915300010000200"
    assert five[127:135] == "01122026" and five[135:230] == " " * 95
    assert subtotal[17:41] == ("000006000000000000001685" if dda else "000005000000000000001685")
    assert trailer[17:29] == ("000001000008" if dda else "000001000007")


def test_own_boleto_segment5_rejects_judicial_data(remittance, boleto, segment5):
    wrapped = BradescoSegment5Payment(boleto, replace(segment5, judicial_claimant_name="Pessoa"))
    result = generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert result.errors[0].field == "judicial_claimant_name"


def test_boleto_segment5_still_rejects_pix_qr(remittance, boleto, segment5):
    pix = replace(boleto, pix_key="pix@example.com")
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(pix, segment5),)))
    assert result.content is None
    assert result.errors[0].field == "payment"


def test_own_boleto_segment5_keeps_batch_homogeneous(remittance, boleto, segment5):
    own = BradescoSegment5Payment(boleto, segment5)
    external = BradescoSegment5Payment(replace(boleto, barcode="341" + boleto.barcode[3:]), segment5)
    result = generate(replace(remittance, payments=(own, external)))
    assert result.content is None
    assert result.errors[0].field == "barcode"


def test_own_boleto_segment5_counts_physical_limit(remittance, boleto, segment5, monkeypatch):
    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 2)
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(boleto, segment5),)))
    assert result.content is None
    assert result.errors[0].field == "payments"
