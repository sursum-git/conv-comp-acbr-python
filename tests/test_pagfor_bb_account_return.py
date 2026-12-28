from datetime import date
from decimal import Decimal

import pagfor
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


def test_bb_return_preserves_information_without_changing_settlement():
    primary = bytearray(account())
    primary[177:217] = b"Mensagem recebida".ljust(40)
    data = contents(batch(bytes(primary)), stage="PROCESSAMEN")
    for result in (parse_bb_account_return(data), pagfor.parse_bb_return(data)):
        item = result.batches[0].payments[0]
        assert item.raw_information == "Mensagem recebida".ljust(40)
        assert item.is_settled


@pytest.mark.parametrize("payroll", [False, True])
def test_bb_return_preserves_every_c_for_individual_and_mixed_readers(payroll):
    legacy = bytearray(c(sequence="00002"))
    legacy[147:163] = b"RESERVADO C DADO"
    legacy[230:232] = b"00"
    structured = c_retention(sequence="00003", codes="00")
    lot = batch(account(), bytes(legacy), structured, form="01")
    if payroll:
        lot[0] = lot[0][:9] + b"30" + lot[0][11:]
    data = contents(lot, stage="PROCESSAMEN")
    parser = pagfor.parse_bb_payroll_return if payroll else parse_bb_account_return
    for result in (parser(data), pagfor.parse_bb_return(data)):
        payment = result.batches[0].payments[0]
        assert payment.raw_c_complements == (bytes(legacy).decode("ascii"), structured.decode("ascii"))
        assert payment.credited_payment_account == "00000000000000004567"
        assert len(payment.retentions) == 1 and not payment.is_settled


def test_legacy_c_preservation_does_not_change_settlement():
    legacy = c(sequence="00002", credited_account="0" * 20)
    item = parse_bb_account_return(contents(batch(account(), legacy), stage="PROCESSAMEN")).batches[0].payments[0]
    assert item.raw_c_complements == (legacy.decode("ascii"),)
    assert item.is_settled


@pytest.mark.parametrize(("offset", "value"), [(14, b"R"), (127, b"X"), (147, b"DADO"), (230, b"00")])
def test_legacy_c_with_unexpected_data_is_preserved_without_settlement(offset, value):
    legacy = bytearray(c(sequence="00002"))
    legacy[offset:offset + len(value)] = value
    data = contents(batch(account(), bytes(legacy)), stage="PROCESSAMEN")
    for result in (parse_bb_account_return(data), pagfor.parse_bb_return(data)):
        item = result.batches[0].payments[0]
        assert item.raw_c_complements == (bytes(legacy).decode("ascii"),)
        assert not item.is_settled


@pytest.mark.parametrize(("zero_branch", "zero_account", "settled"), [
    (False, False, False), (True, False, False), (False, True, False), (True, True, True),
])
def test_credited_payment_account_requires_zero_branch_and_account_in_a(zero_branch, zero_account, settled):
    primary = bytearray(account())
    if zero_branch:
        primary[23:28] = b"0" * 5
    if zero_account:
        primary[29:41] = b"0" * 12
    legacy = c(sequence="00002")
    data = contents(batch(bytes(primary), legacy), stage="PROCESSAMEN")
    for result in (parse_bb_account_return(data), pagfor.parse_bb_return(data)):
        item = result.batches[0].payments[0]
        assert item.credited_payment_account == "00000000000000004567"
        assert item.raw_c_complements == (legacy.decode("ascii"),)
        assert item.is_settled is settled


def test_returns_beneficiary_scheduled_and_effective_values_and_physical_sequence():
    cancelled = account_with_references(5, 1, "CANCELLED", "CANCEL-BANK", codes="02")
    another = account_with_references(1, 2, "SECOND-PAYER", "SECOND-BANK")
    all_details = batch(account(), b(), c(sequence="     "), z(sequence=4), cancelled)
    result = parse_bb_account_return(contents(all_details, batch(another, number=2, form="01"), stage="PROCESSAMEN"))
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
    assert paid.occurrences == ("00",) and not paid.is_settled
    assert (paid.registration_type, paid.registration_number, paid.ispb) == ("2", "00123456000199", "01234567")
    assert paid.credited_payment_account == "00000000000000004567"
    assert paid.retentions == ()
    assert paid.authentication.bank_protocol == "P" * 25
    assert cancelled.sequence == 5 and not cancelled.is_settled and cancelled.authentication is None
    assert cancelled.registration_type is cancelled.credited_payment_account is None


def account_with_references(sequence, batch, payer_reference, our_number, *, codes="00"):
    row = account(sequence=sequence, batch=batch, codes=codes)
    return row[:73] + payer_reference.encode("ascii").ljust(20) + row[93:134] + our_number.encode("ascii").ljust(20) + row[154:]


@pytest.mark.parametrize("second_payer,second_bank", [
    ("PAYER-1", "BANK-2"),
    ("PAYER-2", "BANK-1"),
])
def test_duplicate_identifiers_in_batch_remain_for_manual_conference(second_payer, second_bank):
    """Catches the same company or bank reference automatically settling two payments."""
    first = account_with_references(1, 1, "PAYER-1", "BANK-1")
    second = account_with_references(2, 1, second_payer, second_bank)
    result = parse_bb_account_return(contents(batch(first, second), stage="PROCESSAMEN"))

    assert [payment.is_settled for payment in result.batches[0].payments] == [False, False]


