from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ACCOUNT = "0012340003000001335 "
ORIGIN = "201234567000189001234"


def change(row, start, value):
    return row[:start - 1] + value.encode("latin-1") + row[start - 1 + len(value):]


def a(sequence=1, lot=1, reference="000001", amount=12345, occurrence="00"):
    return record(
        (1, f"104{lot:04d}3{sequence:05d}A0000001040001230001000004567 "),
        (44, "EMPREGADO EXEMPLO"),
        (74, reference),
        (93, "1" + "15122026BRL" + "0" * 15 + f"{amount:015d}"),
        (147, "01N1150015122026" + f"{amount:015d}"),
        (218, "00"),
        (230, "0" + occurrence),
    )


def b(sequence=2, lot=1, document="100001234567890"):
    return record(
        (1, f"104{lot:04d}3{sequence:05d}B   "),
        (18, document),
        (33, "RUA DO EMPREGADO"),
        (63, "00012"),
        (68, "SALA 3"),
        (83, "CENTRO"),
        (98, "FORTALEZA"),
        (118, "60000000CE"),
        (128, "15122026" + "0" * 75),
    )


def z(sequence=3, lot=1):
    return record((1, f"104{lot:04d}3{sequence:05d}Z"), (79, "00000" + "1" * 20))


def batch(*details, lot=1, commitment="02", form="01", version="041", total=12345, occurrences=""):
    agreement = f"001234{commitment}0098"
    return (
        record((1, f"104{lot:04d}1C30{form}{version}"), (18, ORIGIN + agreement[6:] + "07"),
               (53, ACCOUNT), (73, "EMPRESA EXEMPLO".ljust(30)), (173, "00000"),
               (213, "0" * 8), (231, occurrences)),
        *(change(row, 4, f"{lot:04d}") for row in details),
        record((1, f"104{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24)),
    )


def content(*batches, environment="P", version="080", flow="2", count=None):
    details = [row for batch_rows in batches for row in batch_rows]
    return b"\r\n".join([
        record((1, "10400000"), (18, ORIGIN + "07" + environment), (46, "0000"), (53, ACCOUNT),
               (73, "EMPRESA EXEMPLO".ljust(30)), (103, "CAIXA".ljust(30)),
               (143, flow + "16122026121500000022" + version + "01600"), (226, "000")),
        *details,
        record((1, "10499999"), (18, f"{len(batches):06d}{count or len(details) + 2:06d}000000")),
    ]) + b"\r\n"


@pytest.mark.parametrize("commitment", ("02", "06"))
def test_caixa_payroll_return_reads_a_b_z_for_manual_reconciliation(commitment):
    returned = pagfor.parse_caixa_payroll_return(content(batch(a(), b(), z(), commitment=commitment)), production=True)

    assert isinstance(returned, pagfor.CaixaAccountReturn)
    assert (returned.file_version, returned.file_sequence, returned.environment) == ("080", 22, "P")
    assert returned.generated_on == date(2026, 12, 16)
    group, = returned.batches
    assert (group.number, group.form, group.company_tax_id, group.agreement_code) == (
        1, "01", "01234567000189", f"001234{commitment}0098",
    )
    assert group.debit_account == ACCOUNT and group.total_amount == Decimal("123.45")
    payment, = group.payments
    assert (payment.sequence, payment.payer_reference, payment.our_number) == (1, "000001", "")
    assert payment.beneficiary_name == "EMPREGADO EXEMPLO"
    assert payment.beneficiary_document == "0001234567890".zfill(14)
    assert payment.scheduled_date == payment.effective_date == date(2026, 12, 15)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert payment.raw_b_complement[18:48] == "RUA DO EMPREGADO".ljust(30)
    assert payment.raw_b_complement[48:53] == "00012"
    assert payment.raw_b_complement[53:68] == "SALA 3".ljust(15)
    assert payment.raw_b_complement[68:83] == "CENTRO".ljust(15)
    assert payment.raw_b_complement[83:103] == "FORTALEZA".ljust(20)
    assert payment.raw_b_complement[103:113] == "60000000CE"
    assert payment.authentication.protocol == "00000" + "1" * 20
    assert payment.is_settled is False


def test_caixa_payroll_return_accepts_a_b_without_z_and_two_employees():
    second_a = a(3, reference="000002", amount=2500)
    returned = pagfor.parse_caixa_payroll_return(content(batch(a(), b(), second_a, b(4), total=14845)))

    group, = returned.batches
    assert [payment.sequence for payment in group.payments] == [1, 3]
    assert [payment.payer_reference for payment in group.payments] == ["000001", "000002"]
    assert [payment.scheduled_amount for payment in group.payments] == [Decimal("123.45"), Decimal("25.00")]
    assert group.total_amount == Decimal("148.45")
    assert all(payment.authentication is None and not payment.is_settled for payment in group.payments)


@pytest.mark.parametrize("total", (0, 12345))
def test_caixa_payroll_return_accepts_cancellation_with_zero_or_echoed_total(total):
    cancellation = change(a(), 15, "900")
    returned = pagfor.parse_caixa_payroll_return(content(batch(cancellation, b(), total=total)), production=True)

    group, = returned.batches
    payment, = group.payments
    assert group.total_amount == Decimal(total) / 100
    assert payment.movement == "9" and payment.is_settled is False


@pytest.mark.parametrize("total", (12345, 14845, 13000))
def test_caixa_payroll_return_mixed_inclusion_and_cancellation_totals(total):
    cancellation = change(a(3, reference="000002", amount=2500), 15, "900")
    payload = content(batch(a(), b(), cancellation, b(4), total=total))
    if total == 13000:
        with pytest.raises(ValueError, match="total financeiro"):
            pagfor.parse_caixa_payroll_return(payload, production=True)
        return
    group, = pagfor.parse_caixa_payroll_return(payload, production=True).batches
    assert [payment.movement for payment in group.payments] == ["0", "9"]
    assert group.total_amount == Decimal(total) / 100
    assert all(not payment.is_settled for payment in group.payments)


def test_caixa_payroll_return_keeps_supplier_parser_separate():
    payroll = content(batch(a(), b()))
    supplier = content(batch(a(), b(), commitment="01"))
    supplier = supplier.replace(b"1C3001041", b"1C2001041")

    with pytest.raises(ValueError, match="C/20"):
        pagfor.parse_caixa_account_return(payroll)
    with pytest.raises(ValueError, match="C/30"):
        pagfor.parse_caixa_payroll_return(supplier)


@pytest.mark.parametrize("payload", [
    lambda: content(batch(a(), b(), form="05")),
    lambda: content(batch(a(), b(), version="040")),
    lambda: content(batch(a(), b(), commitment="01")),
    lambda: content(batch(a(), b(), commitment="03")),
    lambda: content(batch(a(), b(), commitment="99")),
    lambda: content(batch(a())),
    lambda: content(batch(a(), b(), b(3))),
    lambda: content(batch(a(), b(), z(), z(4))),
    lambda: content(batch(b(1), a(2))),
    lambda: content(batch(a(), b(3))),
    lambda: content(batch(a(), change(b(), 14, "C"))),
    lambda: content(batch(a(), b(), total=12346)),
    lambda: content(batch(a(), b()), count=5),
    lambda: content(batch(a(), b()), version="081"),
    lambda: content(batch(a(), b()), flow="1"),
])
def test_caixa_payroll_return_rejects_bad_envelope_groups_or_controls(payload):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(payload())


@pytest.mark.parametrize("change_start, value", [
    (18, "299999999999999"),
    (33, "999999"),
    (45, "99"),
    (53, "9999900003000001335 "),
])
def test_caixa_payroll_return_rejects_batch_identity_different_from_file(change_start, value):
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], change_start, value)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(content(tuple(rows)))


