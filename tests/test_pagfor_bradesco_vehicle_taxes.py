from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest
import pagfor

from pagfor import (
    BankAccount,
    BradescoPagForGenerator,
    Company,
    DpvatPayment,
    IpvaPayment,
    LicensingPayment,
    PaymentRemittance,
)
from test_pagfor_bradesco_account_return import complement, z
from test_pagfor_bradesco_boleto_return import contents
from test_pagfor_bradesco_concession_return import batch


def _remittance(payment):
    company = Company(
        "Empresa Teste", "12345678000195",
        BankAccount("237", "1234", "5", "123456", "7"), "CONVENIO123",
    )
    return PaymentRemittance(
        company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,), test_mode=False,
    )


@pytest.fixture
def ipva():
    return IpvaPayment(
        revenue_code="1234", taxpayer_tax_id="52998224725", taxpayer_name="CONTRIBUINTE IPVA",
        exercise="2026", renavam="123456789", state="SP", municipality="35503", plate="ABC1234",
        payment_option="3", new_renavam="123456789012", amount=Decimal("123.45"),
        payment_date=date(2026, 12, 18), payer_reference="IPVA-001", our_number="",
    )


@pytest.fixture
def dpvat(ipva):
    return DpvatPayment(
        revenue_code=ipva.revenue_code, taxpayer_tax_id=ipva.taxpayer_tax_id, taxpayer_name="CONTRIBUINTE DPVAT",
        exercise=ipva.exercise, renavam=ipva.renavam, state=ipva.state, municipality=ipva.municipality,
        plate=ipva.plate, new_renavam=ipva.new_renavam, amount=ipva.amount,
        payment_date=ipva.payment_date, payer_reference="DPVAT-001", our_number="",
    )


@pytest.fixture
def licensing(ipva):
    return LicensingPayment(
        revenue_code=ipva.revenue_code, taxpayer_tax_id=ipva.taxpayer_tax_id,
        taxpayer_name="CONTRIBUINTE LIC", exercise=ipva.exercise, renavam=ipva.renavam,
        state=ipva.state, municipality=ipva.municipality, plate=ipva.plate,
        withdrawal_option="1", new_renavam=ipva.new_renavam, amount=ipva.amount,
        payment_date=ipva.payment_date, payer_reference="LIC-001", our_number="",
    )


@pytest.mark.parametrize(("fixture_name", "form", "reference", "option", "withdrawal"), [
    ("ipva", "25", "IPVA-001", "3", ""),
    ("dpvat", "27", "DPVAT-001", "5", ""),
    ("licensing", "26", "LIC-001", "5", "1"),
])
def test_vehicle_tax_profile_writes_n5_n6_n7_at_every_contract_offset(
    request, fixture_name, form, reference, option, withdrawal,
):
    """Catches a missing profile, wrong form, or N7 field shift in the Bradesco file."""
    payment = request.getfixturevalue(fixture_name)

    result = BradescoPagForGenerator().generate(
        _remittance(payment), tax_profile="febraban_compatibility",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert header[:8] == "23700000" and header[163:174] == "08901600   "
    assert batch[:17] == "23700011C22" + form + "012 "
    assert batch[17:102] == header[17:102] and batch[222:] == "01" + " " * 16
    assert detail[:17] == "2370001300001N000"
    assert detail[17:37] == reference.ljust(20)
    assert detail[37:57] == " " * 20
    assert detail[87:95] == "18122026" and detail[95:110] == "000000000012345"
    assert detail[110:116] == "001234"
    assert detail[116:132] == "0200052998224725"
    assert detail[132:134] == form
    assert detail[134:138] == "2026"
    assert detail[138:147] == "123456789"
    assert detail[147:149] == "SP"
    assert detail[149:154] == "35503"
    assert detail[154:161] == "ABC1234"
    assert detail[161:162] == option
    if withdrawal:
        assert detail[162:163] == withdrawal
    new_renavam_start = 162 if withdrawal == "" else 163
    assert detail[new_renavam_start:new_renavam_start + 12] == "123456789012"
    reserve_start = 174 if withdrawal == "" else 175
    assert detail[reserve_start:230] == " " * (56 if withdrawal == "" else 55)
    assert detail[230:240] == " " * 10
    assert subtotal[17:41] == "000003000000000000012345"
    assert trailer[17:29] == "000001000005"


def test_vehicle_tax_profile_rejects_unapproved_combinations(ipva, dpvat):
    """Catches the profile accepting implicit, mixed, scheduled, or DDA vehicle payments."""
    generator = BradescoPagForGenerator()

    without_profile = generator.generate(_remittance(ipva))
    invalid_profile = generator.generate(_remittance(ipva), tax_profile="acbr_compatibility")
    with_dda = generator.generate(_remittance(ipva), tax_profile="febraban_compatibility", dda=True)
    mixed = generator.generate(
        replace(_remittance(ipva), payments=(ipva, dpvat)), tax_profile="febraban_compatibility",
    )
    combined = generator.generate(
        _remittance(ipva), tax_profile="febraban_compatibility", darj_profile="acbr_compatibility",
    )

    assert [item.field for item in without_profile.errors] == ["payments"]
    assert [(item.field, item.reference) for item in invalid_profile.errors] == [("tax_profile", None)]
    assert [(item.field, item.reference) for item in with_dda.errors] == [("dda", None)]
    assert [(item.field, item.reference) for item in mixed.errors] == [("payments", "DPVAT-001")]
    assert [(item.field, item.reference) for item in combined.errors] == [("tax_profile", None)]


@pytest.mark.parametrize(("payment_change", "field"), [
    ({"our_number": "BRAD-1"}, "our_number"),
    ({"taxpayer_tax_id": "12345678000196"}, "taxpayer_tax_id"),
    ({"revenue_code": "000000"}, "revenue_code"),
])
def test_vehicle_tax_profile_validates_the_bank_identity_before_emitting(payment_change, field, ipva):
    """Catches the opt-in bypassing the Bradesco tax safeguards of N1--N4."""
    result = BradescoPagForGenerator().generate(
        _remittance(replace(ipva, **payment_change)), tax_profile="febraban_compatibility",
    )

    assert [(item.field, item.reference) for item in result.errors] == [(field, "IPVA-001")]
    assert result.content is None


def test_vehicle_tax_profile_multilot_keeps_each_tax_form(ipva, dpvat):
    """Catches generate_batches routing every vehicle guide through a single wrong form."""
    first = _remittance(ipva)
    second = _remittance(dpvat)

    result = BradescoPagForGenerator().generate_batches(
        (first, second), tax_profile="febraban_compatibility",
    )

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:16] == "25012"
    assert rows[4][11:16] == "27012"
    assert rows[1][222:224] == rows[4][222:224] == "01"


