from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


COMPANY_DOCUMENT = "12345678000195"
PARTY_DOCUMENT = "0" + COMPANY_DOCUMENT
ORIGIN = (
    "2" + COMPANY_DOCUMENT + "Conv-DDA".ljust(20) + "00123X0000000043212 " + "Empresa DDA"
)
BARCODE = "23796166400000123451234567890123456789012345"


def detail(marker, sequence, lot, *fields):
    return record((1, f"237{lot:04}3{sequence:05}{marker}"), *fields)


def g(*fields, lot=1, seq=1, movement="01"):
    return detail(
        f"G {movement}", seq, lot,
        (18, BARCODE), (62, "2"), (63, PARTY_DOCUMENT), (78, "CEDENTE DDA"),
        (108, "18122026"), (116, f"{12345:015}"), (131, f"{10000:015}"), (146, "09"),
        (148, "DOCUMENTO-12345"), (163, "12345"), (168, "6"), (169, "SAO PAULO"),
        (179, "1"), (180, "02"), (182, "01122026"), (190, f"{12:015}"),
        (205, "1"), (206, "10122026"), (214, f"{500:015}"), (229, "3"), (230, "00"),
        (232, "18122026"), *fields,
    )


def h(*fields, lot=1, seq=2, movement="01"):
    return detail(
        f"H {movement}", seq, lot,
        (18, "2"), (19, PARTY_DOCUMENT), (34, "AVALISTA DDA"),
        (74, "1"), (75, "10122026"), (83, f"{100:015}"),
        (98, "2"), (99, "11122026"), (107, f"{250:015}"),
        (122, "2"), (123, "19122026"), (131, f"{325:015}"), (146, f"{75:015}"),
        (161, "NOSSO-NUMERO-123"), (181, "RESERVADO BRADESCO"), (201, "MENSAGEM DDA"), *fields,
    )


def y03(*fields, lot=1, seq=3, movement="01", optional_id="03"):
    return detail(
        f"Y {movement}{optional_id}", seq, lot,
        (20, "2"), (21, PARTY_DOCUMENT), (36, "PAGADOR DDA"), (76, "RUA DAS FLORES, 100"),
        (116, "CENTRO"), (131, "60000"), (136, "123"), (139, "FORTALEZA"), (154, "CE"), *fields,
    )


def batch(*details, lot=1, version="022", total=12345, currency_quantity=10000, header_fields=(), trailer_fields=()):
    return [
        record((1, f"237{lot:04}1I03  {version}"), (18, ORIGIN), *header_fields),
        *details,
        record(
            (1, f"237{lot:04}5"),
            (18, f"{len(details) + 2:06}{total:018}{currency_quantity:018}000001"),
            *trailer_fields,
        ),
    ]


def content(*lots, header_fields=(), trailer_fields=()):
    rows = [
        record(
            (1, "23700000"), (18, ORIGIN), (103, "BANCO BRADESCO S.A"),
            (143, "21612202612000000004508901600"), *header_fields,
        ),
    ]
    for lot in lots:
        rows.extend(lot)
    return b"\r\n".join(rows + [
        record((1, "23799999"), (18, f"{len(lots):06}{len(rows) + 1:06}000000"), *trailer_fields),
    ]) + b"\r\n"


def parse(*lots, **kwargs):
    return pagfor.parse_bradesco_dda_return(content(*lots, **kwargs))


