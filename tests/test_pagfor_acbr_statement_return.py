from datetime import date
from decimal import Decimal

import pytest

import pagfor
from pagfor import AcbrStatementProfile, AcbrStatementReturn, parse_acbr_statement_return
from pagfor_bb_return_fixtures import record


REGISTRATION_TYPE = "2"
REGISTRATION_NUMBER = "12345678000195"
AGREEMENT = "AGREEMENT-0000000001"
BRANCH = "01234"
BRANCH_DIGIT = "5"
ACCOUNT = "000000123456"
ACCOUNT_DIGIT = "7"
ACCOUNT_CHECK_DIGIT = "8"
COMPANY_NAME = "EMPRESA EXTRATO"
IDENTITY = (
    REGISTRATION_TYPE + REGISTRATION_NUMBER + AGREEMENT + BRANCH + BRANCH_DIGIT + ACCOUNT
    + ACCOUNT_DIGIT + ACCOUNT_CHECK_DIGIT + COMPANY_NAME.ljust(30)
)
DOCUMENT = "DOC 2026 / A-B C.D E_F 0123456789 XYZ!?"


def header(profile, *, lot=1, form="40", version=None, opening_balance=100_000, statement_sequence=1,
           raw_reserved=" " * 40, **changes):
    return record(
        (1, f"{profile.bank_code}{lot:04d}1E04{form}{version or profile.batch_versions[0]}"),
        (18, IDENTITY), (103, raw_reserved), (143, "01122026"),
        (151, f"{opening_balance:018d}"), (169, "D"), (170, "F"), (171, "BRL"),
        (174, f"{statement_sequence:05d}"), *((int(position), value) for position, value in changes.items()),
    )


def entry(*, profile, lot=1, sequence=1, debit_credit="D", amount=12_345, document=DOCUMENT,
          **changes):
    assert len(document) == 39
    return record(
        (1, f"{profile.bank_code}{lot:04d}3{sequence:05d}E"), (18, IDENTITY),
        (109, "DPV"), (112, "01"), (114, "COMPLEMENTO 12345678"), (134, "N"),
        (135, "01122026"), (143, "02122026"), (151, f"{amount:018d}"), (169, debit_credit),
        (170, "001"), (173, "H001"), (177, "HISTORICO DO LANCAMENTO"), (202, document),
        *((int(position), value) for position, value in changes.items()),
    )


def trailer(profile, *, lot=1, record_count=3, debit_total=12_345, credit_total=0,
            closing_balance=87_655, raw_reserved=" " * 28, **changes):
    return record(
        (1, f"{profile.bank_code}{lot:04d}5"), (18, IDENTITY[:55]),
        (89, f"{0:018d}"), (107, f"{500_000:018d}"), (125, f"{0:018d}"),
        (143, "03122026"), (151, f"{closing_balance:018d}"), (169, "C"), (170, "F"),
        (171, f"{record_count:06d}"), (177, f"{debit_total:018d}"), (195, f"{credit_total:018d}"),
        (213, raw_reserved), *((int(position), value) for position, value in changes.items()),
    )


def batch(profile, *entries, lot=1, form="40", version=None, debit_total=None, credit_total=None,
          record_count=None, raw_trailer_reserved=" " * 28, **changes):
    debit_total = sum(
        int(row.decode("latin-1")[150:168])
        for row in entries if row.decode("latin-1")[168] == "D"
    ) if debit_total is None else debit_total
    credit_total = sum(
        int(row.decode("latin-1")[150:168])
        for row in entries if row.decode("latin-1")[168] == "C"
    ) if credit_total is None else credit_total
    count = len(entries) + 2 if record_count is None else record_count
    return [
        header(profile, lot=lot, form=form, version=version),
        *entries,
        trailer(
            profile, lot=lot, record_count=count, debit_total=debit_total, credit_total=credit_total,
            raw_reserved=raw_trailer_reserved,
            **changes,
        ),
    ]


