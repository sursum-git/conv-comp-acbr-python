from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrAccountReturn,
    parse_cecred_account_return,
    parse_cresol_account_return,
    parse_safra_account_return,
)
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
PROFILES = (
    (parse_cecred_account_return, "085", "088", ("01", "03", "41", "45"), "045"),
    (parse_cresol_account_return, "133", "087", ("01", "03", "41"), "045"),
    (parse_safra_account_return, "422", "103", ("01", "03"), "000"),
)


def a(*changes, bank="085", lot=1, sequence=1, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}A000"),
        (18, "000"), (21, "001"), (24, "12345"), (29, "0"), (30, "000000123456"), (42, "7"), (43, "8"),
        (44, "FAVORECIDO"), (74, "REF-0001"), (94, "18122026"), (102, "BRL"),
        (105, "000000000000000"), (120, f"{12345:015d}"), (135, "NOSSO-0001"),
        (155, "15122026"), (163, f"{12345:015d}"), (178, "INFO ADICIONAL"),
        (218, "01"), (220, "00001"), (231, codes), *changes,
    )


def b(*changes, bank="085", lot=1, sequence=2, pix=False, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}B"), (15, "05" if pix else "   "),
        (18, "2"), (19, "12345678000195"), (33, "RUA DO FAVORECIDO"), (63, "123"),
        (68, "SALA 1"), (83, "CENTRO"), (98, "FORTALEZA"), (118, "60000000"), (126, "CE"),
        (128, "18122026"), (136, f"{12345:015d}"), (151, f"{100:015d}"),
        (166, f"{200:015d}"), (181, f"{300:015d}"), (196, f"{400:015d}"),
        (211, "DOC-0001"), (231, codes), *changes,
    )


def c(*changes, bank="085", lot=1, sequence=3, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}C"),
        (18, f"{100:015d}"), (33, f"{200:015d}"), (48, f"{300:015d}"),
        (63, f"{400:015d}"), (78, f"{500:015d}"), (93, "12345"), (98, "0"),
        (99, "000000123456"), (111, "7"), (112, "8"), (113, f"{600:015d}"), (231, codes), *changes,
    )


def detail(kind, *changes, bank="085", lot=1, sequence=4, codes="00"):
    return record((1, f"{bank}{lot:04d}3{sequence:05d}{kind}"), (15, f"COMPLEMENTO {kind}"),
                  (231, codes), *changes)


def z(*changes, bank="085", lot=1, sequence=4, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}Z"), (15, "AUTENTICACAO-0001"),
        (79, "REFERENCIA-RETORNO"), (231, codes), *changes,
    )


def batch(*rows, bank="085", form="01", lot=1, total=12345, version="045", tail_count=None):
    count = len(rows) + 2 if tail_count is None else tail_count
    return [
        record((1, f"{bank}{lot:04d}1C20{form}{version}"), (18, ORIGIN)),
        *rows,
        record((1, f"{bank}{lot:04d}5"), (18, f"{count:06}{total:018}")),
    ]


