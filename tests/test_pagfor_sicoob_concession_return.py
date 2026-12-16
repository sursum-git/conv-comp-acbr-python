from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_sicoob_account_return import ORIGIN, contents, entry, z


BARCODE = "84690000000362700060002000102000000457986596"
OUR_NUMBER = "01234567890123456789"
PAYER = "000GUIA 7"


def o(*changes, seq=1, lot=1, barcode=BARCODE, cents=3627):
    return entry("O", (15, "000"), (18, barcode), (62, "Águas do Sul"), (92, "12122026"),
                 (100, "09122026"), (108, f"{cents:015d}"), (123, PAYER), (143, OUR_NUMBER), (231, "00"),
                 *changes, seq=seq, lot=lot)


def w1(*changes, seq=2, lot=1):
    return entry(
        "W", (15, "19"), (177, "01"), (179, "0418  "), (185, "01"),
        (187, "12345678000195"), (201, "1234567890123456"), (217, "123456789"),
        (226, "01"), (231, "00"), *changes, seq=seq, lot=lot,
    )


def batch(*details, lot=1, version="012", service="22", form="11", total=3627, header=(), trailer=()):
    return [record((1, f"756{lot:04d}1C{service}{form}{version}"), (18, ORIGIN), (223, "01"), *header), *details,
            record((1, f"756{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}"), *trailer)]


@pytest.mark.parametrize("barcode,cents", [
    (BARCODE, 3627),
    ("83890000001234512340000000000000000000000001", 12345),
    ("86650000000362700001234000000000000000000001", 3627),
])
def test_sicoob_o_z_preserves_offsets_and_reconciles_payment(barcode, cents):
    data = contents(batch(o(barcode=barcode, cents=cents), z(seq=2), total=cents))
    result = pagfor.parse_sicoob_concession_return(data, production=True)
    assert isinstance(result, pagfor.SicoobConcessionReturn)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("087", 1, date(2026, 12, 10))
    lot, = result.batches
    assert (lot.form, lot.version, lot.agreement_code, lot.total_amount) == ("11", "012", "COV00001", Decimal(cents) / 100)
    payment, = lot.payments
    assert (payment.barcode, payment.movement, payment.concessionaire_name) == (barcode, "000", "Águas do Sul")
    assert (payment.due_date, payment.payment_date) == (date(2026, 12, 12), date(2026, 12, 9))
    assert payment.payment_amount == Decimal(cents) / 100
    assert (payment.payer_reference, payment.our_number) == (PAYER, OUR_NUMBER)
    assert (payment.authentication.code, payment.authentication.protocol) == ("A" * 64, "P" * 25)
    assert payment.authentication.sequence == 2 and payment.is_settled
    assert not pagfor.parse_sicoob_concession_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("details,options", [
    ((o(),), {}), ((o((231, "BD")),), {}), ((o((15, "999"), (231, "BF")),), {}),
    ((o((231, "0001")), z(seq=2)), {}), ((o((231, "0000")), z(seq=2)), {}),
    ((o((123, " " + PAYER)), z(seq=2)), {}), ((o((143, "0" * 20)), z(seq=2)), {}),
    ((o((163, "X")), z(seq=2)), {}), ((o((100, "11122026")), z(seq=2)), {}),
    ((o(barcode="8461" + BARCODE[4:]), z(seq=2)), {}), ((o(cents=3628), z(seq=2)), {"total": 3628}),
    ((o(barcode="89650000000362701040002000102000000457986596"), z(seq=2)), {}),
    ((o(barcode="85650000000362701810002000102000000457986596"), z(seq=2)), {}),
    ((o(barcode="85640000000362701820002000102000000457986596"), z(seq=2)), {}),
    ((o(), z((104, "X"), seq=2)), {}), ((o(), z((231, "AJ"), seq=2)), {}),
    ((o(), z((79, " PROTOCOLO".ljust(25)), seq=2)), {}),
    ((o(), z(seq=2)), {"trailer": ((42, "0" * 24),)}), ((o(), z(seq=2)), {"total": 1}),
    ((o(), z(seq=2)), {"header": ((33, "OUTRO"),)}),
])
def test_sicoob_o_reads_unconfirmed_items_for_reconciliation(details, options):
    payment, = pagfor.parse_sicoob_concession_return(
        contents(batch(*details, **options)), production=True,
    ).batches[0].payments
    assert payment.our_number == details[0][142:162].decode().rstrip(" ")
    assert payment.raw_reserved == details[0][162:230].decode()
    assert not payment.is_settled