def content(profile, *batches, version=None, file_type="2", sequence="000001", file_count=None,
            account_count=None, terminal_ctrl_z=False):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    accounts = len(batches) if account_count is None else account_count
    result = b"\r\n".join([
        record(
            (1, f"{profile.bank_code}00000"), (143, f"{file_type}01122026102030{sequence}"),
            (164, version or profile.file_versions[0]),
        ),
        *rows,
        record((1, f"{profile.bank_code}99999"), (18, f"{len(batches):06d}{count:06d}{accounts:06d}")),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


CECRED_SOURCE_PROFILE = AcbrStatementProfile("085", "CECRED/Ailos (fonte ACBr)", ("088",), ("045",))
CRESOL_SOURCE_PROFILE = AcbrStatementProfile("133", "Cresol (fonte ACBr)", ("087",), ("000",))
SAFRA_SOURCE_PROFILE = AcbrStatementProfile("422", "Safra (fonte ACBr)", ("103",), ("000",))
PROFILES = (CECRED_SOURCE_PROFILE, CRESOL_SOURCE_PROFILE, SAFRA_SOURCE_PROFILE)


def test_exports_generic_statement_api_without_bank_wrappers():
    assert {
        "AcbrStatementAccount", "AcbrStatementBatch", "AcbrStatementEntry", "AcbrStatementProfile",
        "AcbrStatementReturn", "parse_acbr_statement_return",
    } <= set(pagfor.__all__)


@pytest.mark.parametrize("profile", PROFILES)
def test_reads_each_source_derived_profile_for_e40(profile):
    returned = parse_acbr_statement_return(content(profile, batch(
        profile,
        entry(profile=profile, debit_credit="D", amount=12_345),
        entry(profile=profile, sequence=2, debit_credit="C", amount=500),
        form="40",
    )), profile=profile)

    assert isinstance(returned, AcbrStatementReturn)
    assert (returned.bank_code, returned.bank_name, returned.file_version, returned.file_sequence) == (
        profile.bank_code, profile.bank_name, profile.file_versions[0], 1,
    )
    assert returned.generated_on == date(2026, 12, 1)
    group, = returned.batches
    assert (group.number, group.form, group.version, group.statement_sequence) == (
        1, "40", profile.batch_versions[0], 1,
    )
    assert (
        group.account.registration_type, group.account.registration_number, group.account.agreement,
        group.account.branch, group.account.branch_digit, group.account.number, group.account.digit,
        group.account.check_digit, group.account.company_name,
    ) == (
        REGISTRATION_TYPE, REGISTRATION_NUMBER, AGREEMENT, BRANCH, BRANCH_DIGIT, ACCOUNT,
        ACCOUNT_DIGIT, ACCOUNT_CHECK_DIGIT, COMPANY_NAME,
    )
    assert (
        group.opening_date, group.opening_balance, group.opening_balance_situation,
        group.opening_balance_position, group.currency,
    ) == (
        date(2026, 12, 1), Decimal("1000.00"), "D", "F", "BRL",
    )
    assert (
        group.closing_date, group.closing_balance, group.closing_balance_situation,
        group.closing_balance_position, group.total_debits, group.total_credits,
    ) == (
        date(2026, 12, 3), Decimal("876.55"), "C", "F", Decimal("123.45"), Decimal("5.00"),
    )
    debit, credit = group.entries
    assert (debit.sequence, debit.nature, debit.complement_type, debit.complement, debit.cpmf) == (
        1, "DPV", "01", "COMPLEMENTO 12345678", "N",
    )
    assert (debit.accounting_date, debit.transaction_date, debit.amount, debit.debit_credit) == (
        date(2026, 12, 1), date(2026, 12, 2), Decimal("123.45"), "D",
    )
    assert (debit.category, debit.historical_code, debit.history) == (
        1, "H001", "HISTORICO DO LANCAMENTO",
    )
    assert credit.amount == Decimal("5.00")
    assert not hasattr(returned, "is_settled")
    assert not hasattr(debit, "is_settled")


def test_preserves_all_thirty_nine_document_positions_without_occurrence_parsing():
    profile = CECRED_SOURCE_PROFILE
    returned = parse_acbr_statement_return(content(profile, batch(profile, entry(profile=profile))), profile=profile)

    item, = returned.batches[0].entries
    assert item.document == DOCUMENT
    assert item.document[-10:] == "6789 XYZ!?"


def test_rejects_statement_batch_without_segment_e():
    profile = CRESOL_SOURCE_PROFILE
    with pytest.raises(ValueError):
        parse_acbr_statement_return(content(profile, batch(profile)), profile=profile)


@pytest.mark.parametrize("form", ("70", "73"))
def test_rejects_forms_that_are_not_extrato_de_conta_corrente(form):
    profile = CECRED_SOURCE_PROFILE
    data = content(profile, batch(profile, entry(profile=profile), form=form))

    with pytest.raises(ValueError):
        parse_acbr_statement_return(data, profile=profile)


def test_preserves_trailer_reserved_area_without_treating_it_as_occurrences():
    profile = CECRED_SOURCE_PROFILE
    reserved = " " * 18 + "!?/ 1234??"
    returned = parse_acbr_statement_return(content(profile, batch(
        profile, entry(profile=profile), raw_trailer_reserved=reserved,
    )), profile=profile)

    assert returned.batches[0].raw_trailer_reserved == reserved


@pytest.mark.parametrize("changes", (
    {"109": "BAD"}, {"112": "02"}, {"134": "0"}, {"170": "CAT"}, {"169": "X"},
))
def test_rejects_invalid_segment_e_domains(changes):
    profile = CECRED_SOURCE_PROFILE
    data = content(profile, batch(profile, entry(profile=profile, **changes)))

    with pytest.raises(ValueError):
        parse_acbr_statement_return(data, profile=profile)


def test_rejects_invalid_balance_indicators():
    profile = CECRED_SOURCE_PROFILE
    opening = batch(profile, entry(profile=profile))
    opening[0] = header(profile, **{"169": "X"})
    closing = batch(profile, entry(profile=profile))
    closing[-1] = trailer(profile, **{"170": "X"})

    with pytest.raises(ValueError):
        parse_acbr_statement_return(content(profile, opening), profile=profile)
    with pytest.raises(ValueError):
        parse_acbr_statement_return(content(profile, closing), profile=profile)


def test_reads_multiple_statement_batches_and_validates_accounts():
    profile = SAFRA_SOURCE_PROFILE
    returned = parse_acbr_statement_return(content(
        profile,
        batch(profile, entry(profile=profile), lot=1),
        batch(profile, entry(profile=profile, lot=2), lot=2),
    ), profile=profile)

    assert [(group.number, group.statement_sequence, len(group.entries)) for group in returned.batches] == [
        (1, 1, 1), (2, 1, 1),
    ]


def test_accepts_an_explicit_non_bank_profile():
    profile = AcbrStatementProfile("999", "Perfil de teste", ("001",), ("002",))
    returned = parse_acbr_statement_return(content(profile, batch(profile, entry(profile=profile))), profile=profile)

    assert (returned.bank_code, returned.file_version, returned.batches[0].version) == ("999", "001", "002")


def test_accepts_only_terminal_ctrl_z():
    profile = CECRED_SOURCE_PROFILE
    returned = parse_acbr_statement_return(
        content(profile, batch(profile, entry(profile=profile)), terminal_ctrl_z=True), profile=profile,
    )
    assert len(returned.batches) == 1

    internal = content(profile, batch(profile, entry(profile=profile, **{"135": "\x1a122026"})))
    with pytest.raises(ValueError):
        parse_acbr_statement_return(internal, profile=profile)


def test_rejects_statement_trailer_with_wrong_record_count():
    profile = CECRED_SOURCE_PROFILE
    data = content(profile, batch(profile, entry(profile=profile), record_count=99))

    with pytest.raises(ValueError):
        parse_acbr_statement_return(data, profile=profile)


@pytest.mark.parametrize(("debit_total", "credit_total"), ((1, 0), (12_345, 1)))
def test_rejects_totals_inconsistent_with_debit_and_credit_entries(debit_total, credit_total):
    profile = CECRED_SOURCE_PROFILE
    data = content(profile, batch(
        profile, entry(profile=profile), debit_total=debit_total, credit_total=credit_total,
    ))

    with pytest.raises(ValueError):
        parse_acbr_statement_return(data, profile=profile)


@pytest.mark.parametrize("data", [
    b"",
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE)), file_type="1"),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE)), version="999"),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE)), sequence="000000"),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE), form="01")),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE), version="999")),
    content(CECRED_SOURCE_PROFILE, batch(
        CECRED_SOURCE_PROFILE,
        entry(profile=CECRED_SOURCE_PROFILE, sequence=2),
    )),
    content(CECRED_SOURCE_PROFILE, batch(
        CECRED_SOURCE_PROFILE,
        entry(profile=CECRED_SOURCE_PROFILE, **{"14": "A"}),
    )),
    content(CECRED_SOURCE_PROFILE, batch(
        CECRED_SOURCE_PROFILE,
        entry(profile=CECRED_SOURCE_PROFILE, **{"59": "999999999999"}),
    )),
    content(CECRED_SOURCE_PROFILE, batch(
        CECRED_SOURCE_PROFILE,
        entry(profile=CECRED_SOURCE_PROFILE), **{"59": "999999999999"},
    )),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE)), file_count=99),
    content(CECRED_SOURCE_PROFILE, batch(CECRED_SOURCE_PROFILE, entry(profile=CECRED_SOURCE_PROFILE)), account_count=99),
])
def test_rejects_envelopes_sequences_profiles_identity_and_file_counts(data):
    with pytest.raises(ValueError):
        parse_acbr_statement_return(data, profile=CECRED_SOURCE_PROFILE)


def test_rejects_non_bytes_content():
    with pytest.raises(TypeError):
        parse_acbr_statement_return("não é bytes", profile=CECRED_SOURCE_PROFILE)
