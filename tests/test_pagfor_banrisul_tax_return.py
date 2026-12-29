from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_banrisul_return, parse_banrisul_tax_return
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
CNPJ = "12345678000195"


def n(*changes, form="17", lot=1, sequence=1, codes="00"):
    complements = {
        "17": "2100  01" + CNPJ + "17" + "112026" + f"{12345:015d}" + "0" * 30 + " " * 45,
        "16": "0561  01" + CNPJ + "16" + "01112026" + "00000000000000001" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + "10122026" + " " * 18,
        "18": "6106  01" + CNPJ + "18" + "01112026" + f"{999999:015d}" + f"{1234567:07d}" + f"{12000:015d}" + f"{234:015d}" + f"{111:015d}" + " " * 21,
    }
    return record(
        (1, f"041{lot:04d}3{sequence:05d}N000"),
        (18, "GUIA-0001"),
        (38, "NOSSO-0001"),
        (58, "CONTRIBUINTE"),
        (88, "10122026"),
        (96, f"{12345:015d}"),
        (111, complements[form]),
        (231, codes),
        *changes,
    )


def w(*changes, lot=1, sequence=2):
    return record((1, f"041{lot:04d}3{sequence:05d}W"), (15, "COMPLEMENTO FISCAL"), *changes)


def z(*changes, lot=1, sequence=2, codes="00"):
    return record(
        (1, f"041{lot:04d}3{sequence:05d}Z"),
        (15, "INDICE-RETORNO"),
        (56, "012345671234561012"),
        (79, "202600000012345"),
        (231, codes),
        *changes,
    )


def batch(*rows, form="17", lot=1, total=12345, version="012", head="", tail=""):
    return [
        record((1, f"041{lot:04d}1C22{form}{version}"), (18, ORIGIN), (231, head)),
        *rows,
        record((1, f"041{lot:04d}5"), (18, f"{len(rows) + 2:06}{total:018}"), (231, tail)),
    ]


def content(*batches, version="107"):
    rows = [row for group in batches for row in group]
    return b"\r\n".join([
        record((1, "04100000"), (18, ORIGIN), (103, "BANRISUL"), (143, "211122026090000000001" + version + "01600")),
        *rows,
        record((1, "04199999"), (18, f"{len(batches):06}{len(rows) + 2:06}" + "0" * 6)),
    ]) + b"\r\n\x1a"


def test_reads_gps_n1_for_manual_conference():
    returned = parse_banrisul_tax_return(content(batch(n())))

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("107", 1, date(2026, 12, 11))
    group, = returned.batches
    assert (group.form, group.version, group.total_amount) == ("17", "012", Decimal("123.45"))
    payment, = group.payments
    assert not payment.is_settled
    assert (payment.payer_reference, payment.our_number, payment.taxpayer_name) == ("GUIA-0001", "NOSSO-0001", "CONTRIBUINTE")
    assert (payment.payment_date, payment.payment_amount, payment.occurrences) == (date(2026, 12, 10), Decimal("123.45"), ("00",))
    assert payment.guide.revenue_code == "2100"
    assert payment.guide.period == "112026"
    assert payment.guide.principal == Decimal("123.45")
    assert payment.authentication is None


@pytest.mark.parametrize("reader", [parse_banrisul_tax_return, parse_banrisul_return])
@pytest.mark.parametrize("form", ["16", "17", "18"])
@pytest.mark.parametrize("revenue", ["123456", "001234"])
def test_federal_tax_preserves_all_six_revenue_positions(reader, form, revenue):
    payment, = reader(content(batch(n((111, revenue), form=form), form=form))).batches[0].payments

    assert payment.guide.revenue_code == revenue
    assert payment.raw_guide[:6] == revenue
    assert not payment.is_settled


def test_reads_darf_n2_for_manual_conference():
    returned = parse_banrisul_tax_return(content(batch(n(form="16"), form="16")))

    payment, = returned.batches[0].payments
    assert not payment.is_settled
    assert payment.guide.revenue_code == "0561"
    assert payment.guide.period == "01112026"
    assert payment.guide.reference == "00000000000000001"
    assert payment.guide.principal == Decimal("120.00")
    assert payment.guide.penalty == Decimal("2.34")
    assert payment.guide.interest == Decimal("1.11")
    assert payment.guide.due_date == date(2026, 12, 10)


def test_reads_darf_simples_n3_for_manual_conference():
    returned = parse_banrisul_tax_return(content(batch(n(form="18"), form="18")))

    payment, = returned.batches[0].payments
    assert not payment.is_settled
    assert payment.guide.revenue_code == "6106"
    assert payment.guide.period == "01112026"
    assert payment.guide.gross_revenue == Decimal("9999.99")
    assert payment.guide.percentage == Decimal("12345.67")
    assert payment.guide.principal == Decimal("120.00")


@pytest.mark.parametrize("reader", [parse_banrisul_tax_return, parse_banrisul_return])
@pytest.mark.parametrize("lote,registro", [("17", "16"), ("16", "18"), ("18", "17")])
def test_rejects_federal_tax_type_incompatible_with_batch(reader, lote, registro):
    with pytest.raises(ValueError, match="Forma tributária.*diverge"):
        reader(content(batch(n(form=registro), form=lote)))


def test_preserves_repeated_w_and_optional_z_without_settlement():
    returned = parse_banrisul_tax_return(content(batch(n(), w(), w(sequence=3), z(sequence=4))))

    payment, = returned.batches[0].payments
    assert not payment.is_settled
    assert [item.sequence for item in payment.tax_complements] == [2, 3]
    assert all(item.raw_fields.startswith("COMPLEMENTO FISCAL") for item in payment.tax_complements)
    assert payment.authentication is not None
    assert payment.authentication.tracking_index == "INDICE-RETORNO"
    assert payment.authentication.occurrences == ("00",)


@pytest.mark.parametrize("guide", [n(), n(codes="BD")])
def test_never_settles_even_when_return_is_successful(guide):
    payment, = parse_banrisul_tax_return(content(batch(guide))).batches[0].payments

    assert not payment.is_settled


@pytest.mark.parametrize("data", [
    content(batch(n(), version="107")),
    content(batch(n(), form="30")),
    content(batch(n(), z(sequence=2), w(sequence=3))),
    content(batch(n()), version="106"),
])
def test_rejects_other_profiles_and_out_of_order_complements(data):
    with pytest.raises(ValueError):
        parse_banrisul_tax_return(data)