def test_sicoob_o_preserves_multiple_w_complements_and_its_z():
    w1 = entry("W", (15, "11"), (17, "PARCELA"), seq=2)
    w2 = entry("W", (15, "21"), (17, "COMPLEMENTO"), (231, "AJ"), seq=3)
    result = pagfor.parse_sicoob_concession_return(contents(batch(o(), w1, w2, z(seq=4))), production=True)
    payment, = result.batches[0].payments
    assert [w.sequence for w in payment.tax_complements] == [2, 3]
    assert payment.tax_complements[0].raw_fields == w1[14:].decode()
    assert payment.tax_complements[1].occurrences == ("AJ",)
    assert payment.authentication.sequence == 4 and not payment.is_settled


def test_sicoob_o_exposes_fgts_w1_alongside_raw_return_evidence():
    """Catches dropping structured FGTS data or the legacy raw audit data."""
    detail = w1()
    payment, = pagfor.parse_sicoob_concession_return(
        contents(batch(o(), detail, z(seq=3))), production=True,
    ).batches[0].payments

    fgts, = payment.fgts_w1_complements
    assert (fgts.sequence, fgts.tax_identifier, fgts.revenue_code) == (2, "01", "0418")
    assert (fgts.contributor_type, fgts.contributor_id) == ("01", "12345678000195")
    assert (fgts.fgts_identifier, fgts.seal_number, fgts.seal_digit, fgts.occurrences) == (
        "1234567890123456", "123456789", "01", ("00",),
    )
    assert [(item.sequence, item.raw_fields) for item in payment.tax_complements] == [
        (2, detail[14:].decode()),
    ]
    assert not payment.is_settled


def test_sicoob_o_keeps_only_confirmed_fgts_w1s_structured_and_in_physical_order():
    """Catches false FGTS decoding or reordering while retaining reconcilable W data."""
    first = w1(
        (179, " " * 6), (185, "XX"), (187, " " * 14), (217, " " * 9), (226, "  "),
        seq=2,
    )
    unknown = entry("W", (15, "11"), (17, "DESCONHECIDO"), seq=3)
    second = w1(seq=4)
    payment, = pagfor.parse_sicoob_concession_return(
        contents(batch(o(), first, unknown, second, z(seq=5))), production=True,
    ).batches[0].payments

    assert [(item.sequence, item.revenue_code, item.contributor_type, item.contributor_id) for item in payment.fgts_w1_complements] == [
        (2, "", "XX", ""), (4, "0418", "01", "12345678000195"),
    ]
    assert [item.sequence for item in payment.tax_complements] == [2, 3, 4]
    assert [item.raw_fields for item in payment.tax_complements] == [
        first[14:].decode(), unknown[14:].decode(), second[14:].decode(),
    ]
    assert payment.authentication.sequence == 5 and not payment.is_settled


def test_sicoob_o_preserves_invalid_w_occurrences_without_aborting_next_payment():
    """Catches an invalid W1 occurrence aborting the next physical O/W/Z group."""
    malformed = w1((231, "0 "), seq=2)
    valid = w1(seq=5)
    result = pagfor.parse_sicoob_concession_return(
        contents(batch(
            o(), malformed, z(seq=3),
            o((123, "SEGUNDO".ljust(20)), seq=4), valid, z(seq=6), total=7254,
        )), production=True,
    )
    first, second = result.batches[0].payments
    complement, = first.tax_complements

    assert complement.raw_fields == malformed[14:].decode()
    assert complement.raw_occurrences == malformed[230:].decode()
    assert complement.occurrences == () and not complement.occurrences_valid
    assert first.fgts_w1_complements == () and not first.is_settled
    assert [item.sequence for item in second.fgts_w1_complements] == [5]
    assert not second.is_settled


def test_sicoob_o_marks_invalid_non_fgts_w_occurrence_without_discarding_it():
    """Catches treating an unknown W with bad occurrence bytes as an absent W."""
    malformed = entry("W", (15, "11"), (231, "0 "), seq=2)
    payment, = pagfor.parse_sicoob_concession_return(
        contents(batch(o(), malformed, z(seq=3))), production=True,
    ).batches[0].payments
    complement, = payment.tax_complements

    assert complement.raw_fields == malformed[14:].decode()
    assert complement.raw_occurrences == malformed[230:].decode()
    assert complement.occurrences == () and not complement.occurrences_valid
    assert payment.fgts_w1_complements == () and not payment.is_settled


