from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrFederalTaxReturn,
    parse_cecred_tax_return,
    parse_cresol_tax_return,
    parse_hsbc_tax_return,
    parse_inter_tax_return,
    parse_safra_tax_return,
    parse_unicred_tax_return,
)
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
CNPJ = "12345678000195"
PROFILES = (
    (parse_cecred_tax_return, "085", "088", "045"),
    (parse_cresol_tax_return, "133", "087", "012"),
    (parse_hsbc_tax_return, "269", "020", "020"),
    (parse_safra_tax_return, "422", "103", "000"),
    (parse_unicred_tax_return, "136", "103", "042"),
    (parse_inter_tax_return, "077", "103", "000"),
)
VEHICLE_PROFILES = PROFILES[:-1]


def n(*changes, form="17", bank="085", lot=1, sequence=1, codes="00"):
    guides = {
        "17": "2100  01" + CNPJ + "17" + "112026" + f"{12345:015d}" + "0" * 30 + " " * 45,
        "16": "0561  01" + CNPJ + "16" + "01112026" + "00000000000000001" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + "10122026" + " " * 18,
        "18": "6106  01" + CNPJ + "18" + "01112026" + f"{999999:015d}" + f"{1234567:07d}" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + " " * 21,
        "25": "12345601" + CNPJ + "25" + "2026" + "123456789" + "CE" + "12345" + "ABC1234" + "3" + "012345678901" + " " * 56,
        "27": "65432102" + "52998224725".zfill(14) + "27" + "2026" + "987654321" + "SP" + "54321" + "XYZ9876" + "5" + "001234567890" + " " * 56,
        "26": "12345601" + CNPJ + "26" + "2026" + "123456789" + "CE" + "12345" + "ABC1234" + "5" + "2" + "012345678901" + " " * 55,
    }
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}N000"),
        (18, "GUIA-0001"),
        (38, "NOSSO-0001"),
        (58, "CONTRIBUINTE"),
        (88, "10122026"),
        (96, f"{12345:015d}"),
        (111, guides[form]),
        (231, codes),
        *changes,
    )


def complement(segment, *, bank="085", lot=1, sequence=2, text=None, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}{segment}"),
        (15, text or f"COMPLEMENTO {segment}"),
        (231, codes),
    )


def batch(*rows, bank="085", form="17", lot=1, total=12345, version="045", tail_count=None):
    count = len(rows) + 2 if tail_count is None else tail_count
    return [
        record((1, f"{bank}{lot:04d}1C22{form}{version}"), (18, ORIGIN)),
        *rows,
        record((1, f"{bank}{lot:04d}5"), (18, f"{count:06}{total:018}")),
    ]


def content(*batches, bank="085", version="088", file_type="2", terminal_ctrl_z=False, file_count=None):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    result = b"\r\n".join([
        record(
            (1, f"{bank}00000"),
            (18, ORIGIN),
            (103, "RETORNO TRIBUTARIO"),
            (143, f"{file_type}11122026090000000001{version}01600"),
        ),
        *rows,
        record((1, f"{bank}99999"), (18, f"{len(batches):06}{count:06}" + "0" * 6)),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), PROFILES)
@pytest.mark.parametrize("form", ("17", "16", "18"))
def test_reads_each_acbr_profile_and_federal_tax_form(parser, bank, file_version, batch_version, form):
    returned = parser(content(batch(n(form=form, bank=bank), bank=bank, form=form, version=batch_version),
                              bank=bank, version=file_version))

    assert isinstance(returned, AcbrFederalTaxReturn)
    assert (returned.bank_code, returned.file_version, returned.file_sequence, returned.generated_on) == (
        bank, file_version, 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.number, group.form, group.version, group.total_amount) == (1, form, batch_version, Decimal("123.45"))
    payment, = group.payments
    assert (payment.movement_type, payment.movement_code, payment.movement) == ("0", "00", "000")
    assert not payment.is_settled
    assert (payment.payer_reference, payment.our_number, payment.taxpayer_name) == (
        "GUIA-0001", "NOSSO-0001", "CONTRIBUINTE",
    )
    assert (payment.payment_date, payment.payment_amount, payment.occurrences) == (
        date(2026, 12, 10), Decimal("123.45"), ("00",),
    )
    assert (payment.guide.tax_code, payment.guide.revenue_code) == (form, {"17": "2100", "16": "0561", "18": "6106"}[form])


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), VEHICLE_PROFILES)
@pytest.mark.parametrize(("form", "expected"), [
    ("25", ("123456", "01", CNPJ, "2026", "123456789", "CE", "12345", "ABC1234", "3", None, "012345678901")),
    ("27", ("654321", "02", "52998224725".zfill(14), "2026", "987654321", "SP", "54321", "XYZ9876", "5", None, "001234567890")),
    ("26", ("123456", "01", CNPJ, "2026", "123456789", "CE", "12345", "ABC1234", "5", "2", "012345678901")),
])
def test_reads_each_acbr_profile_and_vehicle_tax_form(parser, bank, file_version, batch_version, form, expected):
    returned = parser(content(
        batch(n(form=form, bank=bank), bank=bank, form=form, version=batch_version),
        bank=bank, version=file_version,
    ))

    group, = returned.batches
    payment, = group.payments
    vehicle = payment.guide.vehicle
    assert (group.form, payment.guide.tax_code, payment.guide.period, payment.guide.principal) == (form, form, None, None)
    assert (
        payment.guide.revenue_code, payment.guide.registration_type, payment.guide.registration_number,
        vehicle.exercise, vehicle.renavam, vehicle.state, vehicle.municipality, vehicle.plate,
        vehicle.payment_option, vehicle.withdrawal_option, vehicle.new_renavam,
    ) == expected
    assert not payment.is_settled


