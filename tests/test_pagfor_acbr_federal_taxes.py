"""Regressões comuns dos perfis tributários herdados pelo ACBr."""

import os
import subprocess
import sys
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, Company, DarfPayment, DarfSimplesPayment, DpvatPayment, GpsPayment,
    IpvaPayment, LicensingPayment,
    PaymentRemittance,
)
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_federal_tax import _acbr_tax_batch_details


DAY = date(2026, 12, 15)


def _remittance(bank: str) -> PaymentRemittance:
    account = BankAccount(bank, "1234", "0", "547", "6")
    if bank == "422":
        account = replace(account, account_type="000001")
    company = Company(
        "Comércio Exemplo", "12345678000195", account, "Conv-42",
    )
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (_gps(),))


def _gps() -> GpsPayment:
    return GpsPayment(
        "2100", "NIT_PIS_PASEP", "12345678901", "Comércio Sul", "112026", Decimal("14.30"),
        Decimal("1.70"), Decimal("0.25"), DAY, "GPS-100", "BANCO-100",
    )


def _darf() -> DarfPayment:
    return DarfPayment(
        "0561", "12345678000195", "Comércio Sul", date(2026, 11, 30), "00000000000012345",
        Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), DAY,
        "DARF-100", "BANCO-101",
    )


def _darf_simples() -> DarfSimplesPayment:
    return DarfSimplesPayment(
        "12345678000195", "Comércio Sul", date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
        Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), DAY, "DAS-100", "BANCO-102",
    )


def _ipva() -> IpvaPayment:
    return IpvaPayment(
        "123456", "12345678000195", "Comércio Sul", "2026", "123456789", "CE", "12345", "ABC1234", "3",
        "012345678901", Decimal("102.50"), DAY, "IPVA-100", "BANCO-110",
    )


def _dpvat() -> DpvatPayment:
    return DpvatPayment(
        "654321", "52998224725", "Comércio Sul", "2026", "987654321", "SP", "54321", "XYZ9876", "001234567890",
        Decimal("59.75"), DAY, "DPVAT-100", "BANCO-111",
    )


def _licensing() -> LicensingPayment:
    return LicensingPayment(
        "123456", "12345678000195", "Comércio Sul", "2026", "123456789", "CE", "12345", "ABC1234", "2",
        "012345678901", Decimal("60.25"), DAY, "LIC-100", "BANCO-112",
    )


def _account_payment(bank: str) -> AccountPayment:
    beneficiary = Beneficiary("Fornecedor", "01234567890", BankAccount(bank, "4321", "1", "123", "8"))
    return AccountPayment(beneficiary, DAY, Decimal("1.00"), "ACC-100", "000")


_TAX_GENERATORS = [
    (pagfor.CecredPagForGenerator, "085", True),
    (pagfor.CresolPagForGenerator, "133", True),
    (pagfor.SafraPagForGenerator, "422", True),
    (pagfor.UnicredCooperativaPagForGenerator, "136", True),
    (pagfor.HsbcPagForGenerator, "269", False),
]


@pytest.mark.parametrize(("payment_factory", "form", "total", "taxpayer_name", "complement"), [
    (
        _ipva, "25", 10250, "COMERCIO SUL",
        "1234560112345678000195252026123456789CE12345ABC12343012345678901" + " " * 56,
    ),
    (
        _dpvat, "27", 5975, "COMERCIO SUL",
        "65432102" + "52998224725".zfill(14) + "272026987654321SP54321XYZ98765001234567890" + " " * 56,
    ),
    (
        _licensing, "26", 6025, "COMERCIO SUL",
        "1234560112345678000195262026123456789CE12345ABC123452012345678901" + " " * 55,
    ),
])
def test_acbr_vehicle_tax_segments_keep_febraban_offsets(payment_factory, form, total, taxpayer_name, complement):
    """Catches a shifted N5/N6/N7 field or a non-240-byte shared detail."""
    payment = payment_factory()

    details, batch_form, cents = _acbr_tax_batch_details(
        (payment,), "133", mixed_message="Informe uma única guia por lote.",
    )

    detail, = details
    assert batch_form == form and cents == total
    assert len(detail) == 240
    assert detail[:17] == "1330001300001N000"
    assert detail[17:57] == payment.payer_reference.ljust(20) + payment.our_number.ljust(20)
    assert detail[57:87] == taxpayer_name.ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:230] == complement
    assert detail[230:] == " " * 10


