"""Campos SEFAZ-SP opcionais no segmento 5 Bradesco."""

from dataclasses import replace

import pytest

from pagfor import BradescoPagForGenerator, BradescoSegment5, BradescoSegment5Payment
from pagfor.models import BradescoTaxSegment5Data
from test_pagfor_bradesco import darf, darf_simples, gare_sp, gps, remittance  # noqa: F401
from test_pagfor_bradesco_vehicle_taxes import _remittance, dpvat, ipva, licensing  # noqa: F401


def test_gare_segment5_preserves_sefaz_fields_and_totals(remittance, gare_sp):
    data = BradescoTaxSegment5Data(
        version="001", effective_time="142536", revenue_code="0462", municipality_code="12",
        license_plate="ABC1D23", aiim_number="123", active_debt="456", exercise="2026",
        single_installment="COTA-1",
    )
    guide = replace(remittance, payments=(BradescoSegment5Payment(gare_sp, BradescoSegment5(tax_data=data)),))
    result = BradescoPagForGenerator().generate(guide)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 6 and all(len(row) == 240 for row in rows)
    detail, extra = rows[2:4]
    assert detail[13] == "N" and extra[13] == "5"
    assert extra[135:138] == "001"
    assert extra[138:144] == "142536"
    assert extra[144:150] == "0462  "
    assert extra[150:154] == "0012"
    assert extra[154:161] == "ABC1D23"
    assert extra[161:170] == "000000123"
    assert extra[170:183] == "0000000000456"
    assert extra[183:187] == "2026"
    assert extra[187:197] == "COTA-1    "
    assert extra[197:240] == " " * 43
    assert rows[4][17:23] == "000004" and rows[4][23:41] == "000000000000124287"


def test_omitted_tax_data_keeps_existing_segment_bytes(remittance, gare_sp):
    generator = BradescoPagForGenerator()
    guide = replace(remittance, payments=(BradescoSegment5Payment(gare_sp, BradescoSegment5(debit_list="123")),))
    old = generator.generate(guide)
    assert not old.errors
    assert old.content.splitlines()[3][135:230] == b" " * 95


def test_explicit_acbr_profile_preserves_text_and_numeric_default_rejects_it(remittance, gare_sp):
    generator = BradescoPagForGenerator()
    data = BradescoTaxSegment5Data(aiim_number="AIIM-1", active_debt="DIV-2", license_plate="abc1d23")
    guide = lambda value: replace(remittance, payments=(BradescoSegment5Payment(gare_sp, BradescoSegment5(tax_data=value)),))
    assert generator.generate(guide(data)).errors[0].field == "tax_data.aiim_number"
    result = generator.generate(guide(replace(data, serialization="acbr_compatibility")))
    assert not result.errors
    segment = result.content.splitlines()[3]
    assert segment[154:161] == b"abc1d23"
    assert segment[161:170] == b"AIIM-1   "
    assert segment[170:183] == b"DIV-2        "


@pytest.mark.parametrize("fixture", ["gps", "darf", "darf_simples"])
def test_federal_guides_require_explicit_acbr_profile(remittance, request, fixture):
    guide = request.getfixturevalue(fixture)
    generator = BradescoPagForGenerator()
    data = BradescoTaxSegment5Data(aiim_number="AIIM-1")
    build = lambda value: replace(remittance, payments=(BradescoSegment5Payment(guide, BradescoSegment5(tax_data=value)),))
    assert generator.generate(build(data)).errors[0].field == "tax_data"
    result = generator.generate(build(replace(data, serialization="acbr_compatibility")))
    assert not result.errors
    assert result.content.splitlines()[3][161:170] == b"AIIM-1   "


@pytest.mark.parametrize("fixture,form", [("ipva", b"25"), ("dpvat", b"27"), ("licensing", b"26")])
def test_vehicle_guides_support_segment5_in_explicit_acbr_profile(request, fixture, form):
    guide = request.getfixturevalue(fixture)
    data = BradescoTaxSegment5Data(aiim_number="AIIM-1", serialization="acbr_compatibility")
    payment = BradescoSegment5Payment(guide, BradescoSegment5(tax_data=data))
    generator = BradescoPagForGenerator()
    assert generator.generate(_remittance(payment)).errors
    result = generator.generate(_remittance(payment), tax_profile="febraban_compatibility")
    assert not result.errors
    rows = result.content.splitlines()
    assert rows[1][11:13] == form
    assert rows[2][8:14] == b"00001N" and rows[3][8:14] == b"000025"
    assert rows[3][161:170] == b"AIIM-1   "
    assert rows[4][17:41] == b"000004000000000000012345"
    assert rows[5][17:29] == b"000001000006"


def test_vehicle_profile_rejects_segment5_without_explicit_acbr_tax_data(ipva):
    data = BradescoTaxSegment5Data(aiim_number="123")
    payment = BradescoSegment5Payment(ipva, BradescoSegment5(tax_data=data))
    result = BradescoPagForGenerator().generate(_remittance(payment), tax_profile="febraban_compatibility")
    assert result.content is None and result.errors[0].field == "tax_data.serialization"


def test_vehicle_mixed_details_keep_sequence_and_sum_only_guides(ipva):
    data = BradescoTaxSegment5Data(aiim_number="AIIM-1", serialization="acbr_compatibility")
    extra = BradescoSegment5Payment(replace(ipva, payer_reference="IPVA-002"), BradescoSegment5(tax_data=data))
    remittance = replace(_remittance(ipva), payments=(ipva, extra))
    result = BradescoPagForGenerator().generate(remittance, tax_profile="febraban_compatibility")
    assert not result.errors
    rows = result.content.splitlines()
    assert [row[8:14] for row in rows[2:5]] == [b"00001N", b"00002N", b"000035"]
    assert rows[5][17:41] == b"000005000000000000024690"


@pytest.mark.parametrize("data,field", [
    (BradescoTaxSegment5Data(effective_time="246000"), "tax_data.effective_time"),
    (BradescoTaxSegment5Data(municipality_code="A"), "tax_data.municipality_code"),
    (BradescoTaxSegment5Data(aiim_number="1234567890"), "tax_data.aiim_number"),
    (BradescoTaxSegment5Data(serialization="desconhecido", aiim_number="1"), "tax_data.serialization"),
    (BradescoTaxSegment5Data(), "tax_data"),
])
def test_invalid_tax_data_rejects_file(remittance, gare_sp, data, field):
    guide = replace(remittance, payments=(BradescoSegment5Payment(gare_sp, BradescoSegment5(tax_data=data)),))
    result = BradescoPagForGenerator().generate(guide)
    assert result.content is None and result.errors[0].field == field


def test_tax_data_rejected_for_non_gare_without_discarding(remittance):
    payment, = remittance.payments
    details = BradescoSegment5(tax_data=BradescoTaxSegment5Data(revenue_code="0462"))
    result = BradescoPagForGenerator().generate(replace(remittance, payments=(BradescoSegment5Payment(payment, details),)))
    assert result.content is None and result.errors[0].field == "tax_data"
