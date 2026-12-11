from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "2AB345678000195" + "COV00001".ljust(20) + "01234900000000054769" + "EMPRESA"
CNPJ = "12345678000195"


def n(*changes, form="17", lot=1, sequence=1):
    complements = {
        "17": "2100  01" + CNPJ + "17" + "112026" + f"{12345:015d}" + "0" * 30 + " " * 45,
        "16": "0561  01" + CNPJ + "16" + "01112026" + "00000000000000001" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + "10122026" + " " * 18,
        "18": "6106  01" + CNPJ + "18" + "01112026" + f"{999999:015d}" + f"{1234567:07d}" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + " " * 21,
    }
    return record(
        (1, f"756{lot:04d}3{sequence:05d}N000"),
        (18, "GPS-0001"),
        (38, "NOSSO-0001"),
        (58, "CONTRIBUINTE"),
        (88, "10122026"),
        (96, f"{12345:015d}"),
        (111, complements[form]),
        (231, "00"),
        *changes,
    )


def z(*changes, lot=1, sequence=2):
    return record(
        (1, f"756{lot:04d}3{sequence:05d}Z"),
        (15, "A" * 64),
        (79, "P" * 25),
        (231, "00"),
        *changes,
    )


def w(*changes, lot=1, sequence=2):
    return record(
        (1, f"756{lot:04d}3{sequence:05d}W"),
        (15, "COMPLEMENTO"),
        *changes,
    )


def batch(*details, lot=1, form="17", total=12345, head=(), tail=()):
    return [
        record((1, f"756{lot:04d}1C22{form}012"), (18, ORIGIN), (223, "01"), *head),
        *details,
        record((1, f"756{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}"), *tail),
    ]


def contents(*lots, header=(), trailer=()):
    rows = [record((1, "75600000"), (18, ORIGIN), (103, "SICOOB"), (143, "21012202615310200000108701600"), *header)]
    for lot in lots:
        rows.extend(lot)
    rows.append(record((1, "75699999"), (18, f"{len(lots):06}{len(rows) + 1:06}000000"), *trailer))
    return b"\r\n".join(rows) + b"\r\n"


def test_sicoob_tax_return_reads_gps_nz_and_settles_in_production():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n(), z())), production=True)

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("087", 1, date(2026, 12, 10))
    group, = returned.batches
    assert (group.form, group.version, group.total_amount) == ("17", "012", Decimal("123.45"))
    payment, = group.payments
    assert payment.is_settled
    assert payment.payer_reference == "GPS-0001"
    assert payment.guide.revenue_code == "2100"
    assert payment.guide.registration_number == CNPJ
    assert payment.guide.principal == Decimal("123.45")
    assert payment.authentication is not None


def test_sicoob_tax_return_accepts_valid_cpf_in_gps():
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((117, "02"), (119, "00052998224725")), z())), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.guide.registration_type == "02"
    assert payment.guide.registration_number == "00052998224725"
    assert payment.is_settled


def test_sicoob_tax_return_keeps_n_without_z_for_manual_review():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n())), production=True)

    payment, = returned.batches[0].payments
    assert payment.authentication is None
    assert not payment.is_settled


def test_sicoob_tax_return_reads_darf_nz_and_settles_in_production():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n(form="16"), z(), form="16")), production=True)

    payment, = returned.batches[0].payments
    assert payment.is_settled
    assert payment.guide.revenue_code == "0561"
    assert payment.guide.period == "01112026"
    assert payment.guide.reference == "00000000000000001"
    assert payment.guide.principal == Decimal("120.00")
    assert payment.guide.penalty == Decimal("2.34")
    assert payment.guide.interest == Decimal("1.11")


def test_sicoob_tax_return_reads_darf_simples_nz_and_settles_in_production():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n(form="18"), z(), form="18")), production=True)

    payment, = returned.batches[0].payments
    assert payment.is_settled
    assert payment.guide.revenue_code == "6106"
    assert payment.guide.gross_revenue == Decimal("9999.99")
    assert payment.guide.percentage == Decimal("12345.67")
    assert payment.guide.principal == Decimal("120.00")


def test_sicoob_tax_return_preserves_w_for_manual_review():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n(), w(), z(sequence=3))), production=True)

    payment, = returned.batches[0].payments
    assert len(payment.tax_complements) == 1
    assert payment.tax_complements[0].raw_fields.startswith("COMPLEMENTO")
    assert not payment.is_settled


def test_sicoob_tax_return_keeps_w_without_z_for_manual_review():
    returned = pagfor.parse_sicoob_tax_return(contents(batch(n(), w())), production=True)

    payment, = returned.batches[0].payments
    assert len(payment.tax_complements) == 1
    assert payment.authentication is None
    assert not payment.is_settled


