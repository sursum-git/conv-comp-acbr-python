from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_santander_dda_return
from pagfor_bb_return_fixtures import record


COMPANY_REGISTRATION = "012345678000195"
BARCODE = "03396166400000123451234567890123456789012345"


def detail(marker, sequence, lot, *fields):
    return record((1, f"033{lot:04}3{sequence:05}{marker}"), *fields)


def g(*fields, lot=1, seq=1, movement="01"):
    return detail(
        f"G {movement}", seq, lot,
        (18, BARCODE), (62, "2"), (63, COMPANY_REGISTRATION), (78, "CEDENTE DDA"),
        (108, "18122026"), (116, f"{12345:015}"), (131, "000000000010000"), (146, "09"),
        (148, "DOCUMENTO-12345"), (163, "12345"), (168, "6"), (169, "SAO PAULO"),
        (179, "1"), (180, "02"), (182, "01122026"), (190, f"{12:015}"),
        (205, "1"), (206, "10122026"), (214, f"{500:015}"), (229, "3"), (230, "00"),
        (232, "18122026"), (240, "1"), *fields,
    )


def h(*fields, lot=1, seq=2, movement="01"):
    return detail(
        f"H {movement}", seq, lot,
        (18, "2"), (19, COMPANY_REGISTRATION), (34, "AVALISTA DDA"),
        (74, "1"), (75, "10122026"), (83, f"{100:015}"),
        (98, "2"), (99, "11122026"), (107, f"{250:015}"),
        (122, "2"), (123, "19122026"), (131, f"{325:015}"), (146, f"{75:015}"),
        (161, "MENSAGEM UM"), (201, "MENSAGEM DOIS"), *fields,
    )


def y53(*fields, lot=1, seq=3, movement="01", optional_id="53"):
    return detail(
        f"Y {movement}{optional_id}", seq, lot,
        (20, "02"), (22, "03"), (24, "2"), (25, f"{15000:015}"),
        (40, "1"), (41, f"{125000:015}"), (56, "0" * 185), *fields,
    )


def batch(*details, lot=1, version="020", total=12345, header_fields=(), trailer_fields=()):
    return [
        record(
            (1, f"033{lot:04}1I03  {version}"), (18, "2"), (19, COMPANY_REGISTRATION),
            (34, "00331234000000123456"), (54, "01234"), (59, "0"), (60, "000000005476"),
            (72, "7"), (74, "EMPRESA DDA"), *header_fields,
        ),
        *details,
        record(
            (1, f"033{lot:04}5"), (18, f"{len(details) + 2:06}{total:018}" + "0" * 18),
            *trailer_fields,
        ),
    ]


def content(*lots, header_fields=(), trailer_fields=()):
    rows = [
        record(
            (1, "03300000"), (18, "2"), (19, "AB345678000195"), (33, "00331234000000123456"),
            (53, "01234"), (58, "0"), (59, "000000005476"), (71, "7"), (73, "EMPRESA DDA"),
            (103, "BANCO SANTANDER"), (143, "21612202613450100002206001600"), *header_fields,
        ),
    ]
    for lot in lots:
        rows.extend(lot)
    return b"\r\n".join(rows + [
        record((1, "03399999"), (18, f"{len(lots):06}{len(rows) + 1:06}"), *trailer_fields),
    ]) + b"\r\n"


def parse(*lots, **kwargs):
    return parse_santander_dda_return(content(*lots, **kwargs))