def test_acbr_vehicle_tax_profile_rejects_mixed_forms_without_a_partial_detail():
    """Catches selecting the first vehicle form while serializing a different guide."""
    with pytest.raises(_InvalidField) as raised:
        _acbr_tax_batch_details(
            (_ipva(), _dpvat()), "133", mixed_message="Separe as guias veiculares em lotes próprios.",
        )

    assert raised.value.field == "payments"
    assert raised.value.reference == "DPVAT-100"


@pytest.mark.parametrize(("payment_factory", "changes", "field"), [
    (_ipva, {"payment_option": "0"}, "payment_option"),
    (_ipva, {"payment_option": "X"}, "payment_option"),
    (_licensing, {"withdrawal_option": "3"}, "withdrawal_option"),
    (_ipva, {"state": "C"}, "state"),
    (_dpvat, {"plate": "ABC123"}, "plate"),
    (_dpvat, {"plate": "AB12345"}, "plate"),
])
def test_acbr_vehicle_tax_profile_rejects_invalid_vehicle_codes(payment_factory, changes, field):
    """Catches a 240-byte detail that violates the FEBRABAN vehicle field domain."""
    payment = replace(payment_factory(), **changes)

    with pytest.raises(_InvalidField) as raised:
        _acbr_tax_batch_details((payment,), "133", mixed_message="Informe uma guia válida.")

    assert raised.value.field == field
    assert raised.value.reference == payment.payer_reference


def test_acbr_vehicle_tax_profile_accepts_mercosur_plate():
    """Catches an overly restrictive plate rule that rejects valid Mercosur plates."""
    payment = replace(_ipva(), plate="ABC1D23")

    details, form, _ = _acbr_tax_batch_details(
        (payment,), "133", mixed_message="Informe uma guia válida.",
    )

    assert form == "25"
    assert details[0][154:161] == "ABC1D23"


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CecredPagForGenerator, "085", "088", "045"),
    (pagfor.CresolPagForGenerator, "133", "087", "012"),
    (pagfor.SafraPagForGenerator, "422", "103", "000"),
    (pagfor.UnicredCooperativaPagForGenerator, "136", "103", "042"),
    (pagfor.HsbcPagForGenerator, "269", "020", "020"),
])
@pytest.mark.parametrize(("payment_factory", "form", "total", "revenue", "registration", "complement"), [
    (
        _ipva, "25", 10250, "123456", "01",
        "12345678000195" + "25" + "2026" + "123456789" + "CE" + "12345" + "ABC1234" + "3"
        + "012345678901" + " " * 56,
    ),
    (
        _dpvat, "27", 5975, "654321", "02",
        "52998224725".zfill(14) + "27" + "2026" + "987654321" + "SP" + "54321" + "XYZ9876" + "5"
        + "001234567890" + " " * 56,
    ),
    (
        _licensing, "26", 6025, "123456", "01",
        "12345678000195" + "26" + "2026" + "123456789" + "CE" + "12345" + "ABC1234" + "5" + "2"
        + "012345678901" + " " * 55,
    ),
])
def test_acbr_vehicle_tax_profile_writes_each_guide_in_all_source_envelopes(
    generator, bank, file_layout, batch_layout, payment_factory, form, total, revenue, registration, complement,
):
    """Catches a compatible N5/N6/N7 being omitted from one inherited ACBr envelope."""
    payment = payment_factory()
    result = generator().generate(
        replace(_remittance(bank), payments=(payment,)), tax_profile="acbr_compatibility",
    )

    _assert_tax_records(
        result, bank, file_layout, batch_layout, form, payment, total, revenue, registration, complement,
    )


@pytest.mark.parametrize(("generator", "bank", "_supports_dda"), _TAX_GENERATORS)
def test_acbr_vehicle_tax_profile_rejects_mixed_forms_atomically(generator, bank, _supports_dda):
    """Catches a batch header using IPVA while appending a different vehicle form."""
    result = generator().generate(
        replace(_remittance(bank), payments=(_ipva(), _dpvat())), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "DPVAT-100")]