def test_reads_complete_bradesco_dda_capture_without_creating_payment_state():
    result = parse(batch(g(), h(), y03()))

    assert isinstance(result, pagfor.BradescoDdaReturn)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("089", 45, date(2026, 12, 16))
    group, = result.batches
    assert (group.number, group.company_registration_type, group.company_registration_number) == (1, "2", COMPANY_DOCUMENT)
    assert (group.agreement_code, group.debit_branch, group.debit_account, group.company_name) == (
        "Conv-DDA", "00123", "000000004321", "Empresa DDA",
    )
    assert (group.total_amount, group.total_currency_quantity, group.debit_notice) == (
        Decimal("123.45"), Decimal("0.10000"), "000001",
    )

    title, = group.titles
    assert (title.sequence, title.movement, title.barcode) == (1, "01", BARCODE)
    assert (title.beneficiary.registration_type, title.beneficiary.registration_number, title.beneficiary.name) == (
        "2", PARTY_DOCUMENT, "CEDENTE DDA",
    )
    assert (title.due_date, title.nominal_amount, title.currency_quantity, title.currency_code) == (
        date(2026, 12, 18), Decimal("123.45"), Decimal("0.10000"), "09",
    )
    assert (title.document_number, title.collecting_branch, title.collection_city) == (
        "DOCUMENTO-12345", "12345", "SAO PAULO",
    )
    assert (title.discount_one_date, title.discount_one_amount, title.protest_code, title.protest_days) == (
        date(2026, 12, 10), Decimal("5.00"), "3", "00",
    )
    assert not hasattr(title, "is_settled")

    assert title.h is not None
    assert (title.h.sequence, title.h.movement, title.h.guarantor.name, title.h.our_number) == (
        2, "01", "AVALISTA DDA", "NOSSO-NUMERO-123",
    )
    assert (title.h.discount_two_amount, title.h.discount_three_amount, title.h.fine_amount) == (
        Decimal("1.00"), Decimal("2.50"), Decimal("3.25"),
    )
    assert (title.h.allowance_amount, title.h.reserved_bank, title.h.message) == (
        Decimal("0.75"), "RESERVADO BRADESCO", "MENSAGEM DDA",
    )

    assert title.y03 is not None
    assert (title.y03.sequence, title.y03.movement, title.y03.payer.name, title.y03.payer.address) == (
        3, "01", "PAGADOR DDA", "RUA DAS FLORES, 100",
    )
    assert (title.y03.payer.postal_code, title.y03.payer.postal_suffix, title.y03.payer.city, title.y03.payer.state) == (
        "60000", "123", "FORTALEZA", "CE",
    )
    assert len(title.raw_segments) == 3


@pytest.mark.parametrize("with_h,with_y03", [(False, False), (True, False), (False, True), (True, True)])
def test_accepts_the_dda_optional_segment_combinations(with_h, with_y03):
    rows = [g()]
    if with_h:
        rows.append(h(seq=len(rows) + 1))
    if with_y03:
        rows.append(y03(seq=len(rows) + 1))

    title, = parse(batch(*rows)).batches[0].titles
    assert (title.h is not None, title.y03 is not None) == (with_h, with_y03)


def test_preserves_special_dates_and_reads_variable_currency_with_five_decimal_places():
    title, = parse(batch(g(
        (108, "11111111"), (116, "000000001234500"), (131, "000000000010000"), (146, "02"),
        (182, "99999999"), (206, "11111111"), (232, "99999999"),
    ), total=1234500, currency_quantity=10000)).batches[0].titles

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
    result = parse(batch(g(), g(seq=2, movement="06"), total=24690, currency_quantity=20000))
    titles = result.batches[0].titles

    assert [(title.barcode, title.movement) for title in titles] == [(BARCODE, "01"), (BARCODE, "06")]
    assert result.batches[0].total_amount == Decimal("246.90")


@pytest.mark.parametrize("data", [
    content(batch(g(), version="021")),
    content(batch(h())),
    content(batch(g(), y03(seq=2), h(seq=3))),
    content(batch(g(), y03(seq=2, optional_id="51"))),
    content(batch(g(), y03(seq=2, movement="02"))),
    content(batch(g(), y03((156, "X"), seq=2))),
    content(batch(g(), header_fields=((103, "X"),))),
    content(batch(g(), trailer_fields=((66, "X"),))),
    content(batch(g()), trailer_fields=((18, f"{4:06}{12345:018}{10000:018}000001"),)),
    content(batch(g()), trailer_fields=((24, f"{99999:018}"),)),
    content(batch(g(), currency_quantity=9999)),
    content(batch(g()), header_fields=((172, "PIX"),)),
])
def test_rejects_invalid_bradesco_dda_structure(data):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_dda_return(data)


def test_requires_bytes():
    with pytest.raises(TypeError):
        pagfor.parse_bradesco_dda_return("retorno")
