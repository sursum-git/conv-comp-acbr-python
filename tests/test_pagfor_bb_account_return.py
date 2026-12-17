from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_bb_account_return
from pagfor_bb_return_fixtures import contents, record, z


def account(sequence=1, batch=1, movement="000", codes="00", planned="000000000012345",
            actual="000000000012345", effective_date="11122026", currency="BRL"):
    return record((1, f"001{batch:04d}3{sequence:05d}A{movement}01823700058X0012345678907A"),
                  (44, "Favorecido de nome com 30 ABCD"), (74, "000001AbCdEfGh123456"),
                  (94, "10122026" + currency + "0" * 15 + planned), (135, "0RefBBAbcdefgh123456"),
                  (155, effective_date + actual), (218, "0700005"), (231, codes))


def batch(*rows, number=1, form="03", environment="  ", header_codes="", trailer_codes=""):
    return [record((1, f"001{number:04d}1C20{form}003"), (51, environment), (231, header_codes)),
            *rows, record((1, f"001{number:04d}5"), (18, f"{len(rows) + 2:06d}"), (231, trailer_codes))]


def b(sequence="00002"):
    return record((1, "00100013" + sequence + "B"), (18, "200123456000199"), (233, "01234567"))


def c(sequence="00003", credited_account="00000000000000004567"):
    return record((1, "00100013" + sequence + "C"), (128, credited_account))


def c_retention(sequence="00002", codes=""):
    return record(
        (1, "00100013" + sequence + "C"),
        (18, "000000000000123"), (33, "000000000000456"), (48, "000000000000789"),
        (63, "000000000001011"), (78, "000000000001213"),
        (93, "00321Z000000000654YX"), (113, "000000000001415"), (231, codes),
    )


def test_returns_beneficiary_scheduled_and_effective_values_and_physical_sequence():
    all_details = batch(account(), b(), c(sequence="     "), z(sequence=4), account(sequence=5, codes="02"))
    result = parse_bb_account_return(contents(all_details, batch(account(batch=2), number=2, form="01"), stage="PROCESSAMEN"))
    assert result.kind == "PROCESSAMEN"
    first, second = result.batches
    assert (first.number, first.form, second.number, second.form) == (1, "03", 2, "01")
    paid, cancelled = first.payments
    assert (paid.sequence, paid.movement, paid.clearing_house_code) == (1, "000", "018")
    assert (paid.payer_reference, paid.our_number) == ("000001AbCdEfGh123456", "0RefBBAbcdefgh123456")
    assert paid.beneficiary_name == "Favorecido de nome com 30 ABCD"
    target = paid.bank_account
    assert (target.bank_code, target.branch_number, target.branch_digit) == ("237", "00058", "X")
    assert (target.account_number, target.account_digit, target.branch_account_digit) == ("001234567890", "7", "A")
    assert (paid.payment_date, paid.effective_date) == (date(2026, 12, 10), date(2026, 12, 11))
    assert paid.payment_amount == paid.effective_amount == Decimal("123.45")
    assert paid.occurrences == ("00",) and paid.is_settled
    assert (paid.registration_type, paid.registration_number, paid.ispb) == ("2", "00123456000199", "01234567")
    assert paid.credited_payment_account == "00000000000000004567"
    assert paid.retentions == ()
    assert paid.authentication.bank_protocol == "P" * 25
    assert cancelled.sequence == 5 and not cancelled.is_settled and cancelled.authentication is None
    assert cancelled.registration_type is cancelled.credited_payment_account is None


def test_reads_bb_c_retention_values_and_keeps_it_for_manual_conference():
    """Catches structured C values being discarded or confirming a payment without homologation."""
    item = parse_bb_account_return(contents(batch(account(), c_retention()), stage="PROCESSAMEN")).batches[0].payments[0]

    assert item.is_settled is False
    (retention,) = item.retentions
    assert (
        retention.sequence, retention.income_tax, retention.service_tax, retention.iof,
        retention.deductions, retention.additions, retention.social_security,
    ) == (2, Decimal("1.23"), Decimal("4.56"), Decimal("7.89"), Decimal("10.11"), Decimal("12.13"), Decimal("14.15"))
    assert (
        retention.replacement_branch, retention.replacement_branch_digit, retention.replacement_account,
        retention.replacement_account_digit, retention.replacement_account_check_digit,
    ) == ("00321", "Z", "000000000654", "Y", "X")


def test_reads_multiple_physical_c_records_before_the_next_a():
    """Catches a second physical C being rejected or attached to the following payment."""
    rows = batch(account(), c_retention(), c_retention(sequence="00003"), account(sequence=4, codes="02"))
    payments = parse_bb_account_return(contents(rows, stage="PROCESSAMEN")).batches[0].payments

    assert [payment.sequence for payment in payments] == [1, 4]
    assert [retention.sequence for retention in payments[0].retentions] == [2, 3]
    assert payments[1].retentions == ()


def test_reads_acbr_repeated_c_sequence_before_the_next_a():
    """Catches legitimate ACBr C sequence reuse shifting the sequence expected for a following A."""
    rows = batch(account(), c_retention(sequence="00001"), account(sequence=2, codes="02"))
    payments = parse_bb_account_return(contents(rows, stage="PROCESSAMEN")).batches[0].payments

    assert [payment.sequence for payment in payments] == [1, 2]
    assert [retention.sequence for retention in payments[0].retentions] == [1]


