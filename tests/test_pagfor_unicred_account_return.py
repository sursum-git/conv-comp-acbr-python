from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrAccountReturnBeneficiary,
    AcbrAccountReturnRetention,
    UnicredAccountReturn,
    parse_unicred_account_return,
)
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"


def a(*changes, lot=1, sequence=1, codes="00"):
    return record(
        (1, f"136{lot:04d}3{sequence:05d}A000"),
        (18, "000"), (21, "001"), (24, "12345"), (29, "0"), (30, "000000123456"), (42, "7"), (43, "8"),
        (44, "FAVORECIDO"), (74, "REF-0001"), (94, "18122026"), (102, "BRL"),
        (105, "000000000000000"), (120, f"{12345:015d}"), (135, "NOSSO-0001"),
        (155, "15122026"), (163, f"{12345:015d}"), (178, "INFO ADICIONAL"),
        (218, "01"), (220, "00001"), (230, "1"), (231, codes), *changes,
    )


def b(*changes, lot=1, sequence=2, codes="00"):
    return record(
        (1, f"136{lot:04d}3{sequence:05d}B"), (15, "   "),
        (18, "2"), (19, "12345678000195"), (33, "RUA DO FAVORECIDO"), (63, "123"),
        (68, "SALA 1"), (83, "CENTRO"), (98, "FORTALEZA"), (118, "60000000"), (126, "CE"),
        (128, "18122026"), (136, f"{12345:015d}"), (151, f"{100:015d}"),
        (166, f"{200:015d}"), (181, f"{300:015d}"), (196, f"{400:015d}"),
        (211, "DOC-0001"), (231, codes), *changes,
    )


def b_pix(*changes, lot=1, sequence=2):
    return record(
        (1, f"136{lot:04d}3{sequence:05d}B"), (15, "05"),
        (18, "2"), (19, "12345678000195"), (128, "MENSAGEM PIX DEVOLVIDA"),
        (227, "000321"), (233, "12345678"), *changes,
    )


def c(*changes, lot=1, sequence=3, codes="00"):
    return record(
        (1, f"136{lot:04d}3{sequence:05d}C"),
        (18, f"{100:015d}"), (33, f"{200:015d}"), (48, f"{300:015d}"),
        (63, f"{400:015d}"), (78, f"{500:015d}"), (93, "12345"), (98, "0"),
        (99, "000000123456"), (111, "7"), (112, "8"), (113, f"{600:015d}"), (231, codes), *changes,
    )


def raw(kind, *changes, lot=1, sequence=4):
    return record(
        (1, f"136{lot:04d}3{sequence:05d}{kind}"), (15, f"COMPLEMENTO {kind}"),
        (231, "BRUTO12345"), *changes,
    )


def batch(*rows, form="01", lot=1, total=12345, tail_count=None):
    count = len(rows) + 2 if tail_count is None else tail_count
    return [
        record((1, f"136{lot:04d}1C20{form}042"), (18, ORIGIN)),
        *rows,
        record((1, f"136{lot:04d}5"), (18, f"{count:06}{total:018}")),
    ]


