from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_sicredi_account_return import ORIGIN, return_file, z


CNPJ = "12345678000195"


def n(*changes, form="17", lot=1, sequence=1):
    complements = {
        "17": "2100  01" + CNPJ + "17" + "112026" + f"{12345:015d}" + "0" * 30 + " " * 45,
        "16": "0561  01" + CNPJ + "16" + "01112026" + "00000000000000001" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + "10122026" + " " * 18,
        "18": "6106  01" + CNPJ + "18" + "01112026" + f"{999999:015d}" + f"{1234567:07d}" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + " " * 21,
    }
    return record(
        (1, f"748{lot:04d}3{sequence:05d}N000"),
        (18, "GPS-0001"),
        (58, "CONTRIBUINTE"),
        (88, "10122026"),
        (96, f"{12345:015d}"),
        (111, complements[form]),
        (231, "00"),
        *changes,
    )


def batch(*details, lot=1, form="17", version="012", total=12345, head=(), tail=()):
    return [
        record((1, f"748{lot:04d}1C22{form}{version}"), (18, ORIGIN), (223, "01"), *head),
        *details,
        record((1, f"748{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18), *tail),
    ]


def test_sicredi_tax_return_reads_gps_nz_current_profile_and_settles_in_production():
    returned = pagfor.parse_sicredi_tax_return(return_file(batch(n(), z(sequence=2))), production=True)

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("089", 8, date(2026, 12, 11))
    group, = returned.batches
    assert (group.form, group.version, group.total_amount) == ("17", "012", Decimal("123.45"))
    payment, = group.payments
    assert payment.is_settled
    assert payment.payer_reference == "GPS-0001"
    assert payment.guide.revenue_code == "2100"
    assert payment.guide.registration_number == CNPJ
    assert payment.guide.principal == Decimal("123.45")
    assert payment.authentication is not None


def test_sicredi_tax_return_reads_darf_nz_current_profile_and_settles_in_production():
    returned = pagfor.parse_sicredi_tax_return(return_file(batch(n(form="16"), z(sequence=2), form="16")), production=True)

    payment, = returned.batches[0].payments
    assert payment.is_settled
    assert payment.guide.revenue_code == "0561"
    assert payment.guide.period == "01112026"
    assert payment.guide.reference == "00000000000000001"
    assert payment.guide.principal == Decimal("120.00")
    assert payment.guide.penalty == Decimal("2.34")
    assert payment.guide.interest == Decimal("1.11")


def test_sicredi_tax_return_reads_darf_simples_nz_current_profile_and_settles_in_production():
    returned = pagfor.parse_sicredi_tax_return(return_file(batch(n(form="18"), z(sequence=2), form="18")), production=True)

    payment, = returned.batches[0].payments
    assert payment.is_settled
    assert payment.guide.revenue_code == "6106"
    assert payment.guide.period == "01112026"
    assert payment.guide.gross_revenue == Decimal("9999.99")
    assert payment.guide.percentage == Decimal("12345.67")
    assert payment.guide.principal == Decimal("120.00")


def test_sicredi_tax_return_keeps_darf_with_historical_payment_date_for_review():
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((88, "01011900"), form="16"), z(sequence=2), form="16")), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.payment_date == date(1900, 1, 1)
    assert not payment.is_settled


def test_sicredi_tax_return_keeps_darf_with_future_period_for_review():
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((135, "12122026"), (205, "13122026"), form="16"), z(sequence=2), form="16")),
        production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.guide.period == "12122026"
    assert not payment.is_settled


@pytest.mark.parametrize("competence", ["122026", "132026"])
def test_sicredi_tax_return_keeps_gps_with_future_competence_for_review(competence):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((88, "10012026"), (135, competence)), z(sequence=2))), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.payment_date == date(2026, 1, 10)
    assert payment.guide.period == competence
    assert not payment.is_settled


@pytest.mark.parametrize(("form", "changes"), [
    ("16", ((135, "01011900"), (205, "01011900"))),
    ("18", ((135, "01011900"),)),
], ids=["darf", "darf-simples"])
def test_sicredi_tax_return_keeps_historical_tax_periods_for_review(form, changes):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n(*changes, form=form), z(sequence=2), form=form)), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.guide.period == "01011900"
    assert not payment.is_settled