def test_reads_structured_c_with_blank_sequence_before_the_next_a():
    """Catches blank C sequences crashing the structured ACBr retention parser."""
    rows = batch(account(), c_retention(sequence="     "), account(sequence=3, codes="02"))
    payments = parse_bb_account_return(contents(rows, stage="PROCESSAMEN")).batches[0].payments

    assert [payment.sequence for payment in payments] == [1, 3]
    assert [retention.sequence for retention in payments[0].retentions] == [2]


def test_rejects_acbr_c_repeated_before_a_blank_b_sequence():
    """Catches a C repeating A instead of the physical B slot consumed by a blank sequence."""
    rows = batch(account(), b(sequence="     "), c_retention(sequence="00001"), account(sequence=3, codes="02"))

    with pytest.raises(ValueError):
        parse_bb_account_return(contents(rows, stage="PROCESSAMEN"))


def test_reads_acbr_c_repeated_after_a_blank_b_sequence():
    """Catches a valid C repeat being rejected after B consumed a blank physical slot."""
    rows = batch(account(), b(sequence="     "), c_retention(sequence="00002"), account(sequence=3, codes="02"))
    payments = parse_bb_account_return(contents(rows, stage="PROCESSAMEN")).batches[0].payments

    assert [payment.sequence for payment in payments] == [1, 3]
    assert [retention.sequence for retention in payments[0].retentions] == [2]


def test_structured_c_preserves_the_credited_account_from_a_legacy_c():
    """Catches a later BB retention C erasing a credited account returned by a legacy C."""
    rows = batch(account(), c(sequence="00002"), c_retention(sequence="00003"), account(sequence=4, codes="02"))
    item = parse_bb_account_return(contents(rows, stage="PROCESSAMEN")).batches[0].payments[0]

    assert item.credited_payment_account == "00000000000000004567"
    assert [retention.sequence for retention in item.retentions] == [3]


def test_rejects_conflicting_legacy_credited_accounts():
    """Catches a second legacy C silently replacing an already confirmed credited account."""
    rows = batch(account(), c(sequence="00002"), c(sequence="00003", credited_account="00000000000000001234"))

    with pytest.raises(ValueError, match="contas creditadas divergentes"):
        parse_bb_account_return(contents(rows, stage="PROCESSAMEN"))


def test_c_retention_occurrence_blocks_automatic_settlement():
    """Catches an error occurrence in C being ignored while interpreting a confirmed A."""
    item = parse_bb_account_return(
        contents(batch(account(), c_retention(codes="ZZ")), stage="PROCESSAMEN"),
    ).batches[0].payments[0]

    assert item.retentions[0].occurrences == ("ZZ",)
    assert not item.is_settled


@pytest.mark.parametrize("form", ["01", "03", "05", "41", "43"])
def test_supplier_forms_from_bb_layout(form):
    data = contents(batch(account(), form=form), stage="PROCESSAMEN", sep=b"\n").rstrip(b"\n")
    assert parse_bb_account_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("stage,environment,changes,codes", [
    ("PREVIA", "  ", {}, "00"), ("RECUSADO", "  ", {}, "00"), ("CONSOLIDADO", "  ", {}, "00"),
    ("PROCESSAMEN", "TS", {}, "00"), ("PROCESSAMEN", "XX", {}, "00"),
    ("PROCESSAMEN", "  ", {"effective_date": "00000000"}, "00"),
    ("PROCESSAMEN", "  ", {"actual": " " * 15}, "00"),
    ("PROCESSAMEN", "  ", {"actual": "0" * 15}, "00"),
    ("PROCESSAMEN", "  ", {"actual": "000000000000099"}, "00"),
    ("PROCESSAMEN", "  ", {"planned": " " * 15}, "00"),
    ("PROCESSAMEN", "  ", {"currency": "USD"}, "00"),
    ("PROCESSAMEN", "  ", {"movement": "999"}, "00"),
    ("PROCESSAMEN", "  ", {}, "01"), ("PROCESSAMEN", "  ", {}, ""),
    ("PROCESSAMEN", "  ", {}, "00AA"),
])
def test_no_automatic_settlement_without_confirmed_effective_value(stage, environment, changes, codes):
    data = contents(batch(account(codes=codes, **changes), environment=environment), stage=stage)
    item = parse_bb_account_return(data).batches[0].payments[0]
    assert not item.is_settled
    assert item.occurrences == tuple(codes[i:i+2] for i in range(0, len(codes), 2))


def test_errors_in_headers_trailer_or_authentication_block_automatic_settlement():
    rows = [batch(account(), header_codes="AG"), batch(account(), trailer_codes="HA"), batch(account(), z(codes="ZZ"))]
    for group in rows:
        assert not parse_bb_account_return(contents(group, stage="PROCESSAMEN")).batches[0].payments[0].is_settled
    file = contents(batch(account()), stage="PROCESSAMEN")
    assert not parse_bb_account_return(file[:50] + b"XX" + file[52:]).batches[0].payments[0].is_settled


@pytest.mark.parametrize("rows", [
    batch(), batch(b(sequence="00001")), batch(account(), z(), b(sequence="00003")),
    batch(account(), b(), b(sequence="00003")), batch(account(), c(sequence="00002"), b(sequence="00003")),
    batch(account(), b(sequence="99999")), batch(account(sequence=2)),
    batch(account(), record((1, "0010001300002W"))), batch(account(), form="11"),
])
def test_rejects_malformed_structure_instead_of_returning_partial_payments(rows):
    with pytest.raises(ValueError):
        parse_bb_account_return(contents(rows, stage="PROCESSAMEN"))


def test_o_or_j_file_marker_does_not_confirm_account_payment():
    with pytest.raises(ValueError):
        parse_bb_account_return(contents(batch(account()), stage="PROCESSAMEJ"))