def _assert_tax_records(result, bank: str, file_layout: str, batch_layout: str, form: str, payment, total: int,
                        revenue: str, registration: str, complement: str) -> None:
    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == file_layout
    assert batch[:17] == f"{bank}00011C22{form}{batch_layout} "
    assert detail[:17] == f"{bank}0001300001N000"
    assert detail[17:57] == payment.payer_reference.ljust(20) + payment.our_number.ljust(20)
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:116] == revenue
    assert detail[116:118] == registration
    assert detail[118:230] == complement
    if bank == "269":
        assert subtotal[17:41] == f"000003   {total:015d}"
    else:
        assert subtotal[17:41] == f"000003{total:018d}"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CresolPagForGenerator, "133", "087", "012"),
    (pagfor.SafraPagForGenerator, "422", "103", "000"),
])
def test_acbr_tax_profile_writes_gps_with_its_source_envelope(
    generator, bank, file_layout, batch_layout,
):
    result = generator().generate(_remittance(bank), tax_profile="acbr_compatibility")

    _assert_tax_records(
        result, bank, file_layout, batch_layout, "17", _gps(), 1625, "2100  ", "03",
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45,
    )


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CresolPagForGenerator, "133", "087", "012"),
    (pagfor.SafraPagForGenerator, "422", "103", "000"),
])
@pytest.mark.parametrize(("payment_factory", "form", "total", "revenue", "registration", "complement"), [
    (
        _darf, "16", 2050, "0561  ", "01",
        "12345678000195" + "16" + "30112026" + "00000000000012345" + "000000000002000"
        + "000000000000030" + "000000000000020" + "12122026" + " " * 18,
    ),
    (
        _darf_simples, "18", 60200, "6106  ", "01",
        "12345678000195" + "18" + "30112026" + "000000001000000" + "0000600" + "000000000060000"
        + "000000000000120" + "000000000000080" + " " * 21,
    ),
])
def test_acbr_tax_profile_writes_darf_and_das_in_supplier_envelopes(
    generator, bank, file_layout, batch_layout, payment_factory, form, total, revenue, registration, complement,
):
    payment = payment_factory()
    result = generator().generate(
        replace(_remittance(bank), payments=(payment,)), tax_profile="acbr_compatibility",
    )

    _assert_tax_records(
        result, bank, file_layout, batch_layout, form, payment, total, revenue, registration, complement,
    )


@pytest.mark.parametrize(("generator", "bank", "file_layout", "batch_layout"), [
    (pagfor.CecredPagForGenerator, "085", "088", "045"),
    (pagfor.UnicredCooperativaPagForGenerator, "136", "103", "042"),
    (pagfor.HsbcPagForGenerator, "269", "020", "020"),
])
@pytest.mark.parametrize(("payment_factory", "form", "total", "revenue", "registration", "complement"), [
    (
        _gps, "17", 1625, "2100  ", "03",
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45,
    ),
    (
        _darf, "16", 2050, "0561  ", "01",
        "12345678000195" + "16" + "30112026" + "00000000000012345" + "000000000002000"
        + "000000000000030" + "000000000000020" + "12122026" + " " * 18,
    ),
    (
        _darf_simples, "18", 60200, "6106  ", "01",
        "12345678000195" + "18" + "30112026" + "000000001000000" + "0000600" + "000000000060000"
        + "000000000000120" + "000000000000080" + " " * 21,
    ),
])
def test_acbr_tax_profile_writes_all_guides_in_the_source_envelopes(
    generator, bank, file_layout, batch_layout, payment_factory, form, total, revenue, registration, complement,
):
    payment = payment_factory()
    result = generator().generate(
        replace(_remittance(bank), payments=(payment,)), tax_profile="acbr_compatibility",
    )

    _assert_tax_records(
        result, bank, file_layout, batch_layout, form, payment, total, revenue, registration, complement,
    )


@pytest.mark.parametrize(("generator", "bank", "_supports_dda"), _TAX_GENERATORS)
def test_acbr_tax_profile_allows_blank_references(generator, bank, _supports_dda):
    payment = replace(_darf(), payer_reference="", our_number="")
    result = generator().generate(
        replace(_remittance(bank), payments=(payment,)), tax_profile="acbr_compatibility",
    )

    assert result.errors == ()
    detail = result.content.decode("ascii").split("\r\n")[2]
    assert detail[17:57] == " " * 40


