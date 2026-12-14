from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_banrisul_concession_return
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
BARCODE = "8" * 44


def o(*changes, lot=1, sequence=1, codes="00"):
    return record(
        (1, f"041{lot:04d}3{sequence:05d}O000"),
        (18, BARCODE),
        (62, "CONCESSIONARIA"),
        (92, "10122026"),
        (100, "10122026"),
        (108, f"{12345:015d}"),
        (123, "ARREC-0001"),
        (143, "NOSSO-0001"),
        (231, codes),
        *changes,
    )


def w(*changes, lot=1, sequence=2):
    return record((1, f"041{lot:04d}3{sequence:05d}W"), (15, "COMPLEMENTO DE ARRECADACAO"), *changes)


def z(*changes, lot=1, sequence=2, codes="00"):
    return record(
        (1, f"041{lot:04d}3{sequence:05d}Z"),
        (15, "INDICE-RETORNO"),
        (56, "012345671234561012"),
        (79, "202600000012345"),
        (231, codes),
        *changes,
    )


def batch(*rows, lot=1, form="11", version="107", total=12345, head="", tail=""):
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


def test_reads_o_for_manual_conference():
    returned = parse_banrisul_concession_return(content(batch(o())))

    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("107", 1, date(2026, 12, 11))
    group, = returned.batches
    assert (group.form, group.version, group.total_amount) == ("11", "107", Decimal("123.45"))
    payment, = group.payments
    assert not payment.is_settled
    assert (payment.barcode, payment.concessionaire_name) == (BARCODE, "CONCESSIONARIA")
    assert (payment.due_date, payment.payment_date, payment.payment_amount) == (
        date(2026, 12, 10), date(2026, 12, 10), Decimal("123.45"),
    )
    assert (payment.payer_reference, payment.our_number, payment.occurrences) == ("ARREC-0001", "NOSSO-0001", ("00",))
    assert payment.raw_reserved == " " * 68
    assert payment.authentication is None


def test_preserves_repeated_w_and_optional_z_without_settlement():
    returned = parse_banrisul_concession_return(content(batch(o(), w(), w(sequence=3), z(sequence=4))))

    payment, = returned.batches[0].payments
    assert not payment.is_settled
    assert [item.sequence for item in payment.concession_complements] == [2, 3]
    assert all(item.raw_fields.startswith("COMPLEMENTO DE ARRECADACAO") for item in payment.concession_complements)
    assert payment.authentication is not None
    assert payment.authentication.tracking_index == "INDICE-RETORNO"
    assert payment.authentication.occurrences == ("00",)


def test_keeps_complements_associated_with_the_preceding_o():
    returned = parse_banrisul_concession_return(
        content(batch(o(), w(), z(sequence=3), o(sequence=4), w(sequence=5), total=24690))
    )

    first, second = returned.batches[0].payments
    assert not first.is_settled and not second.is_settled
    assert len(first.concession_complements) == 1 and first.authentication is not None
    assert len(second.concession_complements) == 1 and second.authentication is None


@pytest.mark.parametrize("data", [
    content(batch(o(), version="012")),
    content(batch(o(), form="13")),
    content(batch(o(), z(sequence=2), w(sequence=3))),
    content(batch(w(sequence=1), o(sequence=2))),
    content(batch(o(), z(), z(sequence=3))),
    content(batch(o()), version="106"),
])
def test_rejects_other_profiles_and_invalid_complement_order(data):
    with pytest.raises(ValueError):
        parse_banrisul_concession_return(data)