@pytest.mark.parametrize(("detail", "receipt", "batch_options", "production"), [
    (n(), z(sequence=2), {}, False),
    (n((231, "03")), z(sequence=2), {}, True),
    (n((38, "BANCO")), z(sequence=2), {}, True),
    (n((119, "00000000000000")), z(sequence=2), {}, True),
    (n((133, "99")), z(sequence=2), {}, True),
    (n(), z(sequence=2, codes="03"), {}, True),
    (n(), z(sequence=2, filler="X"), {}, True),
    (n(), z(sequence=2), {"total": 12346}, True),
    (n(), z(sequence=2), {"head": ((231, "03"),)}, True),
], ids=[
    "non-production", "n-occurrence", "bank-reference", "invalid-registration", "wrong-tax-code",
    "z-occurrence", "z-filler", "inconsistent-total", "batch-occurrence",
])
def test_sicredi_tax_return_keeps_incomplete_confirmations_for_review(detail, receipt, batch_options, production):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(detail, receipt, **batch_options)), production=production,
    )

    payment, = returned.batches[0].payments
    assert payment.payer_reference == "GPS-0001"
    assert not payment.is_settled


@pytest.mark.parametrize(("head", "tail"), [
    (((231, "  00      "),), ()),
    ((), ((231, "        00"),)),
], ids=["header-shifted", "trailer-shifted"])
def test_sicredi_tax_return_keeps_shifted_batch_occurrences_for_review(head, tail):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n(), z(sequence=2), head=head, tail=tail)), production=True,
    )

    group, = returned.batches
    payment, = group.payments
    assert group.raw_header_occurrences == (head[0][1] if head else " " * 10)
    assert group.raw_trailer_occurrences == (tail[0][1] if tail else " " * 10)
    assert not payment.is_settled


@pytest.mark.parametrize("raw_occurrences", ["  00      ", "        00"])
def test_sicredi_tax_return_keeps_shifted_z_occurrences_for_review(raw_occurrences):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n(), z(sequence=2, codes=raw_occurrences))), production=True,
    )

    payment, = returned.batches[0].payments
    assert not payment.is_settled
    assert payment.raw_z_occurrences == raw_occurrences


@pytest.mark.parametrize("raw_occurrences", ["  00      ", "        00"])
def test_sicredi_tax_return_keeps_shifted_n_occurrences_for_review(raw_occurrences):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((231, raw_occurrences)), z(sequence=2))), production=True,
    )

    payment, = returned.batches[0].payments

    assert not payment.is_settled
    assert payment.raw_occurrences == raw_occurrences


@pytest.mark.parametrize("raw_z_occurrences", [" " * 10, "00" + " " * 8])
def test_sicredi_tax_accepts_blank_or_canonical_z_occurrences(raw_z_occurrences):
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n(), z(sequence=2, codes=raw_z_occurrences))), production=True,
    )

    payment, = returned.batches[0].payments

    assert payment.raw_z_occurrences == raw_z_occurrences
    assert payment.is_settled


def test_sicredi_tax_return_blocks_duplicate_payer_references():
    first = batch(n(), z(sequence=2))
    second = batch(
        n((111, "2101"), lot=2), z(sequence=2, lot=2, authentication="B" * 64, protocol="Q" * 25), lot=2,
    )

    returned = pagfor.parse_sicredi_tax_return(return_file(first, second), production=True)

    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)


def test_sicredi_tax_return_blocks_duplicate_fiscal_guides():
    first = batch(n(), z(sequence=2))
    second = batch(
        n((18, "GPS-0002"), lot=2), z(sequence=2, lot=2, authentication="B" * 64, protocol="Q" * 25), lot=2,
    )

    returned = pagfor.parse_sicredi_tax_return(return_file(first, second), production=True)

    assert [payment.payer_reference for group in returned.batches for payment in group.payments] == ["GPS-0001", "GPS-0002"]
    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)


@pytest.mark.parametrize("content", [
    return_file(batch(n(), z(sequence=2)), version="082"),
    return_file(batch(n(), z(sequence=2), version="042")),
])
def test_sicredi_tax_return_rejects_legacy_082_042_profiles(content):
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_tax_return(content)
