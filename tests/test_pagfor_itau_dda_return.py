from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


COMPANY_DOCUMENT = "12345678000195"
COMPANY_REGISTRATION = "0" + COMPANY_DOCUMENT
BARCODE = "34196166400000123451234567890123456789012345"


def detail(marker, sequence, lot, *fields):
    return record((1, f"341{lot:04}3{sequence:05}{marker}"), *fields)


def g(*fields, lot=1, seq=1, movement="01"):
    return detail(
        f"G {movement}", seq, lot,
        (18, BARCODE), (62, "2"), (63, COMPANY_REGISTRATION), (78, "CEDENTE DDA"),
        (108, "18122026"), (116, f"{12345:015}"), (131, f"{10000:015}"), (146, "09"),
        (148, "DOCUMENTO-12345"), (163, "12345"), (168, "6"),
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
        (161, "INSTRUCAO UM"), (201, "INSTRUCAO DOIS"), *fields,
    )


def batch(*details, lot=1, version="022", total=12345, currency_quantity=10000, header_fields=(), trailer_fields=()):
    return [
        record(
            (1, f"341{lot:04}1I0300{version}"), (18, "2"), (19, COMPANY_REGISTRATION),
            (54, "00000"), (60, "000000000000"), (74, "EMPRESA DDA"), *header_fields,
        ),
        *details,
        record(
            (1, f"341{lot:04}5"), (18, f"{len(details) + 2:06}{total:018}{currency_quantity:018}"),
            *trailer_fields,
        ),
    ]


def content(*lots, header_fields=(), trailer_fields=()):
    rows = [
        record(
            (1, "34100000"), (18, "2"), (19, COMPANY_DOCUMENT), (53, "00000"), (59, "000000000000"),
            (73, "EMPRESA DDA"), (103, "BANCO ITAU SA"), (143, "216122026120000000045084"), *header_fields,
        ),
    ]
    for lot in lots:
        rows.extend(lot)
    return b"\r\n".join(rows + [
        record((1, "34199999"), (18, f"{len(lots):06}{len(rows) + 1:06}"), *trailer_fields),
    ]) + b"\r\n"


def parse(*lots, **kwargs):
    return pagfor.parse_itau_dda_return(content(*lots, **kwargs))


def test_reads_complete_itau_dda_capture_without_creating_payment_state():
    result = parse(batch(g(), h()))

    assert isinstance(result, pagfor.ItauDdaReturn)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("084", 45, date(2026, 12, 16))
    group, = result.batches
    assert (group.number, group.company_registration_type, group.company_registration_number, group.company_name) == (
        1, "2", COMPANY_REGISTRATION, "EMPRESA DDA",
    )
    assert (group.total_amount, group.total_currency_quantity) == (Decimal("123.45"), Decimal("0.10000"))

    title, = group.titles
    assert (title.sequence, title.movement, title.barcode, title.interest_code) == (1, "01", BARCODE, "1")
    assert (title.creditor.registration_type, title.creditor.registration_number, title.creditor.name) == (
        "2", COMPANY_REGISTRATION, "CEDENTE DDA",
    )
    assert (title.due_date, title.nominal_amount, title.currency_quantity, title.currency_code) == (
        date(2026, 12, 18), Decimal("123.45"), Decimal("0.10000"), "09",
    )
    assert (title.document_number, title.collecting_branch, title.collecting_branch_digit) == (
        "DOCUMENTO-12345", "12345", "6",
    )
    assert (title.discount_one_date, title.discount_one_amount, title.protest_code, title.protest_days) == (
        date(2026, 12, 10), Decimal("5.00"), "3", "00",
    )
    assert not hasattr(title, "is_settled")

    assert (title.h.sequence, title.h.movement, title.h.guarantor.name) == (2, "01", "AVALISTA DDA")
    assert (title.h.discount_two_amount, title.h.discount_three_amount, title.h.fine_amount) == (
        Decimal("1.00"), Decimal("2.50"), Decimal("3.25"),
    )
    assert (title.h.allowance_amount, title.h.instruction_one, title.h.instruction_two) == (
        Decimal("0.75"), "INSTRUCAO UM", "INSTRUCAO DOIS",
    )
    assert len(title.raw_segments) == 2


def test_preserves_special_dates_and_uses_two_decimal_places_for_variable_currency():
    title, = parse(batch(g(
        (108, "11111111"), (116, "000000001234500"), (131, "000000000010000"), (146, "02"),
        (182, "99999999"), (206, "11111111"), (232, "99999999"),
    ), h(), total=1234500, currency_quantity=10000)).batches[0].titles

    assert (title.due_date_raw, title.due_date, title.issued_on_raw, title.issued_on) == (
        "11111111", None, "99999999", None,
    )
    assert (title.discount_one_date_raw, title.discount_one_date, title.deadline_date_raw, title.deadline_date) == (
        "11111111", None, "99999999", None,
    )
    assert title.nominal_amount_raw == "000000001234500"
    assert title.nominal_amount == Decimal("12345.00")
    assert title.currency_quantity == Decimal("0.10000")


def test_keeps_repeated_titles_and_their_events_for_conference():
    result = parse(batch(g(), h(), g(seq=3, movement="06"), h(seq=4, movement="06"), total=24690, currency_quantity=20000))
    titles = result.batches[0].titles

    assert [(title.barcode, title.movement) for title in titles] == [(BARCODE, "01"), (BARCODE, "06")]
    assert result.batches[0].total_amount == Decimal("246.90")


@pytest.mark.parametrize("data", [
    content(batch(g(), h(), version="021")),
    content(batch(g(), h(), header_fields=((12, "  "),))),
    content(batch(g())),
    content(batch(h(), g(seq=2))),
    content(batch(g(), h(movement="02"))),
    content(batch(g((169, "X")), h())),
    content(batch(g((240, " ")), h())),
    content(batch(g(), h(), header_fields=((104, "X"),))),
    content(batch(g(), h(), trailer_fields=((60, "X"),))),
    content(batch(g(), h(), trailer_fields=((18, f"{5:06}{12345:018}{10000:018}"),))),
    content(batch(g(), h(), total=99999)),
    content(batch(g(), h(), currency_quantity=9999)),
    content(batch(g(), h()), header_fields=((167, "X"),)),
])
def test_rejects_invalid_itau_dda_structure(data):
    with pytest.raises(ValueError):
        pagfor.parse_itau_dda_return(data)


def test_requires_bytes():
    with pytest.raises(TypeError):
        pagfor.parse_itau_dda_return("retorno")