def test_sicoob_o_marks_empty_w_occurrence_as_valid_and_keeps_legacy_constructor():
    """Catches conflating an empty occurrence with an invalid one or breaking positional use."""
    empty = entry("W", (15, "11"), seq=2)
    payment, = pagfor.parse_sicoob_concession_return(
        contents(batch(o(), empty, z(seq=3))), production=True,
    ).batches[0].payments
    complement, = payment.tax_complements
    legacy = pagfor.SicoobConcessionReturnComplement(1, "CORPO", ())

    assert complement.raw_occurrences == " " * 10
    assert complement.occurrences == () and complement.occurrences_valid
    assert legacy.raw_occurrences == "" and legacy.occurrences_valid


@pytest.mark.parametrize("position,field", [(92, "due_date"), (100, "payment_date")])
@pytest.mark.parametrize("raw,expected", [
    ("01010001", date.min),
    ("02010001", date(1, 1, 2)),
    ("01011900", date(1900, 1, 1)),
    ("30061994", date(1994, 6, 30)),
])
def test_sicoob_o_keeps_dates_before_the_real_for_manual_reconciliation(position, field, raw, expected):
    data = contents(batch(o((position, raw)), z(seq=2)))
    payment, = pagfor.parse_sicoob_concession_return(data, production=True).batches[0].payments
    assert getattr(payment, field) == expected
    assert not payment.is_settled


def test_sicoob_o_accepts_the_first_day_of_the_real():
    data = contents(batch(o((92, "0107199401071994")), z(seq=2)))
    payment, = pagfor.parse_sicoob_concession_return(data, production=True).batches[0].payments
    assert payment.due_date == payment.payment_date == date(1994, 7, 1)
    assert payment.is_settled


@pytest.mark.parametrize("barcode", [
    "84650000000362700000002000102000000457986596",
    "84670000000362700060000000000000000000000000",
    "84630000000362700000000000000000000000000000",
    "86670000000362700001234000000000000000000000",
    "86690000000362700000000000000000000000000001",
    "88690000000362700000000000000000000000000000",
])
def test_sicoob_o_keeps_barcodes_with_incomplete_identity_for_manual_reconciliation(barcode):
    data = contents(batch(o(barcode=barcode), z(seq=2)))
    payment, = pagfor.parse_sicoob_concession_return(data, production=True).batches[0].payments
    assert payment.barcode == barcode
    assert payment.payment_amount == Decimal("36.27")
    assert not payment.is_settled


@pytest.mark.parametrize("identity", ["barcode", "our_number", "auth", "protocol"])
def test_sicoob_o_repeated_identity_disables_both_candidates(identity):
    code = "A" * 64 if identity == "auth" else "OUTRA".ljust(64)
    protocol = " " + "P" * 24 if identity == "protocol" else "OUTRO".ljust(25)
    barcode = BARCODE if identity == "barcode" else "85630000000362701830002000102000000457986596"
    ours = " " + OUR_NUMBER[:19] if identity == "our_number" else "OUTRO".ljust(20)
    cases = (batch(o((143, OUR_NUMBER[:19].ljust(20))), z((79, "P" * 24 + " "), seq=2)),
             batch(o((123, "GUIA 2"), (143, ours), lot=2, barcode=barcode), z((15, code), (79, protocol), seq=2, lot=2), lot=2))
    batches = pagfor.parse_sicoob_concession_return(contents(*cases), production=True).batches
    assert all(not lot.payments[0].is_settled for lot in batches)


@pytest.mark.parametrize("data", [
    contents(), contents(batch()), contents(batch(o(), version="045")), contents(batch(o(), service="20")),
    contents(batch(o()), header=((143, "1"),)), contents(batch(o()), header=((164, "089"),)),
    contents(batch(z(seq=1), o(seq=2))), contents(batch(o(), z(seq=1))), contents(batch(o(), z(seq=2), z(seq=3))),
    contents(batch(o(), z(seq=2), entry("W", seq=3))), contents(batch(o()), trailer=((24, "000012"),)),
])
def test_sicoob_o_rejects_wrong_profile_or_bad_record_linkage(data):
    with pytest.raises(ValueError):
        pagfor.parse_sicoob_concession_return(data)