def test_duplicate_identifiers_across_batches_remain_for_manual_conference():
    """Catches collisions missed when each batch is checked in isolation."""
    first = account_with_references(1, 1, "PAYER-1", "BANK-1")
    second = account_with_references(1, 2, "PAYER-2", "BANK-1")
    result = parse_bb_account_return(contents(batch(first), batch(second, number=2), stage="PROCESSAMEN"))

    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_distinct_identifiers_across_batches_can_still_settle():
    """Catches collision detection suppressing independent payments."""
    first = account_with_references(1, 1, "PAYER-1", "BANK-1")
    second = account_with_references(1, 2, "PAYER-2", "BANK-2")
    result = parse_bb_account_return(contents(batch(first), batch(second, number=2), stage="PROCESSAMEN"))

    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True]


def test_unsettled_duplicate_still_blocks_other_payment():
    """Catches a rejected record being ignored when detecting an ambiguous reference."""
    first = account_with_references(1, 1, "PAYER-1", "BANK-1")
    rejected = account_with_references(2, 1, "PAYER-2", "BANK-1", codes="02")
    result = parse_bb_account_return(contents(batch(first, rejected), stage="PROCESSAMEN"))

    assert [payment.is_settled for payment in result.batches[0].payments] == [False, False]


@pytest.mark.parametrize("empty", ["", "0" * 20])
@pytest.mark.parametrize("missing_field", ["payer", "bank"])
def test_empty_or_zero_references_do_not_create_false_collisions(empty, missing_field):
    """Catches absent identifiers blocking otherwise distinct payments as duplicates."""
    first_payer, second_payer = (empty, empty) if missing_field == "payer" else ("PAYER-1", "PAYER-2")
    first_bank, second_bank = (empty, empty) if missing_field == "bank" else ("BANK-1", "BANK-2")
    first = account_with_references(1, 1, first_payer, first_bank)
    second = account_with_references(2, 1, second_payer, second_bank)
    result = parse_bb_account_return(contents(batch(first, second), stage="PROCESSAMEN"))

    assert [payment.is_settled for payment in result.batches[0].payments] == [True, True]


@pytest.mark.parametrize("payer,bank", [("", ""), ("0" * 20, "0" * 20), (" 00 00 ", " 0 0 ")])
def test_account_without_useful_identifiers_remains_for_conference(payer, bank):
    """Catches settling an account payment with no meaningful identifier."""
    row = account_with_references(1, 1, payer, bank)
    item = parse_bb_account_return(contents(batch(row), stage="PROCESSAMEN")).batches[0].payments[0]
    assert not item.is_settled


def test_account_zeros_and_spaces_do_not_collide_as_identifiers():
    """Catches treating only spaces and zeros as the same meaningful reference."""
    first = account_with_references(1, 1, " 00 00 ", "BANK-1")
    second = account_with_references(2, 1, " 00 00 ", "BANK-2")
    items = parse_bb_account_return(contents(batch(first, second), stage="PROCESSAMEN")).batches[0].payments
    assert [item.is_settled for item in items] == [True, True]


@pytest.mark.parametrize("invalid_field", ["payer", "bank"])
@pytest.mark.parametrize("control", ["\x00", "\t", "\x7f"])
def test_account_reference_with_control_character_is_preserved_for_conference(invalid_field, control):
    """Catches a malformed reference confirming a payment despite a second valid reference."""
    invalid = "REF" + control + "123"
    payer, bank = (invalid, "BANK-1") if invalid_field == "payer" else ("PAYER-1", invalid)
    item = parse_bb_account_return(contents(
        batch(account_with_references(1, 1, payer, bank)), stage="PROCESSAMEN",
    )).batches[0].payments[0]
    assert (item.payer_reference, item.our_number) == (payer, bank)
    assert not item.is_settled


@pytest.mark.parametrize("duplicate_field", ["authentication", "protocol"])
def test_repeated_z_authentication_or_protocol_blocks_automatic_settlement(duplicate_field):
    """Catches the same bank receipt being used to settle separate account payments."""
    first = account_with_references(1, 1, "PAYER-1", "BANK-1")
    second = account_with_references(3, 1, "PAYER-2", "BANK-2")
    first_z = z(sequence=2)
    second_z = bytearray(z(sequence=4))
    if duplicate_field == "authentication":
        second_z[78:103] = b"Q" * 25
    else:
        second_z[14:78] = b"B" * 64
    result = parse_bb_account_return(contents(batch(first, first_z, second, bytes(second_z)), stage="PROCESSAMEN"))

    assert [payment.is_settled for payment in result.batches[0].payments] == [False, False]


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
    batch(account(), c(sequence="00002"), b(sequence="00003")),
    batch(account(), b(sequence="99999")), batch(account(sequence=2)),
    batch(account(), record((1, "0010001300002W"))), batch(account(), form="11"),
])
def test_rejects_malformed_structure_instead_of_returning_partial_payments(rows):
    with pytest.raises(ValueError):
        parse_bb_account_return(contents(rows, stage="PROCESSAMEN"))


def test_o_or_j_file_marker_does_not_confirm_account_payment():
    with pytest.raises(ValueError):
        parse_bb_account_return(contents(batch(account()), stage="PROCESSAMEJ"))
