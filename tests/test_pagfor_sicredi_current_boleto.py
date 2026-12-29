from dataclasses import replace
from datetime import datetime

import pytest

from pagfor import SicrediPagForGenerator
from test_pagfor_sicredi import boleto, remittance


@pytest.mark.parametrize(("issuer", "form"), [("748", "30"), ("001", "31")])
def test_current_boleto_layout_and_legacy_are_distinct(remittance, boleto, issuer, form):
    payment = replace(boleto, barcode=issuer + boleto.barcode[3:])
    item = replace(remittance, payments=(payment,))
    generator = SicrediPagForGenerator()
    result = generator.generate(item, boleto_layout="current_089_040")
    assert not result.errors
    header, batch, j, j52, total, trailer = result.content.decode("ascii").splitlines()
    assert header[163:166] == "089"
    assert batch[:17] == "74800011C03" + form + "040 "
    assert j[:61] == "7480001300001J000" + payment.barcode
    assert j52[:19] == "7480001300002J 0052"
    assert total[17:41] == "000004000000000000001225"
    assert trailer[17:29] == "000001000006"
    assert all(len(row) == 240 for row in (header, batch, j, j52, total, trailer))
    legacy = generator.generate(item).content.decode("ascii").splitlines()
    assert legacy[0][163:166] == "082"
    assert legacy[1][13:16] == "042"
    assert legacy[3][13:19] == "J 0152"


def test_current_dynamic_qr_uses_dedicated_form(remittance, boleto):
    location = "pix.exemplo.com.br/qr/Ref123"
    txid = "abc123ABC12345678901234567"
    qr = replace(boleto, barcode="", pix_key=location, pix_txid=txid)
    generator = SicrediPagForGenerator()
    result = generator.generate(replace(remittance, payments=(qr,)), boleto_layout="current_089_040")
    assert not result.errors
    _, batch, j, j52, total, _ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "0347040"
    assert j[17:61] == " " * 44
    assert j52[13:19] == "J 0052"
    assert j52[131:] == location.ljust(79) + txid.ljust(30)
    assert total[17:41] == "000004000000000000001225"
    for pair in ((qr, boleto), (boleto, qr)):
        rejected = generator.generate(replace(remittance, payments=pair), boleto_layout="current_089_040")
        assert rejected.content is None
        assert rejected.errors


def test_current_dynamic_qr_accepts_alphanumeric_cnpj_in_j52_and_cancellation(remittance, boleto):
    payer = replace(boleto.payer, tax_id="12ABC34501DE35")
    beneficiary = replace(boleto.beneficiary, tax_id="12DEF34501AB35")
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123",
                 payer=payer, beneficiary=beneficiary)
    generator = SicrediPagForGenerator()

    for layout in ("legacy_082_042", "current_089_040"):
        original = generator.generate(replace(remittance, payments=(qr,)), boleto_layout=layout)
        assert original.errors == ()
        j52 = original.content.decode("ascii").splitlines()[3]
        assert j52[19:35] == "20" + payer.tax_id
        assert j52[75:91] == "20" + beneficiary.tax_id

    canceled = generator.generate_cancellation(original.content, payer_references=("REF-A",),
                                                last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert canceled.errors == ()
    assert canceled.content.decode("ascii").splitlines()[3] == j52


@pytest.mark.parametrize(("dda", "linked", "field"), [(True, False, "dda"), (False, True, "dda_linked")])
def test_current_boleto_rejects_undocumented_j53(remittance, boleto, dda, linked, field):
    item = replace(remittance, payments=(replace(boleto, dda_linked=linked),))
    result = SicrediPagForGenerator().generate(item, dda=dda, boleto_layout="current_089_040")
    assert result.content is None
    assert result.errors[0].field == field


def test_current_boleto_limit_before_serialization(remittance, boleto, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Limite deveria ser verificado antes da serialização")

    monkeypatch.setattr("pagfor.sicredi._conventional_boleto", unexpected)
    result = SicrediPagForGenerator().generate(replace(remittance, payments=(boleto,) * 10001), boleto_layout="current_089_040")
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_current_boleto_accepts_cancellation_of_its_own_remittance(remittance, boleto):
    generator = SicrediPagForGenerator()
    original = generator.generate(replace(remittance, payments=(boleto,)), boleto_layout="current_089_040")
    result = generator.generate_cancellation(original.content, payer_references=("REF-A",), last_file_sequence=78,
                                             generated_at=datetime(2026, 12, 11))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][13:17] == "J999"
    assert rows[3][13:19] == "J 0052"


def test_current_boleto_rejects_conflicting_profiles(remittance, boleto):
    item = replace(remittance, payments=(boleto,))
    result = SicrediPagForGenerator().generate(item, boleto_layout="current_089_040", account_layout="current_089_045")
    assert result.content is None
    assert result.errors[0].field == "boleto_layout"


def test_multilot_includes_current_boleto_and_qr(remittance, boleto):
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123")
    batches = (remittance, replace(remittance, payments=(boleto,)), replace(remittance, payments=(qr,)))
    result = SicrediPagForGenerator().generate_batches(batches, layout="current_089", channel="internet")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:16] for row in rows if row[7] == "1"] == ["2001045", "0330040", "0347040"]
    assert [row[15:17] for row in rows if row[7] == "3" and row[13:14] == "J" and row[17:19] == "52"] == ["00", "00"]
    assert rows[-1][17:29] == f"{3:06d}{len(rows):06d}"


def test_multilot_rejects_file_record_overflow_before_serializing(remittance, boleto, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Total do arquivo deveria ser verificado antes da serialização")

    monkeypatch.setattr("pagfor.sicredi._conventional_boleto", unexpected)
    batch = replace(remittance, payments=(boleto,) * 10000)
    result = SicrediPagForGenerator().generate_batches((batch,) * 50, layout="current_089", channel="van")
    assert result.content is None
    assert result.errors[0].field == "remittances"