def _vehicle_return_n(form: str, *, sequence: int = 1):
    fields = [
        (15, "000"), (18, "NF" * 10 + "BR" * 10), (58, "CONTRIBUINTE"),
        (88, "15122026" + f"{12345:015d}"),
        (111, "00123402" + "00052998224725" + form),
        (135, "2026" + "123456789" + "SP" + "35503" + "ABC1234"),
        (231, "00"),
    ]
    vehicle_tail = "5" if form == "27" else "3" if form == "25" else "5" + "1"
    return complement("N", sequence, *fields, (162, vehicle_tail + "123456789012"))


@pytest.mark.parametrize(("form", "option", "withdrawal"), [
    ("25", "3", None), ("27", "5", None), ("26", "5", "1"),
])
def test_vehicle_tax_return_is_structural_and_never_settles(form, option, withdrawal):
    """Catches a N5--N7 return being rejected or accidentally marked as settled."""
    content = contents(batch(_vehicle_return_n(form), z(), form=form, total=12345))

    item = pagfor.parse_bradesco_tax_return(content, production=True).batches[0].payments[0]

    assert item.is_settled is False
    assert (item.guide.tax_code, item.guide.revenue_code) == (form, "001234")
    assert (item.guide.registration_type, item.guide.registration_number) == ("02", "00052998224725")
    assert item.guide.vehicle is not None
    assert isinstance(item.guide.vehicle, pagfor.BradescoTaxReturnVehicle)
    assert (
        item.guide.vehicle.exercise, item.guide.vehicle.renavam, item.guide.vehicle.state,
        item.guide.vehicle.municipality, item.guide.vehicle.plate, item.guide.vehicle.payment_option,
        item.guide.vehicle.withdrawal_option, item.guide.vehicle.new_renavam,
    ) == ("2026", "123456789", "SP", "35503", "ABC1234", option, withdrawal, "123456789012")
    assert item.authentication.protocol == "0Protocolo" and len(item.raw_complement) == 120


def test_vehicle_tax_return_rejects_wrong_form_or_debit_indicator():
    """Catches N5--N7 being accepted under another tax header or without debit indicator 01."""
    wrong_form = contents(batch(_vehicle_return_n("25"), z(), form="26", total=12345))
    wrong_debit = contents(batch(_vehicle_return_n("25"), z(), form="25", total=12345, head=((223, "  "),)))

    with pytest.raises(ValueError):
        pagfor.parse_bradesco_tax_return(wrong_form, production=True)
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_tax_return(wrong_debit, production=True)


def test_vehicle_tax_return_preserves_physical_complements_without_settlement():
    """Catches the N5 reader dropping audit records that accompany a return."""
    raw_b = complement("B", 2)
    raw_w = complement("W", 3, (15, "0"))
    raw_five = complement("5", 4)
    item = pagfor.parse_bradesco_tax_return(
        contents(batch(_vehicle_return_n("25"), raw_b, raw_w, raw_five, z(5), form="25", total=12345)),
        production=True,
    ).batches[0].payments[0]

    assert item.raw_b_complement == raw_b.decode("latin-1")
    assert item.raw_w_complements == (raw_w.decode("latin-1"),)
    assert item.debit_list is not None and item.authentication is not None
    assert item.authentication.sequence == 5 and item.is_settled is False
