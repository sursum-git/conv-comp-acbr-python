from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = (
    "212345678000195"
    + "Folha-123".ljust(20)
    + "00112 0000000000453 "
    + "INDUSTRIA".ljust(30)
)


def a(sequence=1, lot=1, amount=12345, **changes):
    fields = {
        1: f"422{lot:04d}3{sequence:05d}A00000042204567 9876543210128 ",
        44: "EMPREGADO EXEMPLO".ljust(30),
        74: "FOLHA-0001".ljust(20),
        94: "10122026BRL" + "0" * 15 + f"{amount:015d}",
        135: "NOSSO-0001".ljust(20),
        155: "11122026" + f"{amount:015d}",
        178: "FP01",
        218: "00",
        220: "00000",
        227: "NAO",
        231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def b(sequence=2, lot=1, **changes):
    fields = {
        1: f"422{lot:04d}3{sequence:05d}B   ",
        18: "100001234567890",
        128: "MAT-0001".ljust(10),
        148: "ana@example.com".ljust(50),
        208: "11987654321",
        219: "0" * 7,
        226: "0",
        227: "0" * 6,
        233: "0" * 8,
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def z(sequence=3, lot=1, *, codes="00", **changes):
    fields = {
        1: f"422{lot:04d}3{sequence:05d}Z",
        15: "A" * 64,
        79: "P" * 25,
        231: codes,
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def payroll_batch(*details, lot=1, total=12345, origin=ORIGIN, codes="", version="046"):
    return (
        record(
            (1, f"422{lot:04d}1C3001{version}"), (18, origin), (103, "HD01"), (223, "01"), (231, codes),
        ),
        *details,
        record((1, f"422{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}"), (231, codes)),
    )


def return_file(
    *batches, sequence="000078", count=None, direction="2", density="00000", generated_time="123000",
    origin=ORIGIN, header_codes="", trailer_codes="",
):
    rows = [row for batch in batches for row in batch]
    header = record(
        (1, "42200000"), (18, origin), (103, "BANCO SAFRA S/A".ljust(30)),
        (143, direction + "11122026" + generated_time + sequence + "103" + density), (231, header_codes),
    )
    trailer = record(
        (1, "42299999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}000000"), (231, trailer_codes),
    )
    return b"\r\n".join((header, *rows, trailer)) + b"\r\n\x1a"


def test_reads_settled_safra_payroll_a_b_z_and_employee_fields():
    returned = pagfor.parse_safra_payroll_return(return_file(payroll_batch(a(), b(), z())), production=True)

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("103", 78, date(2026, 12, 11))
    batch, = returned.batches
    assert (batch.number, batch.form, batch.version, batch.company_tax_id, batch.agreement_code) == (
        1, "01", "046", "12345678000195", "Folha-123",
    )
    assert batch.total_amount == Decimal("123.45")
    payment, = batch.payments
    assert isinstance(payment, pagfor.SafraPayrollReturnPayment)
    assert (payment.sequence, payment.movement, payment.instruction) == (1, "0", "00")
    assert (payment.payer_reference, payment.our_number, payment.payment_information) == (
        "FOLHA-0001", "NOSSO-0001", "FP01",
    )
    assert payment.scheduled_date == date(2026, 12, 10)
    assert payment.effective_date == date(2026, 12, 11)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert (payment.beneficiary_document_type, payment.beneficiary_document) == ("1", "00001234567890")
    assert (payment.employee.employee_registration, payment.employee.email, payment.employee.mobile_phone) == (
        "MAT-0001", "ana@example.com", "11987654321",
    )
    assert payment.authentication is not None
    assert (payment.authentication.code, payment.authentication.protocol) == ("A" * 64, "P" * 25)
    assert payment.is_settled


@pytest.mark.parametrize("location", ("file_header", "file_trailer", "batch_header", "batch_trailer", "z"))
def test_unconfirmed_control_occurrences_prevent_settlement(location):
    details = (a(), b(), z(codes="BD" if location == "z" else "00"))
    batch = list(payroll_batch(*details))
    if location in ("batch_header", "batch_trailer"):
        index = 0 if location == "batch_header" else -1
        batch[index] = batch[index][:230] + b"BD" + batch[index][232:]
    result = pagfor.parse_safra_payroll_return(return_file(
        batch,
        header_codes="BD" if location == "file_header" else "",
        trailer_codes="BD" if location == "file_trailer" else "",
    ), production=True)

    assert not result.batches[0].payments[0].is_settled
    if location == "file_header":
        assert result.header_occurrences == ("BD",)
        assert result.raw_header_occurrences == "BD" + " " * 8
    if location == "file_trailer":
        assert result.trailer_occurrences == ("BD",)
        assert result.raw_trailer_occurrences == "BD" + " " * 8


def test_unconfirmed_batch_occurrence_only_blocks_its_own_payments():
    second_a = a(lot=2, p135="NOSSO-0002".ljust(20))
    second_z = z(lot=2, p15="B" * 64, p79="Q" * 25)
    result = pagfor.parse_safra_payroll_return(return_file(
        payroll_batch(a(), b(), z(), codes="BD"),
        payroll_batch(second_a, b(lot=2), second_z, lot=2),
    ), production=True)

    assert [batch.payments[0].is_settled for batch in result.batches] == [False, True]


def test_unconfirmed_file_occurrence_blocks_payments_in_every_batch():
    second_a = a(lot=2, p135="NOSSO-0002".ljust(20))
    second_z = z(lot=2, p15="B" * 64, p79="Q" * 25)
    result = pagfor.parse_safra_payroll_return(return_file(
        payroll_batch(a(), b(), z()),
        payroll_batch(second_a, b(lot=2), second_z, lot=2),
        trailer_codes="BD",
    ), production=True)

    assert all(not batch.payments[0].is_settled for batch in result.batches)


def test_keeps_confirmation_portability_and_nonproduction_for_manual_review():
    confirmation = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(a(p231="BD"), b(), codes="BD")), production=True,
    ).batches[0].payments[0]
    ported = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(a(p227="EXT"), b(), z())), production=True,
    ).batches[0].payments[0]
    nonproduction = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(a(), b(), z())), production=False,
    ).batches[0].payments[0]

    assert confirmation.authentication is None and not confirmation.is_settled
    assert confirmation.occurrences == ("BD",)
    assert (ported.portability, ported.is_settled) == ("EXT", False)
    assert not nonproduction.is_settled


