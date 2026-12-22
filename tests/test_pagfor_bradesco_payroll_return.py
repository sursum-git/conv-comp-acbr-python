from datetime import date
from decimal import Decimal, localcontext

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195" + "Conv-A".ljust(20) + "00123X0000000043212 " + "Empresa".ljust(30)


def change(row, pos, value):
    return row[:pos - 1] + value.encode("latin-1") + row[pos - 1 + len(value):]


def a(seq=1, ours="000Banco000abc", amount=12345, reference="000EmpresaDoc", occurrence="00"):
    return record(
        (1, f"23700013{seq:05}A00000023700123X0000000012342 "),
        (44, "EMPREGADO EXEMPLO".ljust(30)),
        (74, reference),
        (94, "10122026BRL" + "0" * 15 + f"{amount:015d}"),
        (135, ours),
        (155, "10122026" + f"{amount:015d}"),
        (230, "0" + occurrence),
    )


def b(seq=2, document="100052998224725"):
    return record(
        (1, f"23700013{seq:05}B"),
        (18, document),
        (63, "00000"),
        (118, "0" * 8),
        (128, "0" * 83),
        (226, "0" * 7),
        (233, " " * 8),
    )


def c(seq=2):
    return record((1, f"23700013{seq:05}C"), (18, "0" * 110))


def five(seq=2):
    return record((1, f"23700013{seq:05}5"), (18, "123456789"), (231, "BD"))


def z(seq=2):
    return record((1, f"23700013{seq:05}Z"), (15, "A" * 64), (79, "0Protocolo"), (231, "00"))


def batch(*rows, total=12345, number=1, service="30", form="01", version="045", indicator="01"):
    return [
        record((1, f"237{number:04}1C{service}{form}{version}"), (18, ORIGIN), (223, indicator)),
        *(change(row, 4, f"{number:04}") for row in rows),
        record((1, f"237{number:04}5"), (18, f"{len(rows) + 2:06}{total:018}" + "0" * 18 + "000001")),
    ]


def content(*batches, marker="   ", version="089", flow="2"):
    rows = [
        record(
            (1, "23700000"),
            (18, ORIGIN),
            (103, "BANCO BRADESCO S.A".ljust(30)),
            (143, f"{flow}11122026120000000045{version}01600"),
            (172, marker),
        ),
    ]
    rows.extend(row for group in batches for row in group)
    rows.append(record((1, "23799999"), (18, f"{len(batches):06}{len(rows) + 1:06}000000")))
    return b"\r\n".join(rows) + b"\r\n"


def test_reads_salary_abz_for_conference_without_automatic_settlement():
    returned = pagfor.parse_bradesco_payroll_return(content(batch(a(), b(), z(3))), production=True)

    assert isinstance(returned, pagfor.BradescoAccountReturn)
    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("089", 45, date(2026, 12, 11))
    group, = returned.batches
    assert (group.number, group.form, group.company_tax_id, group.agreement_code) == (
        1, "01", "12345678000195", "Conv-A".ljust(20),
    )
    assert group.debit_account == "00123X0000000043212 "
    assert group.total_amount == Decimal("123.45")
    payment, = group.payments
    assert (payment.sequence, payment.payer_reference, payment.our_number) == (1, "000EmpresaDoc", "000Banco000abc")
    assert payment.beneficiary_name == "EMPREGADO EXEMPLO"
    assert payment.beneficiary_document_type == "1"
    assert payment.beneficiary_document == "00052998224725"
    assert payment.raw_b_complement == b()[14:].decode("latin-1")
    assert payment.scheduled_date == payment.effective_date == date(2026, 12, 10)
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert payment.authentication is not None
    assert (payment.authentication.sequence, payment.authentication.protocol) == (3, "0Protocolo")
    assert payment.occurrences == ("00",)
    assert payment.is_settled is False


def test_preserves_optional_complements_and_a_only_events_without_settlement():
    returned = pagfor.parse_bradesco_payroll_return(content(batch(a(), c(2), five(3), z(4))))

    payment, = returned.batches[0].payments
    assert payment.beneficiary_document is None
    assert payment.additional_data is not None
    assert payment.debit_list is not None
    assert payment.debit_list.number == "123456789"
    assert payment.authentication is not None and payment.authentication.sequence == 4
    assert payment.is_settled is False

    a_only = pagfor.parse_bradesco_payroll_return(content(batch(a())))
    assert a_only.batches[0].payments[0].is_settled is False

    effective = pagfor.parse_bradesco_payroll_return(content(batch(a(), z(2))))
    assert effective.batches[0].payments[0].authentication is not None


