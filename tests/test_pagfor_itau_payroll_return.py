from datetime import date
from decimal import Decimal, localcontext

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


IDENTITY = "212345678000195" + " " * 20 + "01234 000000001234 7" + "EMPRESA EXEMPLO".ljust(30)


def change(row, position, value):
    return row[:position - 1] + value.encode("latin-1") + row[position - 1 + len(value):]


def change_file_trailer(payload, position, value):
    rows = payload.split(b"\r\n")
    rows[-2] = change(rows[-2], position, value)
    return b"\r\n".join(rows)


def file(*lots, version="080"):
    header = record((1, "34100000"), (15, version), (18, IDENTITY), (143, "211122026"))
    rows = [header, *(row for lot_rows in lots for row in lot_rows)]
    rows.append(record((1, "34199999"), (18, f"{len(lots):06d}{len(rows) + 1:06d}")))
    return b"\r\n".join(rows) + b"\r\n"


def lot(*details, number=1, form="01", total=12345, trailer_profile="sispag_standard_18v2"):
    header = record((1, f"341{number:04d}1C30{form}040"), (18, IDENTITY))
    if trailer_profile == "sispag_standard_18v2":
        body = f"{total:018d}" + "0" * 18
    elif trailer_profile == "acbr_salary_4x14":
        body = f"{total:014d}" + "0" * 42
    else:
        raise ValueError("Perfil de teste desconhecido.")
    return [
        header,
        *details,
        record((1, f"341{number:04d}5"), (18, f"{len(details) + 2:06d}" + body)),
    ]


def a(sequence=1, number=1, amount=12345, codes="00"):
    return record(
        (1, f"341{number:04d}3{sequence:05d}A000000341"),
        (24, "01234 000000012345 0"),
        (44, "EMPREGADO EXEMPLO".ljust(30)),
        (74, "FOLHA-001"),
        (94, "10122026REA"),
        (120, f"{amount:015d}"),
        (135, "NOSSO-NUMERO-01"),
        (155, "10122026" + f"{amount:015d}"),
        (198, "000007"),
        (204, "12345678000195"),
        (231, codes),
    )


def b(sequence=1, number=1):
    return record(
        (1, f"341{number:04d}3{sequence:05d}B"),
        (18, "212345678000195"),
        (33, "RUA DO EMPREGADO"),
        (128, "empregado@example.com"),
    )


def c(sequence=1, number=1, reference="HOL-001", cents=12345):
    return record(
        (1, f"341{number:04d}3{sequence:05d}C"),
        (15, "0" * 15),
        (38, "10122026"),
        (46, f"{cents:015d}" + "0" * 150),
        (211, reference),
    )


def opaque(segment, sequence=1, number=1, text="COMPLEMENTO OPACO"):
    return record((1, f"341{number:04d}3{sequence:05d}{segment}"), (15, text))


def z(sequence=1, number=1):
    return record(
        (1, f"341{number:04d}3{sequence:05d}Z"),
        (15, "A" * 64),
        (79, "FOLHA-001"),
        (104, "NOSSO-NUMERO-01"),
    )


@pytest.mark.parametrize(
    ("form", "trailer_profile"),
    (
        ("01", "sispag_standard_18v2"),
        ("01", "acbr_salary_4x14"),
        ("60", "sispag_standard_18v2"),
        ("60", "acbr_salary_4x14"),
    ),
)
def test_itau_payroll_return_reads_forms_and_trailer_profiles_for_manual_reconciliation(form, trailer_profile):
    returned = pagfor.parse_itau_payroll_return(file(lot(a(), form=form, trailer_profile=trailer_profile)), production=True)

    assert (returned.file_version, returned.generated_on) == ("080", date(2026, 12, 11))
    batch, = returned.batches
    assert (batch.number, batch.form, batch.trailer_profile) == (1, form, trailer_profile)
    assert batch.company_tax_id == "12345678000195"
    assert batch.debit_account == "01234 000000001234 7"
    assert batch.total_amount == Decimal("123.45")
    payment, = batch.payments
    assert (payment.sequence, payment.payer_reference, payment.our_number) == (1, "FOLHA-001", "NOSSO-NUMERO-01")
    assert payment.payment_date == payment.effective_date == date(2026, 12, 10)
    assert payment.payment_amount == payment.effective_amount == Decimal("123.45")
    assert payment.is_settled is False


def test_itau_payroll_return_preserves_d_e_f_and_reuses_b_c_z():
    d = opaque("D", text="DADOS DE HOLERITE")
    e = opaque("E", text="DADOS DE RENDIMENTO")
    f = opaque("F", text="DADOS DE BENEFICIO")

    returned = pagfor.parse_itau_payroll_return(file(lot(a(), b(), c(), d, e, f, z())), production=True)

    payment, = returned.batches[0].payments
    assert payment.beneficiary_information.email == "empregado@example.com"
    assert [(invoice.reference, invoice.nominal_amount) for invoice in payment.invoices] == [("HOL-001", Decimal("123.45"))]
    assert payment.authentication.payer_reference == "FOLHA-001"
    assert [(item.sequence, item.segment, item.raw_complement) for item in payment.raw_complements] == [
        (1, "D", d[14:].decode("latin-1")),
        (1, "E", e[14:].decode("latin-1")),
        (1, "F", f[14:].decode("latin-1")),
    ]
    assert payment.is_settled is False