def test_caixa_payroll_return_rejects_non_numeric_matching_parameter():
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], 45, "AA")
    payload = change(content(tuple(rows)), 39, "AA")

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(payload)


@pytest.mark.parametrize("file_start, batch_start, value", [
    (18, 18, "000000000000000"),
    (33, 33, "000000"),
    (53, 53, "00000000000000000000"),
    (73, 73, " " * 30),
])
def test_caixa_payroll_return_rejects_invalid_matching_file_and_batch_identity(
    file_start, batch_start, value,
):
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], batch_start, value)
    payload = change(content(tuple(rows)), file_start, value)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(payload)


def test_caixa_payroll_return_rejects_populated_file_reserved_header():
    payload = change(content(batch(a(), b())), 172, "X" * 20)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(payload)


@pytest.mark.parametrize("start, value", [
    (41, "X"),
    (144, "32132026"),
    (152, "256199"),
    (172, "PIX"),
    (192, "X" * 20),
])
def test_caixa_payroll_return_rejects_invalid_file_header_controls(start, value):
    payload = change(content(batch(a(), b())), start, value)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(payload)


@pytest.mark.parametrize("start, value", [
    (73, "EMPRESA DIVERGENTE".ljust(30)),
    (103, "X" * 70),
    (173, "99999"),
    (178, "X" * 35),
    (213, "1" * 8),
    (221, "X" * 20),
])
def test_caixa_payroll_return_rejects_invalid_batch_header_controls(start, value):
    rows = list(batch(a(), b()))
    rows[0] = change(rows[0], start, value)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_payroll_return(content(tuple(rows)))


@pytest.mark.parametrize("production", (None, "yes", 1))
def test_caixa_payroll_return_requires_boolean_production(production):
    with pytest.raises(TypeError, match="production"):
        pagfor.parse_caixa_payroll_return(content(batch(a(), b())), production=production)