@pytest.mark.parametrize(("generator", "bank", "_supports_dda"), _TAX_GENERATORS)
def test_acbr_tax_profile_is_explicit_and_validated(generator, bank, _supports_dda):
    remittance = _remittance(bank)
    missing = generator().generate(remittance)
    invalid = generator().generate(remittance, tax_profile="manual")

    assert missing.content is None and missing.errors[0].field == "payments"
    assert invalid.content is None and invalid.errors[0].field == "tax_profile"


@pytest.mark.parametrize(("generator", "bank", "supports_dda"), _TAX_GENERATORS)
def test_acbr_tax_profile_rejects_mixed_and_late_invalid_guides(generator, bank, supports_dda):
    first = _gps()
    invalid = replace(first, contributor_type="UNKNOWN", payer_reference="GPS-200")
    mixed = generator().generate(
        replace(_remittance(bank), payments=(first, _account_payment(bank))), tax_profile="acbr_compatibility",
    )
    atomic = generator().generate(
        replace(_remittance(bank), payments=(first, invalid)), tax_profile="acbr_compatibility",
    )
    simple = generator().generate(
        replace(_remittance(bank), payments=(replace(_darf_simples(), due_date=DAY),)),
        tax_profile="acbr_compatibility",
    )

    assert (mixed.errors[0].field, mixed.errors[0].reference) == ("payments", "ACC-100")
    assert (atomic.errors[0].field, atomic.errors[0].reference) == ("contributor_type", "GPS-200")
    assert (simple.errors[0].field, simple.errors[0].reference) == ("due_date", "DAS-100")
    if supports_dda:
        dda = generator().generate(_remittance(bank), tax_profile="acbr_compatibility", dda=True)
        assert dda.content is None and dda.errors[0].field == "dda"


@pytest.mark.parametrize(("generator", "bank", "_supports_dda"), _TAX_GENERATORS)
def test_acbr_tax_profile_rejects_more_than_99999_guides(generator, bank, _supports_dda):
    result = generator().generate(
        replace(_remittance(bank), payments=(_gps(),) * 100000), tax_profile="acbr_compatibility",
    )

    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize(("generator", "bank", "options"), [
    (pagfor.CecredPagForGenerator, "085", {"concession_profile": "acbr_compatibility"}),
    (pagfor.CecredPagForGenerator, "085", {"darj_profile": "acbr_compatibility"}),
    (pagfor.CresolPagForGenerator, "133", {"concession_profile": "acbr_compatibility"}),
    (pagfor.CresolPagForGenerator, "133", {"darj_profile": "acbr_compatibility"}),
    (pagfor.SafraPagForGenerator, "422", {"concession_profile": "acbr_compatibility"}),
    (pagfor.SafraPagForGenerator, "422", {"darj_profile": "acbr_compatibility"}),
    (pagfor.UnicredCooperativaPagForGenerator, "136", {"pix_profile": "acbr_compatibility"}),
    (pagfor.UnicredCooperativaPagForGenerator, "136", {"darj_profile": "acbr_compatibility"}),
    (pagfor.HsbcPagForGenerator, "269", {"darj_profile": "acbr_compatibility"}),
])
def test_acbr_tax_profile_cannot_be_combined_with_another_compatibility_profile(generator, bank, options):
    result = generator().generate(_remittance(bank), tax_profile="acbr_compatibility", **options)

    assert result.content is None and result.errors[0].field == "tax_profile"


@pytest.mark.parametrize(("script", "bank", "layout"), [
    ("generate_pagfor_cecred.py", "085", "045"),
    ("generate_pagfor_cresol.py", "133", "012"),
    ("generate_pagfor_safra.py", "422", "000"),
    ("generate_pagfor_unicred_cooperativa.py", "136", "042"),
    ("generate_pagfor_hsbc.py", "269", "020"),
])
@pytest.mark.parametrize(("tax_kind", "form"), [
    ("gps", "17"),
    ("darf", "16"),
    ("darf-simples", "18"),
])
def test_examples_write_an_acbr_federal_tax_remittance(tmp_path, script, bank, layout, tax_kind, form):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "tributos.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / script), str(output), "--tributo", tax_kind],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True,
    )

    assert run.returncode == 0, run.stderr.decode()
    lines = output.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 5
    assert lines[1][:17] == f"{bank}00011C22{form}{layout} ".encode("ascii")
