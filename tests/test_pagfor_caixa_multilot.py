from dataclasses import replace

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_caixa import boleto, darj, external, qr_boleto, remittance, vehicle_tax


def generator():
    return CaixaPagForGenerator(CaixaPagForConfig(transmission_parameter="07", environment="T"))


def test_combines_independent_account_and_boleto_lots(remittance, boleto):
    caixa = generator()
    second = replace(remittance, payments=(replace(boleto, payer_reference="29"),))
    files = [caixa.generate(lot).content.decode("ascii").splitlines() for lot in (remittance, second)]
    result = caixa.generate_batches((remittance, second))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[0] == files[0][0] == files[1][0]
    assert rows[1:-1] == files[0][1:-1] + [row[:3] + "0002" + row[7:] for row in files[1][1:-1]]
    assert rows[-1][17:35] == f"{2:06d}{len(rows):06d}000000"


def test_single_lot_is_identical_and_pix_lots_are_separate(remittance, qr_boleto):
    caixa = generator()
    qr = replace(remittance, payments=(qr_boleto,))
    assert caixa.generate_batches((qr,)).content == caixa.generate(qr).content
    qr2 = replace(remittance, payments=(replace(qr_boleto, payer_reference="29"),))
    assert not caixa.generate_batches((qr, qr2)).errors
    result = caixa.generate_batches((remittance, qr))
    assert result.content is None and result.errors


def test_invalid_second_lot_and_context_are_atomic(remittance, boleto):
    caixa = generator()
    invalid = replace(boleto, barcode="bad")
    result = caixa.generate_batches((remittance, replace(remittance, payments=(invalid,))))
    assert result.content is None and result.errors[0].field == "barcode"
    result = caixa.generate_batches((remittance, replace(remittance, sequence=8)))
    assert result.content is None and result.errors[0].field == "sequence"
    assert caixa.generate_batches(()).errors[0].field == "remittances"
    assert caixa.generate_batches((remittance,) * 9999).errors[0].field == "remittances"


@pytest.mark.parametrize("number", ["28", "30"])
def test_requires_consecutive_references_across_lots(remittance, boleto, number):
    second = replace(remittance, payments=(replace(boleto, payer_reference=number),))
    result = generator().generate_batches((remittance, second))
    assert result.content is None and result.errors[0].field == "payer_reference"


def test_file_record_limit_fails_atomically(remittance, boleto, monkeypatch):
    second = replace(remittance, payments=(replace(boleto, payer_reference="29"),))
    monkeypatch.setattr("pagfor.caixa._MAX_FILE_RECORDS", 10)
    assert not generator().generate_batches((remittance, second)).errors
    monkeypatch.setattr("pagfor.caixa._MAX_FILE_RECORDS", 9)
    result = generator().generate_batches((remittance, second))
    assert result.content is None and result.errors[0].field == "remittances"


@pytest.mark.parametrize("profile,payment", [
    ("tax_profile", vehicle_tax("ipva")),
    ("darj_profile", darj("29")),
])
def test_optional_tax_profile_applies_only_to_matching_lots(remittance, profile, payment):
    caixa = generator()
    payment = replace(payment, payer_reference="29")
    tax = replace(remittance, payments=(payment,))
    opts = {profile: "acbr_compatibility"}
    result = caixa.generate_batches((remittance, tax), **opts)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:13] for row in rows if row[7] == "1"] == ["2001", "2225" if profile == "tax_profile" else "2221"]
    assert caixa.generate_batches((remittance,), **opts).errors[0].field == profile


def test_multilot_darj_requires_numeric_reference_even_when_unitary_allows_text(remittance):
    payment = darj("DARJ-100")
    single = replace(remittance, payments=(payment,))
    caixa = generator()
    assert not caixa.generate(single, darj_profile="acbr_compatibility").errors
    result = caixa.generate_batches((single,), darj_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "payer_reference"


def test_distinct_compatibility_profiles_can_coexist_in_separate_lots(remittance):
    caixa = generator()
    vehicle = replace(remittance, payments=(replace(vehicle_tax("ipva"), payer_reference="29"),))
    revenue = replace(remittance, payments=(darj("30"),))
    opts = {"tax_profile": "acbr_compatibility", "darj_profile": "acbr_compatibility"}
    result = caixa.generate_batches((remittance, vehicle, revenue), **opts)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:13] for row in rows if row[7] == "1"] == ["2001", "2225", "2221"]
    assert caixa.generate_batches((remittance, vehicle), **opts).errors[0].field == "darj_profile"
    assert caixa.generate_batches((remittance, revenue), **opts).errors[0].field == "tax_profile"
    assert caixa.generate(vehicle, **opts).errors[0].field == "tax_profile"


@pytest.mark.parametrize("change,field", [
    ({"account_type": "02"}, "account_type"),
    ({"account_type": "99"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
@pytest.mark.parametrize("route", ["internal", "ted"])
def test_account_profile_rejects_unrepresented_account_fields(remittance, change, field, route):
    payment, = remittance.payments
    if route == "ted":
        payment = external(payment, "TED")
    payee = payment.beneficiary
    payment = replace(payment, beneficiary=replace(payee, bank_account=replace(payee.bank_account, **change)))
    result = generator().generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("route", ["internal", "TED", "DOC"])
def test_account_profile_rejects_ispb_that_it_cannot_serialize(remittance, route):
    payment, = remittance.payments
    if route != "internal":
        payment = external(payment, route)
    payment = replace(payment, ispb="12345678")
    result = generator().generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "ispb"