def test_preserves_two_employees_and_blocks_settlement_when_lot_total_diverges():
    second = a(4, amount=2500, p74="FOLHA-0002".ljust(20), p135="NOSSO-0002".ljust(20))
    returned = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(a(), b(), z(), second, b(5), z(6), total=14846)), production=True,
    )

    batch, = returned.batches
    assert batch.total_amount == Decimal("148.46")
    assert [payment.payer_reference for payment in batch.payments] == ["FOLHA-0001", "FOLHA-0002"]
    assert not any(payment.is_settled for payment in batch.payments)


def test_blocks_settlement_for_duplicate_bank_or_authentication_identities():
    same_bank_number = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(
            a(), b(), z(),
            a(4, amount=2500, p74="FOLHA-0002".ljust(20)), b(5), z(6, p15="B" * 64, p79="Q" * 25),
            total=14845,
        )),
        production=True,
    ).batches[0].payments
    same_authentication = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(
            a(), b(), z(),
            a(4, amount=2500, p74="FOLHA-0002".ljust(20), p135="NOSSO-0002".ljust(20)), b(5), z(6),
            total=14845,
        )),
        production=True,
    ).batches[0].payments

    assert not any(payment.is_settled for payment in same_bank_number)
    assert not any(payment.is_settled for payment in same_authentication)


@pytest.mark.parametrize("details", [
    lambda: (a(),),
    lambda: (a(), b(), b(3)),
    lambda: (a(), z(2)),
    lambda: (a(), b(), z(), z(4)),
    lambda: (a(), b(3)),
])
def test_rejects_missing_repeated_or_out_of_order_payroll_segments(details):
    with pytest.raises(ValueError):
        pagfor.parse_safra_payroll_return(return_file(payroll_batch(*details())))


@pytest.mark.parametrize("content", [
    lambda: return_file(payroll_batch(a(), b()), direction="1"),
    lambda: return_file(payroll_batch(a(), b()), density="01600"),
    lambda: return_file(payroll_batch(a(), b(), version="000")),
    lambda: return_file(payroll_batch(a(), b(), origin=ORIGIN[:-1] + "X")),
    lambda: return_file(payroll_batch(a(), b()), count=5),
    lambda: return_file(payroll_batch(a(), b()), generated_time="250000"),
    lambda: return_file(payroll_batch(a(), b()), header_codes="!!"),
    lambda: return_file(payroll_batch(a(), b()), trailer_codes="!!"),
    lambda: return_file(payroll_batch(a(p105="ABCDEFGHIJKLMNO"), b())),
    lambda: return_file(payroll_batch(a(), b()))[:-1],
])
def test_rejects_other_profiles_and_file_controls(content):
    with pytest.raises(ValueError):
        pagfor.parse_safra_payroll_return(content())


def test_rejects_blank_company_identity_and_internal_lf_records():
    blank_identity = " " * len(ORIGIN)
    with pytest.raises(ValueError):
        pagfor.parse_safra_payroll_return(
            return_file(payroll_batch(a(), b(), z(), origin=blank_identity), origin=blank_identity), production=True,
        )

    content = return_file(payroll_batch(a(), b(), z()))
    with pytest.raises(ValueError):
        pagfor.parse_safra_payroll_return(content[:-3].replace(b"\r\n", b"\n") + content[-3:], production=True)


def test_preserves_numeric_employee_ispb_for_portability_manual_review():
    payment = pagfor.parse_safra_payroll_return(
        return_file(payroll_batch(a(p227="EXT"), b(p233="12345678"), z())), production=True,
    ).batches[0].payments[0]

    assert payment.employee.ispb == "12345678"
    assert payment.employee.occurrences == ()
    assert payment.employee.raw_occurrences == "00" + "12345678"
    assert payment.employee.raw_segment_b[232:240] == "12345678"
    assert not payment.is_settled


def test_keeps_supplier_parser_separate_and_requires_boolean_production():
    content = return_file(payroll_batch(a(), b(), z()))

    with pytest.raises(ValueError):
        pagfor.parse_safra_account_return(content)
    assert "parse_safra_payroll_return" in pagfor.__all__
    for production in (None, 1, "true"):
        with pytest.raises(TypeError, match="production"):
            pagfor.parse_safra_payroll_return(content, production=production)
