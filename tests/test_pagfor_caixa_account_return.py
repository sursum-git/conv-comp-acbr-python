from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ACCOUNT = "0012340003000001335 "
ORIGIN = "201234567000189001234"
AGREEMENT = "001234010098"


def change(row, start, value):
    return row[:start - 1] + value.encode("latin-1") + row[start - 1 + len(value):]


def a(sequence=1, reference="000028", occurrence="00"):
    return record((1, f"10400013{sequence:05d}A0000001040001230001000004567 "), (44, "João Favorecido"),
                  (74, reference), (93, "115122026BRL" + "0" * 15 + f"{12345:015d}"),
                  (147, "01N1150015122026" + f"{12345:015d}"), (218, "00"), (230, "0" + occurrence))


def b(sequence=2, document="100001234567890"):
    return record((1, f"10400013{sequence:05d}B"), (18, document), (128, "15122026" + "0" * 75))


def c_retention(sequence=3, income_tax=123, payment_account="CRED-RET-01"):
    return record(
        (1, f"10400013{sequence:05d}C"),
        (18, f"{income_tax:015d}{456:015d}{789:015d}{1011:015d}{1213:015d}"),
        (93, "00321Z000000000654YX"), (113, f"{1415:015d}"), (128, payment_account.ljust(20)),
    )


def z(sequence=3):
    return record((1, f"10400013{sequence:05d}Z"), (79, "00000" + "1" * 20))


def batch(*details, number=1, form="01", total=12345, occurrences=""):
    return (
        record((1, f"104{number:04d}1C20{form}041"), (18, ORIGIN + "01009807"), (53, ACCOUNT), (231, occurrences)),
        *(change(row, 4, f"{number:04d}") for row in details),
        record((1, f"104{number:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24)),
    )


def content(*batches, environment="P", version="080", flow="2"):
    details = [row for batch in batches for row in batch]
    return b"\r\n".join([
        record((1, "10400000"), (18, ORIGIN + "07" + environment), (46, "0000"), (53, ACCOUNT),
               (143, flow + "16122026121500000022" + version + "01600"), (226, "000")),
        *details,
        record((1, "10499999"), (18, f"{len(batches):06d}{len(details) + 2:06d}000000")),
    ]) + b"\r\n"


def read(*details, form="01", total=12345):
    return pagfor.parse_caixa_account_return(content(batch(*details, form=form, total=total)),
                                             production=True).batches[0].payments[0]


def test_caixa_financial_return_uses_six_digit_reference_and_preserves_protocol():
    result = pagfor.parse_caixa_account_return(content(batch(a(), b(), z())), production=True)
    item = result.batches[0].payments[0]
    assert (result.file_version, result.file_sequence, result.environment) == ("080", 22, "P")
    assert result.generated_on == date(2026, 12, 16)
    assert result.batches[0].agreement_code == AGREEMENT and result.batches[0].total_amount == Decimal("123.45")
    assert item.payer_reference == "000028" and item.our_number == ""
    assert item.beneficiary_name == "João Favorecido" and item.beneficiary_document == "0001234567890".zfill(14)
    assert item.scheduled_date == item.effective_date == date(2026, 12, 15)
    assert item.scheduled_amount == item.effective_amount == Decimal("123.45")
    assert item.authentication.sequence == 3 and item.authentication.protocol == "00000" + "1" * 20
    assert item.raw_b_complement == b()[14:].decode("latin-1") and item.is_settled


def test_returned_individual_message_is_preserved_for_review():
    item = read(change(a(), 178, "NF 123"), b(), z())
    assert item.information == "NF 123".ljust(40)
    assert not item.is_settled


@pytest.mark.parametrize("form,route,account_kind,settled", [
    ("01", "000104", "1", True), ("05", "000104", "2", True), ("41", "018001", "1", True),
    ("41", "018001", "2", True), ("41", "888001", "1", False), ("41", "018000", "1", False),
    ("03", "700001", "1", False), ("05", "000104", "1", False),
])
def test_only_supported_forms_with_confirmed_routing_settle(form, route, account_kind, settled):
    row = change(change(a(), 18, route), 93, account_kind)
    assert read(row, b(), form=form).is_settled is settled


@pytest.mark.parametrize("offset,value", [
    (15, "900"), (231, "BF"), (231, "BD"), (231, "0002"), (135, "123456789"), (147, "02"),
    (153, "01"), (155, "00000000"), (155, "17122026"), (163, "0" * 15), (163, f"{12000:015d}"),
    (74, "000000"), (102, "USD"), (42, " "), (178, "JUD"),
])
def test_conflicting_or_incomplete_a_remains_for_review(offset, value):
    item = read(change(a(), offset, value), b())
    assert not item.is_settled


@pytest.mark.parametrize("form,kind", [("01", "1"), ("05", "2")])
def test_internal_credit_with_missing_destination_agency_digit_keeps_the_account_for_review(form, kind):
    row = change(change(a(), 29, " "), 93, kind)
    item = read(row, b(), form=form)
    assert item.beneficiary_account[5] == " " and not item.is_settled


def test_origin_agency_digit_remains_optional():
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], 58, " ")
    file_rows = content(rows).split(b"\r\n")
    file_rows[0] = change(file_rows[0], 58, " ")
    result = pagfor.parse_caixa_account_return(b"\r\n".join(file_rows), production=True)
    assert result.batches[0].debit_account[5] == " " and result.batches[0].payments[0].is_settled


@pytest.mark.parametrize("notice,settled", [("0", True), ("2", True), ("5", True), ("6", True), ("7", True),
                                            ("3", False), ("X", False), (" ", False)])
