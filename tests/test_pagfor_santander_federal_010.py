from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import boleto, darf, darf_simples, gps, remittance
from test_pagfor_santander_conventional_segment_b import conventional_b


PROFILE = "santander_010"


def generate_010(remittance):
    return pagfor.SantanderPagForGenerator().generate(remittance, federal_tax_profile=PROFILE)


@pytest.mark.parametrize("contributor_type,document,kind", [
    ("CPF", "52998224725", "01"), ("CNPJ", "11222333000181", "02"),
    ("NIT_PIS_PASEP", "12345678901", "03"), ("CEI", "12345678901", "04"),
    ("NB", "12345678901", "06"), ("TITLE", "12345678901", "07"),
    ("DEBCAD", "12345678901", "08"), ("REFERENCE", "12345678901", "09"),
])
@pytest.mark.parametrize("with_b", [False, True])
def test_gps_010_writes_numeric_revenue_and_n003_types(remittance, gps, contributor_type, document, kind, with_b):
    guide = replace(gps, contributor_type=contributor_type, contributor_id=document)
    payment = pagfor.SantanderConventionalSegmentBPayment(guide, (conventional_b(government_unit_code=0),)) if with_b else guide
    result = generate_010(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    n = details[0]
    assert batch[:17] == "03300011C2217010 "
    assert n[:17] == "0330001300001N000"
    assert n[110:140] == "002100" + kind + document.zfill(14) + "17" + "122026"
    assert n[140:185] == "000000000010025000000000000075000000000000100"
    assert n[95:110] == "000000000010200" and n[185:230] == " " * 45
    assert [detail[13] for detail in details] == (["N", "B"] if with_b else ["N"])
    if with_b:
        assert details[1][8:14] == "00002B" and details[1][225:230] == "00000"
    assert subtotal[17:41] == ("000004" if with_b else "000003") + "000000000000010200"
    assert trailer[17:29] == ("000001000006" if with_b else "000001000005")


@pytest.mark.parametrize("tax_id,kind", [("52998224725", "01"), ("11222333000181", "02")])
@pytest.mark.parametrize("with_b", [False, True])
def test_darf_010_uses_six_digit_revenue_and_santander_taxpayer_codes(remittance, darf, tax_id, kind, with_b):
    guide = replace(darf, taxpayer_tax_id=tax_id)
    payment = pagfor.SantanderConventionalSegmentBPayment(guide, (conventional_b(government_unit_code=0),)) if with_b else guide
    result = generate_010(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    n = details[0]
    assert batch[:17] == "03300011C2216010 "
    assert n[110:142] == "000561" + kind + tax_id.zfill(14) + "16" + "01112026"
    assert n[142:159] == "12345678901234567"
    assert n[159:212] == "00000000001000000000000000025000000000000007515122026"
    assert n[212:230] == " " * 18 and n[95:110] == "000000000010325"
    assert [detail[13] for detail in details] == (["N", "B"] if with_b else ["N"])
    assert subtotal[17:41] == ("000004" if with_b else "000003") + "000000000000010325"
    assert trailer[17:29] == ("000001000006" if with_b else "000001000005")


def test_legacy_030_is_unchanged_by_opt_in_profile(remittance, gps):
    generator = pagfor.SantanderPagForGenerator()
    request = replace(remittance, payments=(gps,))
    legacy = generator.generate(request)
    manual = generator.generate(request, federal_tax_profile=PROFILE)
    assert legacy.errors == manual.errors == ()
    old, new = legacy.content.decode("ascii").splitlines(), manual.content.decode("ascii").splitlines()
    assert old[1][13:16] == "030" and old[2][110:118] == "2100  01"
    assert new[1][13:16] == "010" and new[2][110:118] == "00210002"
    assert old[-2][23:41] == new[-2][23:41]


@pytest.mark.parametrize("fixture", ["boleto", "darf_simples"])
def test_manual_profile_rejects_incompatible_payment_forms(remittance, request, fixture):
    result = generate_010(replace(remittance, payments=(request.getfixturevalue(fixture),)))
    assert result.content is None and result.errors


def test_manual_profile_rejects_legacy_darj_profile(remittance, gps):
    result = pagfor.SantanderPagForGenerator().generate(
        replace(remittance, payments=(gps,)), federal_tax_profile=PROFILE, darj_profile="acbr_compatibility",
    )
    assert result.content is None and result.errors


def test_manual_profile_supports_multiple_lots_without_mixing_bank_formats(remittance, gps, darf):
    b = conventional_b(government_unit_code=0)
    r1 = replace(remittance, payments=(pagfor.SantanderConventionalSegmentBPayment(gps, (b,)),))
    r2 = replace(remittance, payments=(darf,))
    result = pagfor.SantanderPagForGenerator().generate_batches((r1, r2), federal_tax_profile=PROFILE)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert (rows[1][3:7], rows[1][13:16], rows[5][3:7], rows[5][13:16]) == ("0001", "010", "0002", "010")
    assert rows[-1][17:29] == "000002000009"


def test_manual_profile_multilots_without_segment_b(remittance, gps, darf):
    first = replace(remittance, payments=(gps,))
    second = replace(remittance, payments=(darf,))
    result = pagfor.SantanderPagForGenerator().generate_batches((first, second), federal_tax_profile=PROFILE)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert (rows[1][3:7], rows[1][13:16], rows[4][3:7], rows[4][13:16]) == ("0001", "010", "0002", "010")
    assert rows[-1][17:29] == "000002000008"


@pytest.mark.parametrize("field,value", [
    ("contributor_type", "OUTRO"), ("contributor_id", "00000000000000"),
    ("revenue_code", "1234567"), ("revenue_code", "12A4"), ("competence", "132026"),
])
def test_manual_gps_rejects_invalid_fields(remittance, gps, field, value):
    result = generate_010(replace(remittance, payments=(replace(gps, **{field: value}),)))
    assert result.content is None and result.errors[0].field == field


def test_manual_rejects_unknown_profile(remittance, gps):
    result = pagfor.SantanderPagForGenerator().generate(
        replace(remittance, payments=(gps,)), federal_tax_profile="unknown",
    )
    assert result.content is None and result.errors[0].field == "federal_tax_profile"


def test_manual_accepts_six_digit_revenue_without_changing_legacy(remittance, gps):
    request = replace(remittance, payments=(replace(gps, revenue_code="123456"),))
    manual = generate_010(request)
    legacy = pagfor.SantanderPagForGenerator().generate(request)
    assert manual.errors == () and manual.content.decode("ascii").splitlines()[2][110:116] == "123456"
    assert legacy.content is None and legacy.errors[0].field == "revenue_code"


@pytest.mark.parametrize("multilot", [False, True])
def test_manual_profile_rejects_tax_maintenance(remittance, gps, multilot):
    instruction = pagfor.SantanderTaxScheduleInstruction(gps, "RET-1", "block")
    request = replace(remittance, payments=(instruction,))
    generator = pagfor.SantanderPagForGenerator()
    result = (generator.generate_batches((request,), federal_tax_profile=PROFILE) if multilot
              else generator.generate(request, federal_tax_profile=PROFILE))
    assert result.content is None and result.errors[0].field == "payments"
