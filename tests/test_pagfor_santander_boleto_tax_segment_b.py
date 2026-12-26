from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import boleto, darf, darf_simples, generate, gps, ipva, remittance
from test_pagfor_santander_conventional_segment_b import conventional_b
from test_pagfor_santander_order_payment import order_payment


def wrap(payment, segment):
    return pagfor.SantanderConventionalSegmentBPayment(payment, (segment,))


@pytest.mark.parametrize("bank,form", [("033", "30"), ("341", "31")])
def test_boleto_writes_j_j52_b_with_original_financial_total(remittance, boleto, bank, form):
    payment = replace(boleto, barcode=bank + boleto.barcode[3:])
    segment = conventional_b(government_unit_code=0)
    original = generate(replace(remittance, payments=(payment,)))
    result = generate(replace(remittance, payments=(wrap(payment, segment),)))
    assert original.errors == result.errors == ()
    _, batch, j, j52, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    original_rows = original.content.decode("ascii").splitlines()
    assert batch[:17] == f"03300011C20{form}030 "
    assert (j, j52) == tuple(original_rows[2:4])
    assert (j[8:14], j52[8:14], b[8:14]) == ("00001J", "00002J", "00003B")
    assert b[17:32] == "1" + "52998224725".zfill(14)
    assert b[225:230] == "00000"
    assert subtotal[17:23] == "000005" and subtotal[23:41] == original_rows[-2][23:41]
    assert trailer[17:29] == "000001000007"


@pytest.mark.parametrize("fixture,form", [("gps", "17"), ("darf", "16")])
def test_federal_tax_writes_n_b_with_original_financial_total(remittance, request, fixture, form):
    payment = request.getfixturevalue(fixture)
    segment = conventional_b(government_unit_code=0)
    original = generate(replace(remittance, payments=(payment,)))
    result = generate(replace(remittance, payments=(wrap(payment, segment),)))
    assert original.errors == result.errors == ()
    _, batch, n, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    original_rows = original.content.decode("ascii").splitlines()
    assert batch[:17] == f"03300011C22{form}030 "
    assert n == original_rows[2] and (n[8:14], b[8:14]) == ("00001N", "00002B")
    assert b[17:32] == "1" + "52998224725".zfill(14) and b[225:230] == "00000"
    assert subtotal[17:23] == "000004" and subtotal[23:41] == original_rows[-2][23:41]
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("field,value", [("government_unit_code", 42), ("credit_history_code", 0),
                                          ("credit_history_code", 42)])
@pytest.mark.parametrize("fixture", ["boleto", "gps"])
def test_rejects_credit_history_and_legacy_unit_for_boleto_and_tax(remittance, request, fixture, field, value):
    segment = conventional_b(government_unit_code=0, **{field: value}) if field != "government_unit_code" else conventional_b(government_unit_code=value)
    result = generate(replace(remittance, payments=(wrap(request.getfixturevalue(fixture), segment),)))
    assert result.content is None and result.errors
    assert result.errors[0].field in ("credit_history_code", "government_unit_code")


@pytest.mark.parametrize("fixture", ["darf_simples", "ipva"])
def test_rejects_tax_forms_without_contract(remittance, request, fixture):
    result = generate(replace(remittance, payments=(wrap(request.getfixturevalue(fixture), conventional_b(government_unit_code=0)),)))
    assert result.content is None and result.errors


def test_rejects_pix_qr(remittance, boleto):
    segment = conventional_b(government_unit_code=0)
    payment = replace(boleto, pix_key="pix@example.com")
    result = generate(replace(remittance, payments=(wrap(payment, segment),)))
    assert result.content is None and result.errors


def test_boleto_b_rejects_unsupported_dda_instead_of_ignoring_it(remittance, boleto):
    payment = replace(boleto, dda_linked=True)
    result = generate(replace(remittance, payments=(wrap(payment, conventional_b(government_unit_code=0)),)))
    assert result.content is None and result.errors[0].field == "dda_linked"


