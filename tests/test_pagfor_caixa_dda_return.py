from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


COMPANY_DOCUMENT = "12345678000195"
COMPANY_REGISTRATION = "0" + COMPANY_DOCUMENT
BARCODE = "10496166400000123451234567890123456789012345"


def detail(marker, sequence, lot, *fields):
    return record((1, f"104{lot:04d}3{sequence:05d}{marker}"), *fields)


def g(*fields, lot=1, seq=1, movement="01"):
    return detail(
        f"G {movement}", seq, lot,
        (18, BARCODE), (62, "2"), (63, COMPANY_REGISTRATION), (78, "CEDENTE DDA"),
        (108, "18122026"), (116, f"{12345:015d}"), (131, f"{10000:015d}"), (146, "09"),
        (148, "DOCUMENTO-12345"), (163, "12345"), (168, "6"), (169, "SAO PAULO"),
        (179, "1"), (180, "02"), (182, "01122026"), (190, f"{12:015d}"),
        (205, "1"), (206, "10122026"), (214, f"{500:015d}"), (229, "3"), (230, "00"),
        (232, "18122026"), *fields,
    )


def h(*fields, lot=1, seq=2, movement="01"):
    return detail(
        f"H {movement}", seq, lot,
        (18, "2"), (19, COMPANY_REGISTRATION), (34, "AVALISTA DDA"),
        (74, "1"), (75, "10122026"), (83, f"{100:015d}"),
        (98, "2"), (99, "11122026"), (107, f"{250:015d}"),
        (122, "2"), (123, "19122026"), (131, f"{325:015d}"), (146, f"{75:015d}"),
        (161, "MENSAGEM UM"), (201, "MENSAGEM DOIS"), *fields,
    )


def y03(*fields, lot=1, seq=3, movement="01", optional_id="03"):
    return detail(
        f"Y {movement}{optional_id}", seq, lot,
        (20, "2"), (21, COMPANY_REGISTRATION), (36, "PAGADOR DDA"), (76, "RUA DAS FLORES, 100"),
        (116, "CENTRO"), (131, "60000"), (136, "123"), (139, "FORTALEZA"), (154, "CE"), *fields,
    )


def batch(*details, lot=1, version="041", total=0, currency_quantity=0, debit_notice="000000",
          header_fields=(), trailer_fields=()):
    return [
        record(
            (1, f"104{lot:04d}1I03  {version}"), (18, "2"), (19, COMPANY_REGISTRATION),
            (34, "123456"), (40, "03"), (42, "9876"), (46, "PT"), (54, "00123"), (59, "X"),
            (60, "000000004321"), (72, "2"), (74, "EMPRESA DDA"), *header_fields,
        ),
        *details,
        record(
            (1, f"104{lot:04d}5"),
            (18, f"{len(details) + 2:06d}{total:018d}{currency_quantity:018d}{debit_notice}"),
            *trailer_fields,
        ),
    ]


def content(*lots, header_fields=(), trailer_fields=()):
    rows = [
        record(
            (1, "10400000"), (41, "T"), (143, "2"), (144, "16122026"), (158, "000045"), (164, "080"),
            *header_fields,
        ),
    ]
    for lot in lots:
        rows.extend(lot)
    return b"\r\n".join(rows + [
        record((1, "10499999"), (18, f"{len(lots):06d}{len(rows) + 1:06d}000000"), *trailer_fields),
    ]) + b"\r\n"


def parse(*lots, **kwargs):
    return pagfor.parse_caixa_dda_return(content(*lots, **kwargs))