def content(*batches, bank="085", version="088", file_type="2", terminal_ctrl_z=False, file_count=None):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    result = b"\r\n".join([
        record(
            (1, f"{bank}00000"), (18, ORIGIN), (103, "RETORNO FORNECEDORES"),
            (143, f"{file_type}11122026090000000001{version}01600"),
        ),
        *rows,
        record((1, f"{bank}99999"), (18, f"{len(batches):06}{count:06}" + "0" * 6)),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


@pytest.mark.parametrize(("parser", "bank", "file_version", "forms", "batch_version"), PROFILES)
def test_reads_each_acbr_account_profile(parser, bank, file_version, forms, batch_version):
    returned = parser(content(
        batch(a(bank=bank), b(bank=bank), c(bank=bank), z(bank=bank, sequence=4),
              bank=bank, form=forms[0], version=batch_version),
        bank=bank, version=file_version,
    ))

    assert isinstance(returned, AcbrAccountReturn)
    assert (returned.bank_code, returned.file_version, returned.file_sequence, returned.generated_on) == (
        bank, file_version, 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.number, group.form, group.version, group.total_amount) == (
        1, forms[0], batch_version, Decimal("123.45"),
    )
    payment, = group.payments
    assert (payment.movement, payment.clearing_house, payment.beneficiary_bank, payment.beneficiary_name) == (
        "000", "000", "001", "FAVORECIDO",
    )
    assert (payment.payer_reference, payment.our_number, payment.scheduled_date, payment.effective_date) == (
        "REF-0001", "NOSSO-0001", date(2026, 12, 18), date(2026, 12, 15),
    )
    assert (payment.scheduled_amount, payment.effective_amount, payment.currency_code) == (
        Decimal("123.45"), Decimal("123.45"), "BRL",
    )
    assert payment.raw_reserved == "00001" + " " * 6
    beneficiary, = payment.beneficiaries
    assert (beneficiary.registration_type, beneficiary.registration_number, beneficiary.city) == (
        "2", "12345678000195", "FORTALEZA",
    )
    retention, = payment.retentions
    assert (retention.income_tax, retention.social_security, retention.replacement_account) == (
        Decimal("1.00"), Decimal("6.00"), "000000123456",
    )
    assert retention.credited_payment_account == ""
    authentication, = payment.authentications
    assert (authentication.code, authentication.reference) == ("AUTENTICACAO-0001", "REFERENCIA-RETORNO")
    assert not payment.is_settled


def test_generic_retention_exposes_credited_payment_account_without_normalizing_zeros():
    account = "00000000123456789012"
    returned = parse_cecred_account_return(content(batch(a(), b(), c((128, account)), z())))
    retention, = returned.batches[0].payments[0].retentions
    assert retention.credited_payment_account == account
    assert retention.raw_fields[113:133] == account


def test_reads_cecred_pix_form_and_keeps_b_for_manual_conference():
    returned = parse_cecred_account_return(content(
        batch(
            a(), b(pix=True), c(sequence=3), detail("D", sequence=4), detail("5", sequence=5),
            z(sequence=6), z(sequence=7), form="45", version="045",
        ), terminal_ctrl_z=True,
    ))

    payment, = returned.batches[0].payments
    assert returned.batches[0].form == "45"
    assert [(item.kind, item.sequence) for item in payment.complements] == [
        ("B", 2), ("C", 3), ("D", 4), ("5", 5), ("Z", 6), ("Z", 7),
    ]
    assert payment.beneficiaries == ()
    assert len(payment.retentions) == 1
    assert len(payment.authentications) == 2
    assert not payment.is_settled


def test_keeps_repeated_noncanonical_complements_with_the_preceding_a():
    returned = parse_safra_account_return(content(
        batch(
            a(bank="422"), z(bank="422", sequence=2), b(bank="422", sequence=3),
            a(bank="422", sequence=4), detail("5", bank="422", sequence=5),
            c(bank="422", sequence=6), z(bank="422", sequence=7),
            bank="422", total=24690, version="000",
        ), bank="422", version="103",
    ))

    first, second = returned.batches[0].payments
    assert [(item.kind, item.sequence) for item in first.complements] == [("Z", 2), ("B", 3)]
    assert [(item.kind, item.sequence) for item in second.complements] == [("5", 5), ("C", 6), ("Z", 7)]
    assert not first.is_settled and not second.is_settled


def test_does_not_include_a_reserved_positions_in_beneficiary_name():
    returned = parse_cecred_account_return(content(
        batch(a((64, "RESERVADO!")), version="045"),
    ))

    payment, = returned.batches[0].payments
    assert payment.beneficiary_name == "FAVORECIDO"


@pytest.mark.parametrize(("parser", "bank", "file_version", "forms", "batch_version"), PROFILES)
def test_accepts_only_each_profile_forms(parser, bank, file_version, forms, batch_version):
    for form in forms:
        returned = parser(content(
            batch(a(bank=bank), bank=bank, form=form, version=batch_version), bank=bank, version=file_version,
        ))
        assert returned.batches[0].form == form
    forbidden = "41" if "41" not in forms else "02"
    with pytest.raises(ValueError):
        parser(content(
            batch(a(bank=bank), bank=bank, form=forbidden, version=batch_version),
            bank=bank, version=file_version,
        ))


@pytest.mark.parametrize("data", [
    b"",
    content(batch(a(), version="045"), bank="133", version="087"),
    content(batch(a(), version="045"), version="999"),
    content(batch(a(), form="02", version="045")),
    content(batch(b(sequence=1), version="045")),
    content(batch(a(), detail("J", sequence=2), version="045")),
    content(batch(a(), b(sequence=3), version="045")),
    content(batch(a(), version="045", tail_count=99)),
    content(batch(a(), version="045"), file_count=99),
    content(batch(a(), version="045"), file_type="1"),
])
def test_rejects_wrong_profiles_or_invalid_physical_and_count_envelopes(data):
    with pytest.raises(ValueError):
        parse_cecred_account_return(data)
