from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


OWNER = "2AB123456000195" + " " * 20 + "0000190001234567897 EMPRESA INTER"
BARCODE = "3419" + "0" * 40


def party(registration_type, registration_number, name):
    return registration_type + registration_number.zfill(15) + name.ljust(40)


PAYER = party("2", "12345678000195", "EMPRESA INTER")
BENEFICIARY = party("1", "12345678901", "JOAO")


def j(*changes, lot=1, sequence=1, barcode=BARCODE, beneficiary="LOJA COMERCIO", due_date="15122026",
      nominal=2000, discount=25, addition=5, payment_date="15122026", paid=1980,
      payer_reference="FAT-01", our_number="NOSSO-01", codes="00"):
    fields = {
        1: f"077{lot:04d}3{sequence:05d}J000",
        18: barcode,
        62: beneficiary,
        92: due_date,
        100: f"{nominal:015d}",
        115: f"{discount:015d}",
        130: f"{addition:015d}",
        145: payment_date,
        153: f"{paid:015d}",
        183: payer_reference,
        203: our_number,
        223: "09",
        231: codes,
    }
    fields.update(changes)
    return record(*fields.items())


def j52(*changes, lot=1, sequence=2, payer=PAYER, beneficiary=BENEFICIARY, company_document="DOC-EMPRESA",
        instruction="00"):
    fields = {
        1: f"077{lot:04d}3{sequence:05d}J {instruction}52",
        20: payer,
        76: beneficiary,
        188: company_document,
    }
    fields.update(changes)
    return record(*fields.items())


def pix_j52(*changes, lot=1, sequence=3, pix_key="https://pix.inter/cob/123", pix_txid="TXID-123"):
    fields = {
        1: f"077{lot:04d}3{sequence:05d}J 0052",
        20: PAYER,
        76: BENEFICIARY,
        132: pix_key,
        211: pix_txid,
    }
    fields.update(changes)
    return record(*fields.items())


def batch(*details, lot=1, form="31", total=1980, head="", tail="", version="046"):
    return [
        record((1, f"077{lot:04d}1C20{form}{version}"), (18, OWNER), (231, head)),
        *details,
        record((1, f"077{lot:04d}5"), (18, f"{len(details) + 2:06}{total:018}"), (231, tail)),
    ]


def content(*groups):
    rows = [row for group in groups for row in group]
    return b"\r\n".join([
        record((1, "07700000"), (18, OWNER), (103, "BANCO INTER"), (143, "21112202616300000000110701600")),
        *rows,
        record((1, "07799999"), (18, f"{len(groups):06}{len(rows) + 2:06}")),
    ])


def read(data, **options):
    return pagfor.parse_inter_boleto_return(data, **options)


@pytest.mark.parametrize("form", ["30", "31"])
def test_reads_inter_conventional_boleto_j_j52_for_conference(form):
    result = read(content(batch(j(), j52(), form=form)))

    assert (result.file_version, result.file_sequence, result.generated_on) == ("107", 1, date(2026, 12, 11))
    group, = result.batches
    payment, = group.payments
    assert (group.number, group.form, group.version, group.company_tax_id, group.debit_account) == (
        1, form, "046", "AB123456000195", "0000190001234567897 ",
    )
    assert group.total_amount == Decimal("19.80")
    assert (payment.sequence, payment.movement, payment.barcode, payment.beneficiary_name) == (
        1, "000", BARCODE, "LOJA COMERCIO",
    )
    assert (payment.due_date, payment.title_amount, payment.discount, payment.addition) == (
        date(2026, 12, 15), Decimal("20.00"), Decimal("0.25"), Decimal("0.05"),
    )
    assert (payment.payment_date, payment.payment_amount, payment.payer_reference, payment.our_number) == (
        date(2026, 12, 15), Decimal("19.80"), "FAT-01", "NOSSO-01",
    )
    assert payment.currency_code == "09" and payment.occurrences == ("00",)
    assert payment.j52 is not None and payment.pix_j52 is None
    assert (payment.j52.sequence, payment.j52.instruction, payment.j52.payer.name, payment.j52.beneficiary.name) == (
        2, "00", "EMPRESA INTER", "JOAO",
    )
    assert payment.j52.raw_reserved == " " * 56 and payment.j52.company_document == "DOC-EMPRESA"
    assert not payment.is_settled


def test_reads_inter_pix_boleto_with_conventional_and_pix_j52():
    result = read(content(batch(j(), j52(), pix_j52(), form="47")), production=True)

    payment, = result.batches[0].payments
    assert payment.j52 is not None and payment.pix_j52 is not None
    assert (payment.j52.sequence, payment.j52.payer.name, payment.j52.beneficiary.name) == (
        2, "EMPRESA INTER", "JOAO",
    )
    assert (payment.pix_j52.sequence, payment.pix_j52.payer.name, payment.pix_j52.beneficiary.name) == (
        3, "EMPRESA INTER", "JOAO",
    )
    assert (payment.pix_j52.pix_key, payment.pix_j52.pix_txid) == (
        "https://pix.inter/cob/123", "TXID-123",
    )
    assert not payment.is_settled


def test_keeps_multiple_inter_boleto_batches_and_occurrences_for_conference():
    first = batch(j(codes="BD"), j52(), lot=1, form="30")
    second = batch(j(lot=2, codes="00"), j52(lot=2), lot=2, form="31")

    result = read(content(first, second), production=True)

    assert [(item.number, item.form, item.payments[0].occurrences, item.payments[0].is_settled)
            for item in result.batches] == [(1, "30", ("BD",), False), (2, "31", ("00",), False)]


@pytest.mark.parametrize("details,form", [
    ((j(),), "31"),
    ((j(), j52(), pix_j52()), "31"),
    ((j(), j52()), "47"),
    ((j(), j52(), pix_j52(), pix_j52(sequence=4)), "47"),
    ((j(), j52(instruction="01")), "31"),
    ((j(), record((1, "0770001300003Z"))), "31"),
    ((j52(sequence=1), j(sequence=2)), "31"),
])
def test_rejects_missing_extra_or_out_of_order_inter_boleto_complements(details, form):
    with pytest.raises(ValueError):
        read(content(batch(*details, form=form)))


@pytest.mark.parametrize("group", [
    batch(j(), j52(), version="000"),
    batch(j(), j52(), form="01"),
    batch(j(), j52(), total=1981),
    batch(j(), j52(), head="HA"),
    batch(j(), j52(), tail="HA"),
])
def test_rejects_invalid_inter_boleto_lot_controls(group):
    with pytest.raises(ValueError):
        read(content(group))


def test_rejects_non_bytes_inter_boleto_return():
    with pytest.raises(TypeError):
        read("retorno")
