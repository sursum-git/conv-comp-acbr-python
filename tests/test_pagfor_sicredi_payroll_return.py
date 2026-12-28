from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195" + "0A42".ljust(7) + " " * 13 + "01234 " + "0000000005476" + " " + "EMPRESA".ljust(30)


def a(sequence=1, lot=1, amount=12345, **changes):
    fields = {
        1: f"748{lot:04d}3{sequence:05d}A0000007480432150000000001238X",
        44: "EMPREGADO EXEMPLO".ljust(30),
        74: "FOLHA-0001".ljust(20),
        94: "10122026BRL" + "0" * 15 + f"{amount:015d}",
        155: "11122026" + f"{amount:015d}",
        231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def b(sequence=2, lot=1, document="100001234567890", **changes):
    fields = {
        1: f"748{lot:04d}3{sequence:05d}B   ",
        18: document,
        63: "00000",
        118: "00000000",
        128: "0" * 83,
        227: "0" * 14,
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def z(sequence=3, lot=1, *, codes="00", authentication="A" * 64, protocol="P" * 25, **changes):
    fields = {1: f"748{lot:04d}3{sequence:05d}Z", 15: authentication, 79: protocol, 231: codes}
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def batch(*details, lot=1, total=12345, origin=ORIGIN, codes="", trailer_filler=""):
    return (
        record((1, f"748{lot:04d}1C3001042"), (18, origin), (231, codes)),
        *details,
        record(
            (1, f"748{lot:04d}5"), (9, trailer_filler),
            (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18 + " " * 6),
        ),
    )


def return_file(*batches, version="082", direction="2", sequence="000078", count=None, density="01600"):
    rows = [row for group in batches for row in group]
    header = record(
        (1, "74800000"), (18, ORIGIN), (103, "SICREDI"),
        (143, direction + "11122026" + " " * 6 + sequence + version + density),
    )
    trailer = record((1, "74899999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}000000"))
    return b"\r\n".join((header, *rows, trailer)) + b"\r\n"


def test_sicredi_payroll_return_reads_082_042_a_b_z_for_conference():
    content = return_file(batch(a(), b(), z()))

    returned = pagfor.parse_sicredi_payroll_return(content, production=True)

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("082", 78, date(2026, 12, 11))
    group, = returned.batches
    assert (group.number, group.form, group.version, group.company_tax_id, group.agreement_code) == (
        1, "01", "042", "12345678000195", "0A42",
    )
    assert group.total_amount == Decimal("123.45")
    payment, = group.payments
    assert isinstance(payment, pagfor.SicrediPayrollReturnPayment)
    assert (payment.sequence, payment.movement, payment.instruction) == (1, "0", "00")
    assert (payment.clearing_house, payment.beneficiary_bank) == ("000", "748")
    assert payment.beneficiary_name == "EMPREGADO EXEMPLO"
    assert payment.payer_reference == "FOLHA-0001"
    assert payment.our_number == ""
    assert payment.scheduled_date == date(2026, 12, 10)
    assert payment.effective_date == date(2026, 12, 11)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert payment.occurrences == ("00",)
    assert (payment.beneficiary_document_type, payment.beneficiary_document) == ("1", "00001234567890")
    assert payment.raw_b_complement[211:] == " " + "0" * 14
    assert payment.authentication is not None
    assert (payment.authentication.sequence, payment.authentication.code, payment.authentication.protocol) == (
        3, "A" * 64, "P" * 25,
    )
    assert payment.authentication.occurrences == ("00",)
    assert not payment.is_settled


def test_sicredi_payroll_return_accepts_a_b_without_z_for_agendamento():
    payment, = pagfor.parse_sicredi_payroll_return(return_file(batch(a(), b())), production=True).batches[0].payments

    assert payment.authentication is None
    assert payment.occurrences == ("00",)
    assert not payment.is_settled


def test_sicredi_payroll_return_preserves_messages_and_address_for_review():
    group = batch(a(p178="MENSAGEM EMPREGADO".ljust(40)), b(p33="RUA TESTE".ljust(30)))
    header = group[0][:102] + b"MENSAGEM LOTE".ljust(40) + group[0][142:]
    returned = pagfor.parse_sicredi_payroll_return(return_file((header, *group[1:])))
    assert returned.batches[0].message == "MENSAGEM LOTE"
    payment = returned.batches[0].payments[0]
    assert payment.message == "MENSAGEM EMPREGADO"
    assert payment.raw_b_complement[18:48] == "RUA TESTE".ljust(30)
    assert not payment.is_settled


def test_sicredi_payroll_return_preserves_two_employees_and_controls():
    second = a(4, amount=2500, p74="FOLHA-0002".ljust(20))
    content = return_file(batch(a(), b(), z(), second, b(5), z(6), total=14845))

    group, = pagfor.parse_sicredi_payroll_return(content).batches

    assert [payment.sequence for payment in group.payments] == [1, 4]
    assert [payment.payer_reference for payment in group.payments] == ["FOLHA-0001", "FOLHA-0002"]
    assert [payment.scheduled_amount for payment in group.payments] == [Decimal("123.45"), Decimal("25.00")]
    assert group.total_amount == Decimal("148.45")


def test_sicredi_payroll_return_preserves_cancellation_and_occurrence_without_settlement():
    returned = pagfor.parse_sicredi_payroll_return(
        return_file(batch(a(p15="999", p231="BF"), b(), z(codes="BF"))), production=True,
    )

    payment, = returned.batches[0].payments
    assert (payment.movement, payment.instruction, payment.occurrences) == ("9", "99", ("BF",))
    assert payment.authentication is not None and payment.authentication.occurrences == ("BF",)
    assert not payment.is_settled


def test_sicredi_payroll_return_supports_multiple_lots_and_preserves_batch_occurrences():
    first = batch(a(), b(), z(), codes="BD")
    second = batch(a(lot=2, p74="FOLHA-0002".ljust(20)), b(lot=2), z(lot=2), lot=2, codes="BF")

    returned = pagfor.parse_sicredi_payroll_return(return_file(first, second))

    assert [(group.number, group.header_occurrences, group.trailer_occurrences) for group in returned.batches] == [
        (1, ("BD",), ()), (2, ("BF",), ()),
    ]


@pytest.mark.parametrize("content", [
    return_file(batch(a(), b()), version="089"),
    return_file(batch(a(), b()), direction="1"),
    return_file((record((1, "74800011C2001045"), (18, ORIGIN)), a(), b(), batch(a(), b())[-1])),
    return_file(batch(a())),
    return_file(batch(b(1), a(2))),
    return_file(batch(a(), b(), b(3))),
    return_file(batch(a(), b(), z(), z(4))),
    return_file(batch(a(), b()), count=5),
    return_file(batch(a(), b(), total=12346)),
    return_file(batch(a(), b(), trailer_filler="X")),
])
def test_sicredi_payroll_return_rejects_other_profiles_and_broken_controls(content):
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_payroll_return(content)


def test_sicredi_payroll_return_is_separate_from_current_sicredi_account_return():
    content = return_file(batch(a(), b(), z()))

    with pytest.raises(ValueError):
        pagfor.parse_sicredi_account_return(content)
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_payroll_return(return_file(batch(a(), b()), version="089"))


@pytest.mark.parametrize("production", [None, 1, "true"])
def test_sicredi_payroll_return_requires_boolean_production(production):
    with pytest.raises(TypeError):
        pagfor.parse_sicredi_payroll_return(return_file(batch(a(), b())), production=production)
