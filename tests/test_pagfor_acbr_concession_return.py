from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrConcessionReturn,
    parse_cecred_concession_return,
    parse_cresol_concession_return,
    parse_hsbc_concession_return,
    parse_safra_concession_return,
    parse_unicred_concession_return,
)
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
BARCODE = "82680000000180700010000000000000000000000001"
PROFILES = (
    (parse_cecred_concession_return, "085", "088", "22", "11", "045"),
    (parse_cresol_concession_return, "133", "087", "22", "11", "012"),
    (parse_hsbc_concession_return, "269", "020", "20", "13", "020"),
    (parse_safra_concession_return, "422", "103", "22", "11", "000"),
    (parse_unicred_concession_return, "136", "103", "20", "11", "042"),
)


def o(*changes, bank="085", lot=1, sequence=1, hsbc=False, codes="00"):
    fields = [
        (1, f"{bank}{lot:04d}3{sequence:05d}O000"),
        (18, BARCODE),
        (62, "CONCESSIONARIA"),
        (92, "18122026"),
        (100, "15122026"),
        (108, f"{12345:015d}"),
        (123, "ARREC-0001"),
        (231, codes),
    ]
    if hsbc:
        fields.extend(((143, "NOSSO-0001".ljust(19)), (162, "N")))
    else:
        fields.append((143, "NOSSO-0001"))
    return record(*fields, *changes)


def w(*changes, bank="085", lot=1, sequence=2, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}W"),
        (15, "19COMPLEMENTO W"), (231, codes), *changes,
    )


def five(*changes, bank="085", lot=1, sequence=2, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}5"),
        (15, "COMPLEMENTO 5"), (231, codes), *changes,
    )


def z(*changes, bank="085", lot=1, sequence=2, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}Z"),
        (15, "AUTENTICACAO-0001"), (79, "REFERENCIA-RETORNO"), (231, codes), *changes,
    )


def batch(*rows, bank="085", service="22", form="11", lot=1, total=12345, version="045", tail_count=None):
    count = len(rows) + 2 if tail_count is None else tail_count
    return [
        record((1, f"{bank}{lot:04d}1C{service}{form}{version}"), (18, ORIGIN)),
        *rows,
        record((1, f"{bank}{lot:04d}5"), (18, f"{count:06}{total:018}")),
    ]


def content(*batches, bank="085", version="088", file_type="2", terminal_ctrl_z=False, file_count=None):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    result = b"\r\n".join([
        record(
            (1, f"{bank}00000"), (18, ORIGIN), (103, "RETORNO ARRECADACAO"),
            (143, f"{file_type}11122026090000000001{version}01600"),
        ),
        *rows,
        record((1, f"{bank}99999"), (18, f"{len(batches):06}{count:06}" + "0" * 6)),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


@pytest.mark.parametrize(("parser", "bank", "file_version", "service", "form", "batch_version"), PROFILES)
def test_reads_each_acbr_concession_profile(parser, bank, file_version, service, form, batch_version):
    returned = parser(content(
        batch(o(bank=bank, hsbc=bank == "269"), bank=bank, service=service, form=form, version=batch_version),
        bank=bank, version=file_version,
    ))

    assert isinstance(returned, AcbrConcessionReturn)
    assert (returned.bank_code, returned.file_version, returned.file_sequence, returned.generated_on) == (
        bank, file_version, 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.number, group.service, group.form, group.version, group.total_amount) == (
        1, service, form, batch_version, Decimal("123.45"),
    )
    payment, = group.payments
    assert (payment.movement, payment.barcode, payment.concessionaire_name) == ("000", BARCODE, "CONCESSIONARIA")
    assert (payment.due_date, payment.payment_date, payment.payment_amount) == (
        date(2026, 12, 18), date(2026, 12, 15), Decimal("123.45"),
    )
    assert (payment.payer_reference, payment.our_number) == ("ARREC-0001", "NOSSO-0001")
    assert payment.raw_reserved.startswith("N") is (bank == "269")
    assert not payment.is_settled


def test_keeps_w_5_and_repeated_z_in_physical_order_without_settlement():
    returned = parse_cecred_concession_return(content(
        batch(
            o(), w(), z(sequence=3), five(sequence=4), w(sequence=5), z(sequence=6), version="045",
        ), terminal_ctrl_z=True,
    ))

    payment, = returned.batches[0].payments
    assert [(detail.kind, detail.sequence) for detail in payment.complements] == [
        ("W", 2), ("Z", 3), ("5", 4), ("W", 5), ("Z", 6),
    ]
    assert [(detail.code, detail.reference) for detail in payment.authentications] == [
        ("AUTENTICACAO-0001", "REFERENCIA-RETORNO"),
        ("AUTENTICACAO-0001", "REFERENCIA-RETORNO"),
    ]
    assert not payment.is_settled


def test_keeps_complements_with_the_preceding_o():
    returned = parse_safra_concession_return(content(
        batch(
            o(bank="422"), w(bank="422", sequence=2), o(bank="422", sequence=3),
            z(bank="422", sequence=4), five(bank="422", sequence=5), total=24690, version="000", bank="422",
        ), bank="422", version="103",
    ))

    first, second = returned.batches[0].payments
    assert [(detail.kind, detail.sequence) for detail in first.complements] == [("W", 2)]
    assert first.authentications == ()
    assert [(detail.kind, detail.sequence) for detail in second.complements] == [("Z", 4), ("5", 5)]
    assert len(second.authentications) == 1
    assert not first.is_settled and not second.is_settled


@pytest.mark.parametrize(("parser", "bank", "file_version", "service", "form", "batch_version"), PROFILES)
def test_rejects_service_outside_each_strict_profile(parser, bank, file_version, service, form, batch_version):
    other_service = "20" if service != "20" else "22"
    with pytest.raises(ValueError):
        parser(content(
            batch(o(bank=bank, hsbc=bank == "269"), bank=bank, service=other_service, form=form,
                  version=batch_version),
            bank=bank, version=file_version,
        ))


@pytest.mark.parametrize("data", [
    b"",
    content(batch(o(), version="045"), bank="133", version="087"),
    content(batch(o(), version="045"), version="999"),
    content(batch(o(), service="20", version="045")),
    content(batch(o(), form="13", version="045")),
    content(batch(w(sequence=1), version="045")),
    content(batch(o(), record((1, "08500013" + "00002B")), version="045")),
    content(batch(o(), w(sequence=3), version="045")),
    content(batch(o(), version="045", tail_count=99)),
    content(batch(o(), version="045"), file_count=99),
    content(batch(o(), version="045"), file_type="1"),
])
def test_rejects_wrong_profiles_or_invalid_physical_and_count_envelopes(data):
    with pytest.raises(ValueError):
        parse_cecred_concession_return(data)
