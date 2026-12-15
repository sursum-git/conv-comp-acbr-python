from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


OWNER = "2AB123456000195" + " " * 20 + "0000190001234567897 EMPRESA INTER"
BARCODE = "8" * 44


def o(*changes, lot=1, sequence=1, barcode=BARCODE, concessionaire="CONCESSIONARIA",
      due_date="12122026", payment_date="10122026", cents=12345, payer_reference="REF-001",
      our_number="00000000000000000042", codes="00"):
    fields = {
        1: f"077{lot:04d}3{sequence:05d}O000",
        18: barcode,
        62: concessionaire,
        92: due_date,
        100: payment_date,
        108: f"{cents:015d}",
        123: payer_reference,
        143: our_number,
        231: codes,
    }
    fields.update(changes)
    return record(*fields.items())


def detail(segment, *, lot=1, sequence=1):
    return record((1, f"077{lot:04d}3{sequence:05d}{segment}"))


def batch(*details, lot=1, service="20", form="11", version="046", total=12345, head="", tail=""):
    return [
        record((1, f"077{lot:04d}1C{service}{form}{version}"), (18, OWNER), (231, head)),
        *details,
        record((1, f"077{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}"), (231, tail)),
    ]


def content(*batches):
    rows = [row for group in batches for row in group]
    return b"\r\n".join([
        record((1, "07700000"), (18, OWNER), (103, "BANCO INTER"), (143, "21112202616300000000110701600")),
        *rows,
        record((1, "07799999"), (18, f"{len(batches):06d}{len(rows) + 2:06d}")),
    ])


def read(data, **kwargs):
    return pagfor.parse_inter_concession_return(data, **kwargs)


def test_reads_o_fields_and_never_settles_even_in_production():
    returned = read(content(batch(
        o(),
        o(sequence=2, payer_reference="REF-002", our_number="00000000000000000043"),
        total=24690,
    )), production=True)

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == (
        "107", 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.form, group.version, group.company_tax_id, group.total_amount) == (
        "11", "046", "AB123456000195", Decimal("246.90"),
    )
    first, second = group.payments
    assert (first.sequence, first.movement, first.barcode, first.concessionaire_name) == (
        1, "000", BARCODE, "CONCESSIONARIA",
    )
    assert (first.due_date, first.payment_date, first.payment_amount) == (
        date(2026, 12, 12), date(2026, 12, 10), Decimal("123.45"),
    )
    assert (first.payer_reference, first.our_number, first.occurrences, first.raw_occurrences) == (
        "REF-001", "00000000000000000042", ("00",), "00" + " " * 8,
    )
    assert first.raw_reserved == " " * 68
    assert second.our_number == "00000000000000000043"
    assert not first.is_settled and not second.is_settled


@pytest.mark.parametrize(("codes", "expected"), [("BD", ("BD",)), ("02", ("02",))])
def test_preserves_payment_occurrences_without_automatic_settlement(codes, expected):
    payment, = read(content(batch(o(codes=codes))), production=True).batches[0].payments

    assert payment.movement == "000"
    assert payment.occurrences == expected
    assert not payment.is_settled


def test_preserves_nonrejecting_batch_occurrences_for_manual_conciliation():
    group, = read(content(batch(o(), head="BD", tail="00"))).batches

    assert group.header_occurrences == ("BD",)
    assert group.trailer_occurrences == ("00",)
    assert not group.payments[0].is_settled


def test_preserves_failed_detail_without_amount_for_manual_conciliation():
    payment, = read(content(batch(o((108, " " * 15), codes="AR"), total=0))).batches[0].payments

    assert payment.payment_amount is None
    assert payment.occurrences == ("AR",)
    assert not payment.is_settled


def test_reads_multiple_inter_concession_batches():
    returned = read(content(
        batch(o(), lot=1),
        batch(o(lot=2, payer_reference="REF-002", our_number="00000000000000000043", cents=999), lot=2, total=999),
    ))

    assert [group.number for group in returned.batches] == [1, 2]
    assert [group.payments[0].payment_amount for group in returned.batches] == [Decimal("123.45"), Decimal("9.99")]


@pytest.mark.parametrize("data", [
    content(batch(o(), head="HA")),
    content(batch(o(), tail="HA")),
    content(batch(o(), total=12346)),
    content(batch(o(sequence=2))),
    content(batch(o(), detail("B", sequence=2))),
    content(batch(o(), detail("Z", sequence=2))),
    content(batch(o(), detail("W", sequence=2))),
    content(batch(o(), service="22")),
    content(batch(o(), form="13")),
    content(batch(o(), version="000")),
])
def test_rejects_invalid_inter_concession_structure(data):
    with pytest.raises(ValueError):
        read(data)