def test_itau_payroll_return_preserves_repeated_e_and_f_per_employee_in_mixed_parser():
    first_details = [a(), b(), opaque("D"), opaque("E", text="CREDITOS"),
                     opaque("E", text="DESCONTOS"), opaque("F", text="MENSAGEM 1"),
                     opaque("F", text="MENSAGEM 2")]
    second_details = [a(sequence=2), b(sequence=2), opaque("D", sequence=2),
                      opaque("E", sequence=2, text="OUTRO EMPREGADO")]
    payload = file(lot(*first_details, *second_details, total=24690))
    for returned in (pagfor.parse_itau_payroll_return(payload), pagfor.parse_itau_return(payload)):
        first, second = returned.batches[0].payments
        assert [item.raw_record for item in first.raw_complements] == [row.decode("latin-1") for row in first_details[2:]]
        assert [item.raw_record for item in second.raw_complements] == [row.decode("latin-1") for row in second_details[2:]]
        assert not first.is_settled and not second.is_settled


def test_itau_payroll_return_accepts_1707_only_in_batch_agreement():
    rows = lot(a())
    rows[0] = change(rows[0], 33, "1707")
    payload = file(rows)
    for returned in (pagfor.parse_itau_payroll_return(payload), pagfor.parse_itau_return(payload)):
        assert len(returned.batches[0].payments) == 1
    bad_lot = list(rows)
    bad_lot[0] = change(bad_lot[0], 33, "1708")
    with pytest.raises(ValueError):
        pagfor.parse_itau_payroll_return(file(bad_lot))


@pytest.mark.parametrize("form", ("01", "60"))
@pytest.mark.parametrize("marker", ("    ", "1707"))
def test_payroll_return_reads_lots_with_distinct_company_and_debit_account(form, marker):
    first = lot(a())
    second = lot(a(number=2), number=2, form=form)
    second[0] = change(second[0], 18, "298765432000198")
    second[0] = change(second[0], 33, marker)
    second[0] = change(second[0], 53, "05432 000000009876 3")
    second[0] = change(second[0], 73, "EMPRESA FILIAL".ljust(30))
    payload = file(first, second)

    for parser in (pagfor.parse_itau_payroll_return, pagfor.parse_itau_return):
        result = parser(payload, production=True)
        assert result.batches[1].company_tax_id == "98765432000198"
        assert result.batches[1].debit_account == "05432 000000009876 3"
        assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)


@pytest.mark.parametrize(("position", "value"), [
    (19, "0" * 14),
    (59, "0" * 12),
    (73, " " * 30),
])
def test_itau_payroll_return_rejects_invalid_identity_in_lot(position, value):
    rows = lot(a())
    rows[0] = change(rows[0], position, value)
    for parser in (pagfor.parse_itau_payroll_return, pagfor.parse_itau_return):
        with pytest.raises(ValueError):
            parser(file(rows))


def test_itau_payroll_return_keeps_supplier_parser_separate():
    payroll = file(lot(a()))
    supplier = payroll.replace(b"1C3001040", b"1C2001040")

    with pytest.raises(ValueError):
        pagfor.parse_itau_account_return(payroll)
    with pytest.raises(ValueError):
        pagfor.parse_itau_payroll_return(supplier)


@pytest.mark.parametrize("payload", [
    lambda: file(lot(a(), form="05")),
    lambda: file(lot(a())).replace(b"1C3001040", b"1C3001039"),
    lambda: file(lot(a())).replace(IDENTITY.encode("latin-1"), (" " * 55 + "OUTRA EMPRESA".ljust(30)).encode("latin-1"), 1),
    lambda: file(lot(change(a(), 9, "00002"))),
    lambda: file(lot(a(), b(), b())),
    lambda: file(lot(a(), c(), b())),
    lambda: file(lot(a(), opaque("D"), c())),
    lambda: file(lot(a(), total=12346)),
    lambda: file(lot(a(), trailer_profile="sispag_standard_18v2")).replace(b"000000000000000000", b"00000000000000000X", 1),
    lambda: change_file_trailer(file(lot(a())), 30, "X"),
])
def test_itau_payroll_return_rejects_bad_envelope_identity_groups_or_trailer(payload):
    with pytest.raises(ValueError):
        pagfor.parse_itau_payroll_return(payload())


@pytest.mark.parametrize("production", (None, "yes", 1))
def test_itau_payroll_return_requires_boolean_production(production):
    with pytest.raises(TypeError, match="production"):
        pagfor.parse_itau_payroll_return(file(lot(a())), production=production)


def test_itau_payroll_return_does_not_pass_payroll_metadata_to_boleto_reader():
    from test_pagfor_itau_boleto_tax_return import batch as boleto_batch, file as boleto_file, j, j52

    returned = pagfor.parse_itau_boleto_return(boleto_file(boleto_batch(j(), j52())))

    assert returned.batches[0].payments[0].payer_reference == "000Abc"


def test_itau_payroll_return_compares_total_in_integer_cents_outside_caller_decimal_context():
    with localcontext() as context:
        context.prec = 4
        returned = pagfor.parse_itau_payroll_return(file(lot(a(), total=12345)))
        with pytest.raises(ValueError, match="total financeiro"):
            pagfor.parse_itau_payroll_return(file(lot(a(), total=12340)))

    assert returned.batches[0].total_amount == Decimal("123.45")


@pytest.mark.parametrize(("position", "value"), [
    (19, "0" * 14),
    (59, "0" * 12),
    (73, " " * 30),
])
def test_itau_payroll_return_rejects_empty_matching_file_and_batch_identity(position, value):
    rows = lot(a())
    rows[0] = change(rows[0], position, value)
    payload = change(file(rows), position, value)

    with pytest.raises(ValueError):
        pagfor.parse_itau_payroll_return(payload)