@pytest.mark.parametrize("form", ("25", "26", "27"))
def test_inter_tax_return_keeps_vehicle_tax_forms_out_of_its_profile(form):
    with pytest.raises(ValueError):
        parse_inter_tax_return(content(
            batch(n(form=form, bank="077"), bank="077", form=form, version="000"),
            bank="077", version="103",
        ))


def test_reads_form_specific_guide_fields():
    gps, = parse_cecred_tax_return(content(batch(n(), version="045"))).batches[0].payments
    darf, = parse_cecred_tax_return(content(batch(n(form="16"), form="16", version="045"))).batches[0].payments
    simples, = parse_cecred_tax_return(content(batch(n(form="18"), form="18", version="045"))).batches[0].payments

    assert (gps.guide.period, gps.guide.principal, gps.guide.other_entities) == ("112026", Decimal("123.45"), Decimal("0.00"))
    assert (darf.guide.reference, darf.guide.principal, darf.guide.penalty, darf.guide.interest, darf.guide.due_date) == (
        "00000000000000001", Decimal("120.00"), Decimal("2.34"), Decimal("1.11"), date(2026, 12, 10),
    )
    assert (simples.guide.gross_revenue, simples.guide.percentage, simples.guide.principal) == (
        Decimal("9999.99"), Decimal("12345.67"), Decimal("120.00"),
    )


def test_preserves_repeated_b_w_z_physical_complements_and_terminal_ctrl_z():
    returned = parse_inter_tax_return(content(
        batch(
            n(bank="077"),
            complement("B", bank="077", sequence=2),
            complement("B", bank="077", sequence=3),
            complement("W", bank="077", sequence=4),
            complement("W", bank="077", sequence=5),
            complement("Z", bank="077", sequence=6),
            complement("Z", bank="077", sequence=7),
            bank="077", version="000",
        ),
        bank="077", version="103", terminal_ctrl_z=True,
    ))

    payment, = returned.batches[0].payments
    assert [(item.segment, item.sequence, item.occurrences) for item in payment.complements] == [
        ("B", 2, ("00",)), ("B", 3, ("00",)), ("W", 4, ("00",)), ("W", 5, ("00",)),
        ("Z", 6, ("00",)), ("Z", 7, ("00",)),
    ]
    assert all(item.raw_fields.startswith(f"COMPLEMENTO {item.segment}") for item in payment.complements)
    assert not payment.is_settled


def test_never_sets_settlement_even_with_success_occurrence_and_z():
    returned = parse_cecred_tax_return(content(batch(
        n(), complement("Z"), version="045",
    )))

    assert not returned.batches[0].payments[0].is_settled


@pytest.mark.parametrize("data", [
    b"",
    content(batch(n(), version="045"), bank="077", version="103"),
    content(batch(n(), version="045"), version="999"),
    content(batch(n(), version="999")),
    content(batch(n((133, "17"), form="16"), form="16", version="045")),
    content(batch(n(), version="045"), file_type="1"),
    content(batch(complement("W", sequence=1), version="045")),
    content(batch(n(), complement("Z"), complement("W", sequence=3), version="045")),
    content(batch(n(), version="045", tail_count=99)),
    content(batch(n(), version="045"), file_count=99),
])
def test_rejects_other_profiles_inconsistent_guides_and_invalid_physical_or_count_envelopes(data):
    with pytest.raises(ValueError):
        parse_cecred_tax_return(data)