def test_rejects_unknown_segment_type(remittance, boleto):
    result = generate(replace(remittance, payments=(wrap(boleto, object()),)))
    assert result.content is None and result.errors


@pytest.mark.parametrize("fixture", ["boleto", "gps", "darf"])
@pytest.mark.parametrize("count", [0, 2])
def test_nonaccount_wrapper_requires_exactly_one_b(remittance, request, fixture, count):
    payment = request.getfixturevalue(fixture)
    segment = conventional_b(government_unit_code=0)
    item = pagfor.SantanderConventionalSegmentBPayment(payment, (segment,) * count)
    result = generate(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == "segments_b"


@pytest.mark.parametrize("fixture,form", [("gps", "17"), ("darf", "16")])
def test_federal_profile010_accepts_explicit_segment_b(remittance, request, fixture, form):
    payment = request.getfixturevalue(fixture)
    wrapped = wrap(payment, conventional_b(government_unit_code=0))
    result = pagfor.SantanderPagForGenerator().generate(
        replace(remittance, payments=(wrapped,)), federal_tax_profile="santander_010",
    )
    assert result.errors == ()
    _, batch, n, b, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[:17] == f"03300011C22{form}010 "
    assert (n[8:14], b[8:14], subtotal[17:23]) == ("00001N", "00002B", "000004")


def test_federal_profile010_can_coexist_with_boleto_in_multilote(remittance, gps, boleto):
    segment = conventional_b(government_unit_code=0)
    payments = (replace(remittance, payments=(wrap(gps, segment),)),
                replace(remittance, payments=(wrap(boleto, segment),)))
    result = pagfor.SantanderPagForGenerator().generate_batches(payments, federal_tax_profile="santander_010")
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][:17] == "03300011C2217010 "
    assert rows[5][:17] == "03300021C2030030 "
    assert [row[13] for row in rows if row[7] == "3"] == ["N", "B", "J", "J", "B"]


@pytest.mark.parametrize("fixture,maximum", [("boleto", 2), ("gps", 1)])
def test_segment_b_physical_limit_checked_before_header(remittance, request, fixture, maximum, monkeypatch):
    import pagfor.santander as santander
    payment = request.getfixturevalue(fixture)
    monkeypatch.setattr(santander, "_MAX_ACCOUNT_DETAIL_RECORDS", maximum)
    monkeypatch.setattr(santander, "_company_fields", lambda *_args, **_kwargs: pytest.fail("formatou cabeçalho antes do limite"))
    result = generate(replace(remittance, payments=(wrap(payment, conventional_b(government_unit_code=0)),)))
    assert result.content is None and result.errors[0].field == "payments"


def test_mixed_plain_and_wrapped_federal_items_use_physical_sequence(remittance, gps):
    segment = conventional_b(government_unit_code=0)
    first = pagfor.SantanderConventionalSegmentBPayment(gps, (segment,))
    second = replace(gps, payer_reference="GPS-SECOND")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    _, _, *details, subtotal, _ = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in details] == ["00001N", "00002B", "00003N"]
    assert subtotal[17:23] == "000005"


def test_tax_maintenance_rejects_explicit_b(remittance, gps):
    segment = conventional_b(government_unit_code=0)
    instruction = pagfor.SantanderTaxScheduleInstruction(wrap(gps, segment), "RET-1", "block")
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None and result.errors[0].field == "original_payment"


def test_federal_profile010_rejects_single_order_payment(remittance, order_payment):
    result = pagfor.SantanderPagForGenerator().generate(
        replace(remittance, payments=(order_payment,)), federal_tax_profile="santander_010",
    )
    assert result.content is None and result.errors


def test_federal_profile010_multilote_requires_federal_batch(remittance, boleto):
    data = replace(remittance, payments=(boleto,))
    result = pagfor.SantanderPagForGenerator().generate_batches((data,), federal_tax_profile="santander_010")
    assert result.content is None and result.errors[0].field == "federal_tax_profile"