@pytest.mark.parametrize(("detail", "receipt", "batch_options", "production"), [
    (n(), z(), {}, False),
    (n((231, "BD")), z(), {}, True),
    (n((231, "PD")), z(), {}, True),
    (n((119, "00000000000000")), z(), {}, True),
    (n((133, "99")), z(), {}, True),
    (n(), z((231, "03")), {}, True),
    (n(), z((104, "X")), {}, True),
    (n(), z(), {"total": 12346}, True),
    (n(), z(), {"head": ((231, "03"),)}, True),
], ids=[
    "non-production", "scheduled", "pending-signature", "invalid-registration", "wrong-tax-code",
    "z-occurrence", "z-filler", "inconsistent-total", "batch-occurrence",
])
def test_sicoob_tax_return_keeps_incomplete_confirmations_for_review(detail, receipt, batch_options, production):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(detail, receipt, **batch_options)), production=production,
    )

    payment, = returned.batches[0].payments
    assert payment.payer_reference == "GPS-0001"
    assert not payment.is_settled


@pytest.mark.parametrize(("head", "tail"), [
    (((231, "  00      "),), ()),
    ((), ((231, "        00"),)),
], ids=["header-shifted", "trailer-shifted"])
def test_sicoob_tax_return_keeps_shifted_batch_occurrences_for_review(head, tail):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n(), z(), head=head, tail=tail)), production=True,
    )

    group, = returned.batches
    payment, = group.payments
    assert group.raw_header_occurrences == (head[0][1] if head else " " * 10)
    assert group.raw_trailer_occurrences == (tail[0][1] if tail else " " * 10)
    assert not payment.is_settled


@pytest.mark.parametrize("raw_occurrences", ["  00      ", "        00"])
def test_sicoob_tax_return_keeps_shifted_z_occurrences_for_review(raw_occurrences):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n(), z((231, raw_occurrences)))), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.raw_z_occurrences == raw_occurrences
    assert not payment.is_settled


@pytest.mark.parametrize("raw_z_occurrences", [" " * 10, "00" + " " * 8])
def test_sicoob_tax_accepts_blank_or_canonical_z_occurrences(raw_z_occurrences):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n(), z((231, raw_z_occurrences)))), production=True,
    )

    payment, = returned.batches[0].payments

    assert payment.raw_z_occurrences == raw_z_occurrences
    assert payment.is_settled


@pytest.mark.parametrize("raw_occurrences", ["  00      ", "        00"])
def test_sicoob_tax_return_keeps_shifted_n_occurrences_for_review(raw_occurrences):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((231, raw_occurrences)), z())), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.raw_occurrences == raw_occurrences
    assert not payment.is_settled


@pytest.mark.parametrize("competence", ["122026", "132026"])
def test_sicoob_tax_return_keeps_gps_with_future_competence_for_review(competence):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n((88, "10012026"), (135, competence)), z())), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.guide.period == competence
    assert not payment.is_settled


@pytest.mark.parametrize(("form", "changes"), [
    ("16", ((135, "01011900"), (205, "01011900"))),
    ("18", ((135, "01011900"),)),
], ids=["darf", "darf-simples"])
def test_sicoob_tax_return_keeps_historical_tax_periods_for_review(form, changes):
    returned = pagfor.parse_sicoob_tax_return(
        contents(batch(n(*changes, form=form), z(), form=form)), production=True,
    )

    payment, = returned.batches[0].payments
    assert payment.guide.period == "01011900"
    assert not payment.is_settled


def test_sicoob_tax_return_blocks_duplicate_payer_references():
    first = batch(n(), z())
    second = batch(
        n((111, "2101"), lot=2), z((15, "B" * 64), (79, "Q" * 25), lot=2), lot=2,
    )

    returned = pagfor.parse_sicoob_tax_return(contents(first, second), production=True)

    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)


def test_sicoob_tax_return_blocks_duplicate_fiscal_guides():
    first = batch(n(), z())
    second = batch(
        n((18, "GPS-0002"), lot=2), z((15, "B" * 64), (79, "Q" * 25), lot=2), lot=2,
    )

    returned = pagfor.parse_sicoob_tax_return(contents(first, second), production=True)

    assert [payment.payer_reference for group in returned.batches for payment in group.payments] == ["GPS-0001", "GPS-0002"]
    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)


@pytest.mark.parametrize("field", ["our_number", "code", "protocol"])
def test_sicoob_tax_return_blocks_duplicate_bank_identities(field):
    def guide_rows(lot, identifier):
        detail_changes = ((38, identifier.ljust(20)),) if field == "our_number" else ()
        z_changes = ((15 if field == "code" else 79, identifier.ljust(64 if field == "code" else 25)),)
        return batch(n(*detail_changes, lot=lot), z(*z_changes, lot=lot), lot=lot)

    first = guide_rows(1, "ID-UNICO")
    second = guide_rows(2, "ID-UNICO")
    returned = pagfor.parse_sicoob_tax_return(contents(first, second), production=True)

    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)