def test_reads_complete_santander_dda_capture_without_creating_payment_state():
    result = parse(batch(g(), h(), y53()))

    assert (result.file_version, result.file_sequence, result.generated_on) == ("060", 22, date(2026, 12, 16))
    group, = result.batches
    assert (group.number, group.company_registration_type, group.company_registration_number) == (
        1, "2", COMPANY_REGISTRATION,
    )
    assert (group.agreement_code, group.debit_branch, group.debit_account, group.company_name) == (
        "00331234000000123456", "01234", "000000005476", "EMPRESA DDA",
    )
    assert group.total_amount == Decimal("123.45")

    title, = group.titles
    assert (title.sequence, title.movement, title.barcode) == (1, "01", BARCODE)
    assert (title.creditor.registration_type, title.creditor.registration_number, title.creditor.name) == (
        "2", COMPANY_REGISTRATION, "CEDENTE DDA",
    )
    assert (title.due_date, title.due_date_raw, title.nominal_amount, title.currency_quantity, title.currency_code) == (
        date(2026, 12, 18), "18122026", Decimal("123.45"), Decimal("0.10000"), "09",
    )
    assert (title.document_number, title.collecting_branch, title.collection_city) == (
        "DOCUMENTO-12345", "12345", "SAO PAULO",
    )
    assert (title.discount_one_date, title.discount_one_amount, title.protest_code, title.title_type) == (
        date(2026, 12, 10), Decimal("5.00"), "3", "1",
    )
    assert not hasattr(title, "is_settled")

    assert title.h is not None
    assert (title.h.sequence, title.h.movement, title.h.guarantor.name) == (2, "01", "AVALISTA DDA")
    assert (title.h.discount_two_amount, title.h.discount_three_amount, title.h.fine_amount) == (
        Decimal("1.00"), Decimal("2.50"), Decimal("3.25"),
    )
    assert (title.h.allowance_amount, title.h.message_one, title.h.message_two) == (
        Decimal("0.75"), "MENSAGEM UM", "MENSAGEM DOIS",
    )

    assert title.y53 is not None
    assert (title.y53.sequence, title.y53.movement, title.y53.payment_type, title.y53.payment_count) == (
        3, "01", "02", 3,
    )
    assert (title.y53.maximum_value, title.y53.minimum_value) == (Decimal("150.00"), Decimal("1.25000"))
    assert len(title.raw_segments) == 3


@pytest.mark.parametrize("with_h,with_y53", [(False, False), (True, False), (False, True), (True, True)])
def test_accepts_the_dda_optional_segment_combinations(with_h, with_y53):
    rows = [g()]
    if with_h:
        rows.append(h(seq=len(rows) + 1))
    if with_y53:
        rows.append(y53(seq=len(rows) + 1))

    title, = parse(batch(*rows)).batches[0].titles
    assert (title.h is not None, title.y53 is not None) == (with_h, with_y53)


def test_preserves_special_dates_and_reads_variable_currency_with_five_decimal_places():
    title, = parse(batch(g(
        (108, "11111111"), (116, "000000001234500"), (131, "000000000010000"), (146, "02"),
        (182, "99999999"), (206, "11111111"), (232, "99999999"),
    ))).batches[0].titles

    assert (title.due_date_raw, title.due_date, title.issued_on_raw, title.issued_on) == (
        "11111111", None, "99999999", None,
    )
    assert (title.discount_one_date_raw, title.discount_one_date, title.deadline_date_raw, title.deadline_date) == (
        "11111111", None, "99999999", None,
    )
    assert title.nominal_amount_raw == "000000001234500"
    assert title.nominal_amount == Decimal("12.34500")
    assert title.currency_quantity == Decimal("0.10000")


def test_keeps_repeated_titles_and_their_events_for_conference():
    result = parse(batch(g(), g(seq=2, movement="06"), total=24690))
    titles = result.batches[0].titles

    assert [(title.barcode, title.movement) for title in titles] == [(BARCODE, "01"), (BARCODE, "06")]
    assert result.batches[0].total_amount == Decimal("246.90")


@pytest.mark.parametrize("data", [
    content(batch(g(), version="021")),
    content(batch(h())),
    content(batch(g(), y53(seq=2), h(seq=3))),
    content(batch(g(), y53(seq=2, optional_id="52"))),
    content(batch(g(), y53((56, "X"), seq=2))),
    content(batch(g(), header_fields=((104, "X"),))),
    content(batch(g(), trailer_fields=((42, " " * 18),))),
    content(batch(g(), trailer_fields=((18, f"{4:06}{12345:018}"),))),
    content(batch(g()), trailer_fields=((30, "X"),)),
])
def test_rejects_invalid_santander_dda_structure(data):
    with pytest.raises(ValueError):
        parse_santander_dda_return(data)


def test_requires_bytes():
    with pytest.raises(TypeError):
        parse_santander_dda_return("retorno")