def test_beneficiary_notice_is_preserved_and_must_match_p006(notice, settled):
    item = read(change(a(), 230, notice), b())
    assert item.is_settled is settled
    assert item.beneficiary_notice == notice and item.occurrences == ("00",)


def test_requires_valid_b_and_preserves_unexpected_z_data():
    assert not read(a()).is_settled
    assert not read(a(), b(document="200000000000000")).is_settled
    assert not read(a(), change(b(), 231, "00")).is_settled
    assert not read(a(), change(b(), 128, "17122026")).is_settled
    unexpected = change(z(), 15, "A" * 64)
    item = read(a(), b(), unexpected)
    assert item.authentication.tax_authentication == "A" * 64 and not item.is_settled
    invalid_protocol = change(z(), 79, "0" * 25)
    assert not read(a(), b(), invalid_protocol).is_settled


def test_incomplete_numeric_protocol_is_visible_but_does_not_support_settlement():
    item = read(a(), b(), change(z(), 79, "1234".ljust(25)))
    assert item.authentication.protocol == "1234" and not item.is_settled


def test_preview_test_environment_totals_and_duplicate_identity_require_review():
    first = batch(a(), b())
    assert not pagfor.parse_caixa_account_return(content(first)).batches[0].payments[0].is_settled
    assert not pagfor.parse_caixa_account_return(content(first, environment="T"), production=True).batches[0].payments[0].is_settled
    assert not read(a(), b(), total=12346).is_settled
    assert not pagfor.parse_caixa_account_return(content(batch(a(), b(), occurrences="HA")),
                                                 production=True).batches[0].payments[0].is_settled
    batches = (first, batch(a(), b(), number=2), batch(a(reference="000043"), b(), number=3))
    result = pagfor.parse_caixa_account_return(content(*batches), production=True)
    assert [group.payments[0].is_settled for group in result.batches] == [False, False, True]


def test_judicial_deposit_return_is_available_only_for_conference():
    """Catches form 71 being rejected instead of retaining the judicial identifier."""
    identifier = "031234567890123456"
    judicial_a = change(a(), 18, "000" + "000" + "00000" + " " + "0" * 12 + "  ")
    judicial_a = change(judicial_a, 93, "0")
    judicial_a = change(judicial_a, 178, " " * 20 + identifier + " " * 2)

    result = pagfor.parse_caixa_account_return(content(batch(judicial_a, b(), form="71")), production=True)

    batch_result, = result.batches
    item, = batch_result.payments
    assert batch_result.form == "71"
    assert item.beneficiary_bank == "000" and item.beneficiary_account == "00000 " + "0" * 12 + "  "
    assert item.information == " " * 20 + identifier + " " * 2
    assert not item.is_settled


def test_judicial_deposit_return_never_settles_even_if_it_mimics_an_account_credit():
    """Form 71 is read for conference only, independently of fields copied from form 01."""
    item = pagfor.parse_caixa_account_return(content(batch(a(), b(), form="71")), production=True).batches[0].payments[0]

    assert not item.is_settled


def test_caixa_c20_return_preserves_multiple_retentions_for_conference():
    """Catches C/20 being rejected or its repeated retention values being discarded."""
    first_c = c_retention()
    second_c = c_retention(sequence=4, income_tax=200, payment_account="CRED-RET-02")

    item = pagfor.parse_caixa_account_return(
        content(batch(a(), b(), first_c, second_c)), production=True,
    ).batches[0].payments[0]

    assert [(retention.sequence, retention.income_tax, retention.social_security) for retention in item.retentions] == [
        (3, Decimal("1.23"), Decimal("14.15")),
        (4, Decimal("2.00"), Decimal("14.15")),
    ]
    assert item.raw_c_complements == (
        first_c[14:].decode("latin-1"), second_c[14:].decode("latin-1"),
    )
    assert not item.is_settled


def test_caixa_c20_return_preserves_incomplete_retention_for_conference():
    """Catches a sparse C being rejected instead of exposed for manual reconciliation."""
    incomplete_c = change(b(sequence=3), 14, "C")

    item = pagfor.parse_caixa_account_return(
        content(batch(a(), b(), incomplete_c)), production=True,
    ).batches[0].payments[0]

    retention, = item.retentions
    assert retention.service_tax is None
    assert item.raw_c_complements == (incomplete_c[14:].decode("latin-1"),)
    assert not item.is_settled


def test_caixa_c20_return_rejects_retention_before_beneficiary_complement():
    """Catches C accepted before B, which would detach it from its account payment."""
    with pytest.raises(ValueError):
        pagfor.parse_caixa_account_return(content(batch(a(), c_retention(), b(sequence=4))), production=True)


def test_caixa_c20_return_rejects_retention_without_beneficiary_complement():
    """Catches A/C accepted without the B that identifies the supplier."""
    with pytest.raises(ValueError):
        pagfor.parse_caixa_account_return(content(batch(a(), c_retention(sequence=2))), production=True)


def test_caixa_judicial_return_rejects_retention_c():
    """Catches C being accepted in the separate judicial-deposit form 71 profile."""
    with pytest.raises(ValueError):
        pagfor.parse_caixa_account_return(content(batch(a(), b(), c_retention(), form="71")), production=True)


@pytest.mark.parametrize("payload", [
    content(batch(a(), b()), version="081"), content(batch(a(), b()), flow="1"), content(), content(batch()),
    content(batch(b(sequence=1), a(sequence=2))), content(batch(a(), b(sequence=3))),
    content(batch(a(), b(), z(), z(sequence=4))),
    content(batch(a(), b(), form="47")), content(batch(a(), b(), form="10")),
])
def test_bad_envelope_or_unsupported_segment_is_rejected(payload):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_account_return(payload)