def test_reads_two_employees_and_sums_only_the_a_records():
    returned = pagfor.parse_bradesco_payroll_return(
        content(batch(a(), b(), a(3, amount=2500, reference="FOLHA-002"), b(4), total=14845)),
        production=True,
    )

    group, = returned.batches
    assert [payment.sequence for payment in group.payments] == [1, 3]
    assert [payment.payer_reference for payment in group.payments] == ["000EmpresaDoc", "FOLHA-002"]
    assert [payment.scheduled_amount for payment in group.payments] == [Decimal("123.45"), Decimal("25.00")]
    assert group.total_amount == Decimal("148.45")
    assert all(not payment.is_settled for payment in group.payments)


def test_reads_multiple_salary_batches_without_automatic_settlement():
    returned = pagfor.parse_bradesco_payroll_return(
        content(batch(a(), b()), batch(a(reference="FOLHA-002"), b(), number=2)),
        production=True,
    )

    assert [group.number for group in returned.batches] == [1, 2]
    assert [group.payments[0].payer_reference for group in returned.batches] == ["000EmpresaDoc", "FOLHA-002"]
    assert all(not payment.is_settled for group in returned.batches for payment in group.payments)


def test_accepts_latin1_company_name_matching_the_generated_remittance_profile():
    name = "EMPRESA AÇÚCAR".ljust(30)
    rows = batch(a(), b())
    rows[0] = change(rows[0], 73, name)
    payload = change(content(tuple(rows)), 73, name)

    returned = pagfor.parse_bradesco_payroll_return(payload)

    assert returned.batches[0].payments[0].beneficiary_name == "EMPREGADO EXEMPLO"


def test_compares_the_total_in_integer_cents_outside_caller_decimal_context():
    payload = content(batch(a(), b(), a(3, amount=2500), b(4), total=14845))

    with localcontext() as context:
        context.prec = 4
        returned = pagfor.parse_bradesco_payroll_return(payload)

    assert returned.batches[0].total_amount == Decimal("148.45")


def test_keeps_supplier_parser_separate_and_exports_the_salary_parser():
    payroll = content(batch(a(), b()))
    supplier = content(batch(a(), b(), service="20"))

    assert "parse_bradesco_payroll_return" in pagfor.__all__
    with pytest.raises(ValueError, match="C/20"):
        pagfor.parse_bradesco_account_return(payroll)
    with pytest.raises(ValueError, match="C/30"):
        pagfor.parse_bradesco_payroll_return(supplier)


@pytest.mark.parametrize(
    "payload",
    [
        lambda: content(batch(a(), b(), form="03")),
        lambda: content(batch(a(), b(), version="044")),
        lambda: content(batch(a(), b(), indicator="02")),
        lambda: content(batch(a(), b()), marker="PIX"),
        lambda: content(batch(a(), b()), version="088"),
        lambda: content(batch(a(), b()), flow="1"),
        lambda: content(tuple([change(batch(a(), b())[0], 33, "Outro"), *batch(a(), b())[1:]])),
        lambda: content(batch(b(1))),
        lambda: content(batch(z(1), a(2))),
        lambda: content(batch(a(), b(), b(3))),
        lambda: content(batch(a(), z(2), c(3))),
    ],
)
def test_rejects_wrong_salary_profile_or_invalid_physical_groups(payload):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_payroll_return(payload())


@pytest.mark.parametrize(
    "payload",
    [
        lambda: content(batch(a(), b(), total=12346)),
        lambda: content(batch(change(a(), 120, "X" * 15), b())),
        lambda: content(batch(a(), b()), marker="BAD"),
        lambda: content(batch(a(), b()), flow="1"),
        lambda: content(batch(a(), b(), number=2)),
    ],
)
def test_rejects_invalid_financial_or_file_controls(payload):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_payroll_return(payload())


@pytest.mark.parametrize("origin", (" " * 85, "0" * 85))
def test_rejects_invalid_matching_file_and_batch_origin(origin):
    rows = batch(a(), b())
    rows[0] = change(rows[0], 18, origin)
    payload = change(content(tuple(rows)), 18, origin)

    with pytest.raises(ValueError):
        pagfor.parse_bradesco_payroll_return(payload)


def test_rejects_non_numeric_debit_notice():
    rows = batch(a(), b())
    rows[-1] = change(rows[-1], 60, "ABCDEF")

    with pytest.raises(ValueError):
        pagfor.parse_bradesco_payroll_return(content(tuple(rows)))


@pytest.mark.parametrize("production", (None, "yes", 1))
def test_requires_boolean_production(production):
    with pytest.raises(TypeError, match="production"):
        pagfor.parse_bradesco_payroll_return(content(batch(a(), b())), production=production)