def test_reads_complete_caixa_dda_capture_without_creating_payment_state():
    result = parse(batch(g(), h(), y03()))

    assert isinstance(result, pagfor.CaixaDdaReturn)
    assert (result.file_version, result.file_sequence, result.generated_on, result.environment) == (
        "080", 45, date(2026, 12, 16), "T",
    )
    group, = result.batches
    assert (group.number, group.company_registration_type, group.company_registration_number) == (
        1, "2", COMPANY_REGISTRATION,
    )
    assert (group.agreement_code, group.commitment_type, group.commitment_code) == ("123456", "03", "9876")
    assert (group.debit_branch, group.debit_branch_digit, group.debit_account, group.debit_account_digit) == (
        "00123", "X", "000000004321", "2",
    )
    assert (group.company_name, group.total_amount, group.total_currency_quantity, group.debit_notice) == (
        "EMPRESA DDA", Decimal("0.00"), Decimal("0.00000"), "000000",
    )

    title, = group.titles
    assert (title.sequence, title.movement, title.barcode) == (1, "01", BARCODE)
    assert (title.beneficiary.registration_type, title.beneficiary.registration_number, title.beneficiary.name) == (
        "2", COMPANY_REGISTRATION, "CEDENTE DDA",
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
    assert (title.h.sequence, title.h.movement, title.h.guarantor.name) == (2, "01", "AVALISTA DDA")
    assert (title.h.discount_two_amount, title.h.discount_three_amount, title.h.fine_amount) == (
        Decimal("1.00"), Decimal("2.50"), Decimal("3.25"),
    )
    assert (title.h.allowance_amount, title.h.message_one, title.h.message_two) == (
        Decimal("0.75"), "MENSAGEM UM", "MENSAGEM DOIS",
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
    title, = parse(batch(
        g(
            (108, "11111111"), (116, "000000001234500"), (131, "000000000010000"), (146, "02"),
            (182, "99999999"), (206, "11111111"), (232, "99999999"),
        ),
        h((75, "11111111"), (99, "99999999"), (123, "11111111")),
    )).batches[0].titles

    assert (title.due_date_raw, title.due_date, title.issued_on_raw, title.issued_on) == (
        "11111111", None, "99999999", None,
    )
    assert (title.discount_one_date_raw, title.discount_one_date, title.deadline_date_raw, title.deadline_date) == (
        "11111111", None, "99999999", None,
    )
    assert title.nominal_amount_raw == "000000001234500"
    assert title.nominal_amount == Decimal("12.34500")
    assert title.currency_quantity == Decimal("0.10000")
    assert title.h is not None
    assert (title.h.discount_two_date, title.h.discount_three_date, title.h.fine_starts_on) == (None, None, None)


def test_keeps_repeated_titles_and_events_without_comparing_detailed_values_to_the_trailer():
    result = parse(batch(g(), g(seq=2, movement="06")))
    titles = result.batches[0].titles

    assert [(title.barcode, title.movement) for title in titles] == [(BARCODE, "01"), (BARCODE, "06")]
    assert result.batches[0].total_amount == Decimal("0.00")


@pytest.mark.parametrize("data", [
    content(batch(g(), version="040")),
    content(batch(g(), header_fields=((17, "X"),))),
    content(batch(g(), header_fields=((9, "C"),))),
    content(batch(g(), header_fields=((10, "20"),))),
    content(batch(g(), header_fields=((12, "01"),))),
    content(batch(h())),
    content(batch(y03(seq=1))),
    content(batch(g(), y03(seq=2), h(seq=3))),
    content(batch(g(), h(), h(seq=3))),
    content(batch(g(), y03(seq=2), y03(seq=3))),
    content(batch(g(), h(seq=3))),
    content(batch(g(), y03(seq=2, optional_id="51"))),
    content(batch(g(), y03((15, "X"), seq=2))),
    content(batch(g(), y03(seq=2, movement="02"))),
    content(batch(g(), y03((156, "X"), seq=2))),
    content(batch(g((15, "X")))),
    content(batch(g((240, "X")))),
    content(batch(g(), h((15, "X")))),
    content(batch(g(), trailer_fields=((66, "X"),))),
    content(batch(g()), trailer_fields=((18, f"{4:06d}{0:018d}{0:018d}000000"),)),
    content(batch(g()), trailer_fields=((24, "A" * 18),)),
    content(batch(g()), trailer_fields=((42, "A" * 18),)),
    content(batch(g()), trailer_fields=((60, "ABCDEF"),)),
    content(batch(g(), currency_quantity=1)),
    content(batch(g(), debit_notice="000001")),
    content(batch(g(), total=0), header_fields=((172, "PIX"),)),
    content(batch(g()), header_fields=((143, "1"),)),
    content(batch(g()), header_fields=((164, "079"),)),
    content(batch(g()), header_fields=((158, "000000"),)),
    content(batch(g()), trailer_fields=((18, f"{1:06d}{4:06d}000000"),)),
])
def test_rejects_invalid_caixa_dda_structure(data):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_dda_return(data)


def test_requires_bytes_and_does_not_accept_production():
    data = content(batch(g()))

    with pytest.raises(TypeError):
        pagfor.parse_caixa_dda_return("retorno")
    with pytest.raises(TypeError):
        pagfor.parse_caixa_dda_return(data, production=True)