def content(*batches, version="103", file_type="2", terminal_ctrl_z=False, file_count=None):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    result = b"\r\n".join([
        record(
            (1, "13600000"), (18, ORIGIN), (103, "RETORNO FORNECEDORES"),
            (143, f"{file_type}11122026090000000001{version}01600"),
        ),
        *rows,
        record((1, "13699999"), (18, f"{len(batches):06}{count:06}" + "0" * 6)),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


@pytest.mark.parametrize("form", ("01", "03", "41"))
def test_reads_each_supported_unicred_account_form(form):
    returned = parse_unicred_account_return(content(batch(a(), b(), c(), form=form)))

    assert isinstance(returned, UnicredAccountReturn)
    assert (returned.bank_code, returned.file_version, returned.file_sequence, returned.generated_on) == (
        "136", "103", 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.number, group.form, group.version, group.total_amount) == (
        1, form, "042", Decimal("123.45"),
    )
    payment, = group.payments
    assert (payment.movement, payment.clearing_house, payment.beneficiary_bank, payment.beneficiary_name) == (
        "000", "000", "001", "FAVORECIDO",
    )
    assert (payment.payer_reference, payment.our_number, payment.scheduled_date, payment.effective_date) == (
        "REF-0001", "NOSSO-0001", date(2026, 12, 18), date(2026, 12, 15),
    )
    assert (payment.scheduled_amount, payment.effective_amount, payment.document_purpose, payment.ted_purpose) == (
        Decimal("123.45"), Decimal("123.45"), "01", "00001",
    )
    beneficiary, = payment.beneficiaries
    assert isinstance(beneficiary, AcbrAccountReturnBeneficiary)
    assert (beneficiary.registration_type, beneficiary.registration_number, beneficiary.city) == (
        "2", "12345678000195", "FORTALEZA",
    )
    retention, = payment.retentions
    assert isinstance(retention, AcbrAccountReturnRetention)
    assert (retention.income_tax, retention.social_security, retention.replacement_account) == (
        Decimal("1.00"), Decimal("6.00"), "000000123456",
    )
    assert payment.raw_complements == ()
    assert not payment.is_settled


def test_reads_only_the_twenty_characters_used_by_acbr_for_a_name():
    returned = parse_unicred_account_return(content(batch(
        a((44, "0123456789ABCDEFGHIJKLMNOPQRST")),
    )))

    payment, = returned.batches[0].payments
    assert payment.beneficiary_name == "0123456789ABCDEFGHIJ"
    assert payment.beneficiary_name_extension == "KLMNOPQRST"


def test_reads_pix_b_in_form_45_without_inventing_occurrences():
    returned = parse_unicred_account_return(content(batch(
        a((18, "009"), (21, "0" * 8 + " " + "0" * 13 + " ")),
        b_pix(), form="45",
    )))

    return_batch, = returned.batches
    payment, = return_batch.payments
    assert return_batch.form == "45"
    pix, = payment.pix_beneficiaries
    assert (pix.pix_key_type, pix.registration_type, pix.registration_number) == (
        "05", "2", "12345678000195",
    )
    assert (pix.message, pix.government_unit, pix.ispb) == (
        "MENSAGEM PIX DEVOLVIDA", "000321", "12345678",
    )
    assert pix.raw_fields.endswith("00032112345678")
    assert not hasattr(pix, "occurrences")
    assert payment.beneficiaries == ()
    assert not payment.is_settled


def test_keeps_raw_unicred_complements_in_physical_order():
    returned = parse_unicred_account_return(content(batch(
        a(), raw("D", sequence=2), raw("D", sequence=3), b(sequence=4), raw("E", sequence=5),
        c(sequence=6), raw("F", sequence=7), raw("Z", sequence=8), a(sequence=9), total=24690,
    )))

    first, second = returned.batches[0].payments
    assert [(item.kind, item.sequence, item.raw_occurrences) for item in first.raw_complements] == [
        ("D", 2, "BRUTO12345"), ("D", 3, "BRUTO12345"), ("E", 5, "BRUTO12345"),
        ("F", 7, "BRUTO12345"), ("Z", 8, "BRUTO12345"),
    ]
    assert (len(first.beneficiaries), len(first.retentions), first.is_settled) == (1, 1, False)
    assert second.raw_complements == ()
    assert not second.is_settled


def test_validates_unicred_return_counts_and_terminal_ctrl_z():
    returned = parse_unicred_account_return(content(batch(a(), raw("Z", sequence=2)), terminal_ctrl_z=True))
    assert len(returned.batches[0].payments) == 1

    with pytest.raises(ValueError):
        parse_unicred_account_return(content(batch(a(), tail_count=99)))
    with pytest.raises(ValueError):
        parse_unicred_account_return(content(batch(a()), file_count=99))


def test_rejects_ctrl_z_that_is_not_terminal():
    with pytest.raises(ValueError):
        parse_unicred_account_return(content(batch(a((102, "\x1a")))))


@pytest.mark.parametrize("data", [
    b"",
    content(batch(a()), version="999"),
    content(batch(a(), form="44")),
    content(batch(a()), file_type="1"),
    content(batch(a(), lot=2)),
    content(batch(b(sequence=1))),
    content(batch(a(), b(sequence=3))),
    content(batch(a(), raw("G", sequence=2))),
])
def test_rejects_unicred_envelopes_outside_the_supported_profile(data):
    with pytest.raises(ValueError):
        parse_unicred_account_return(data)
