"""Remessa Multipag de O/N com segmento 5, sem combinações B/W não confirmadas."""

from dataclasses import replace

import pytest

from pagfor import BradescoScheduleInstruction, BradescoSegment5Payment, BradescoTaxSegmentBPayment
import pagfor.bradesco as bradesco
from test_pagfor_bradesco import (
    concession, darf, darf_simples, fgts, gare_sp, generate, gps, remittance, segment5,
)
from test_pagfor_bradesco_tax_segment_b import tax_segment_b


@pytest.mark.parametrize("fixture,form,principal,total_cents", [
    ("concession", "11", "O", 1201),
    ("gps", "17", "N", 12345),
    ("darf", "16", "N", 10108),
    ("darf_simples", "18", "N", 100),
    ("gare_sp", "22", "N", 124287),
])
def test_collection_segment5_preserves_offsets_physical_counts_and_total(
    remittance, segment5, request, fixture, form, principal, total_cents,
):
    payment = request.getfixturevalue(fixture)
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(payment, segment5),)))

    assert result.errors == ()
    header, batch, detail, five, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, detail, five, subtotal, trailer))
    assert batch[:17] == f"23700011C22{form}012 "
    assert [detail[8:14], five[8:14]] == [f"00001{principal}", "000025"]
    assert five[14:17] == " " * 3
    assert five[17:26] == "000000123" and five[26:32] == "091530"
    assert five[32:42] == "0010000200" and five[42:92] == "uso empresa".ljust(50)
    assert five[92:95] == "001" and five[95:110] == "NF-123".ljust(15)
    assert five[110:112] == "A " and five[112:127] == " " * 15
    assert five[127:135] == "01122026" and five[135:] == " " * 105
    assert subtotal[17:41] == "000004" + f"{total_cents:018d}"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("tax_type,form", [("DR", "23"), ("ITCMD", "24")])
def test_gare_segment5_accepts_other_gare_forms(remittance, gare_sp, segment5, tax_type, form):
    payment = replace(gare_sp, tax_type=tax_type)
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(payment, segment5),)))
    assert result.errors == ()
    _, batch, n, five, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[11:13] == form and n[132:134] == form and five[13] == "5"
    assert subtotal[17:41] == "000004" + f"{124287:018d}"


@pytest.mark.parametrize("fixture", ["concession", "gps", "darf", "darf_simples", "gare_sp"])
@pytest.mark.parametrize("field", ["judicial_claimant_name", "judicial_process_number", "judicial_pis_pasep"])
def test_collection_segment5_rejects_judicial_data_without_partial_file(remittance, segment5, request, fixture, field):
    payment = request.getfixturevalue(fixture)
    invalid = replace(segment5, **{field: "123"})
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(payment, invalid),)))

    assert result.content is None
    assert result.errors[0].field == field


def test_tax_segment5_keeps_plain_and_wrapped_items_in_physical_sequence(remittance, gps, segment5):
    second = replace(gps, payer_reference="GPS-02")
    payments = (BradescoSegment5Payment(gps, segment5), second)
    result = generate(replace(remittance, payments=payments))

    assert result.errors == ()
    _, _, first, five, second_n, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in (first, five, second_n)] == ["00001N", "000025", "00003N"]
    assert subtotal[17:41] == "000005" + f"{24690:018d}"
    assert trailer[17:29] == "000001000007"


@pytest.mark.parametrize("fixture", ["concession", "gps", "darf", "darf_simples", "gare_sp"])
def test_collection_segment5_checks_physical_detail_limit_before_formatting(
    remittance, segment5, request, fixture, monkeypatch,
):
    payment = request.getfixturevalue(fixture)
    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 1)
    monkeypatch.setattr(bradesco, "_company_fields", lambda *_: pytest.fail("Formatou cabeçalho antes do limite"))
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(payment, segment5),)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", payment.payer_reference)


@pytest.mark.parametrize("reverse", [False, True])
def test_tax_segment5_rejects_nested_b_without_partial_file(remittance, gps, segment5, reverse):
    wrapped = (BradescoTaxSegmentBPayment(BradescoSegment5Payment(gps, segment5), (tax_segment_b(),))
               if reverse else BradescoSegment5Payment(BradescoTaxSegmentBPayment(gps, (tax_segment_b(),)), segment5))
    result = generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert "segmento B" in result.errors[0].message


def test_collection_segment5_follows_fgts_w1(remittance, fgts, segment5):
    result = generate(replace(remittance, payments=(BradescoSegment5Payment(fgts, segment5),)))
    assert not result.errors, result.errors
    details = [row for row in result.content.decode("ascii").splitlines() if row[7] == "3"]
    assert [row[8:14] for row in details] == ["00001O", "00002W", "000035"]
    assert details[1][14:16] == "19"


def test_collection_segment5_rejects_maintenance_without_partial_file(remittance, gps, segment5):
    original = BradescoSegment5Payment(gps, segment5)
    result = generate(replace(remittance, payments=(BradescoScheduleInstruction(original, "RET-1", "cancel"),)))
    assert result.content is None
    assert result.errors[0].field == "original_payment"


def test_collection_rejects_nested_duplicate_segment5_with_reference(remittance, gps, segment5):
    wrapped = BradescoSegment5Payment(BradescoSegment5Payment(gps, segment5), segment5)
    result = generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("segment_5", "GPS-01")
