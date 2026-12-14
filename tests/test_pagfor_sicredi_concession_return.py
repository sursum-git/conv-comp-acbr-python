from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_sicredi_account_return import ORIGIN, return_file, z


BARCODE = "84690000000362700060002000102000000457986596"
OTHER_BARCODE = "86650000000362700001234000000000000000000001"
PAYER = "GUIA-0001"
OUR_NUMBER = "NUMERO-DO-BANCO"


def o(*changes, sequence=1, lot=1, barcode=BARCODE, cents=3627, payer=PAYER):
    return record(
        (1, f"748{lot:04d}3{sequence:05d}O000"),
        (18, barcode),
        (62, "AGUAS DO SUL"),
        (92, "12122026"),
        (100, "09122026"),
        (108, f"{cents:015d}"),
        (123, payer),
        (231, "00"),
        *changes,
    )


def w(sequence=2, lot=1):
    return record((1, f"748{lot:04d}3{sequence:05d}W"))


def batch(*details, lot=1, service="22", form="11", version="012", total=3627, head=(), tail=()):
    return (
        record((1, f"748{lot:04d}1C{service}{form}{version}"), (18, ORIGIN), (223, "01"), *head),
        *details,
        record((1, f"748{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18), *tail),
    )


def test_sicredi_concession_return_reads_current_oz_profile_and_settles_in_production():
    returned = pagfor.parse_sicredi_concession_return(
        return_file(batch(o(), z(sequence=2))), production=True,
    )

    assert isinstance(returned, pagfor.SicrediConcessionReturn)
    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("089", 8, date(2026, 12, 11))
    group, = returned.batches
    assert (group.form, group.version, group.agreement_code, group.total_amount) == (
        "11", "012", "A042", Decimal("36.27"),
    )
    payment, = group.payments
    assert (payment.sequence, payment.movement, payment.barcode) == (1, "000", BARCODE)
    assert payment.concessionaire_name == "AGUAS DO SUL"
    assert (payment.due_date, payment.payment_date, payment.payment_amount) == (
        date(2026, 12, 12), date(2026, 12, 9), Decimal("36.27"),
    )
    assert (payment.payer_reference, payment.our_number, payment.raw_reserved) == (PAYER, "", " " * 68)
    assert (payment.occurrences, payment.raw_occurrences, payment.raw_z_occurrences) == (
        ("00",), "00" + " " * 8, "00" + " " * 8,
    )
    assert (payment.authentication.sequence, payment.authentication.code, payment.authentication.protocol) == (
        2, "A" * 64, "P" * 25,
    )
    assert payment.is_settled
    assert not pagfor.parse_sicredi_concession_return(return_file(batch(o(), z(sequence=2)))).batches[0].payments[0].is_settled


def test_sicredi_concession_return_keeps_o_without_z_for_manual_reconciliation():
    payment, = pagfor.parse_sicredi_concession_return(return_file(batch(o())), production=True).batches[0].payments

    assert payment.barcode == BARCODE
    assert payment.authentication is None
    assert not payment.is_settled


@pytest.mark.parametrize(("detail", "receipt", "options"), [
    (o((231, "03")), z(sequence=2), {}),
    (o((231, "  00      ")), z(sequence=2), {}),
    (o((123, " " * 20)), z(sequence=2), {}),
    (o((143, OUR_NUMBER)), z(sequence=2), {}),
    (o((163, "X")), z(sequence=2), {}),
    (o((100, "12122026")), z(sequence=2), {}),
    (o(cents=3628), z(sequence=2), {"total": 3628}),
    (o(barcode="8461" + BARCODE[4:]), z(sequence=2), {}),
    (o(barcode="85650000000362701810002000102000000457986596"), z(sequence=2), {}),
    (o(), z(sequence=2, filler="X"), {}),
    (o(), z(sequence=2, codes="  00      "), {}),
    (o(), z(sequence=2, protocol=" " + "P" * 24), {}),
    (o(), z(sequence=2), {"total": 1}),
    (o(), z(sequence=2), {"head": ((231, "  00      "),)}),
    (o(), z(sequence=2), {"tail": ((231, "        00"),)}),
], ids=[
    "o-occurrence", "o-shifted-occurrence", "empty-payer-reference", "bank-number", "o-reserved",
    "future-payment-date", "barcode-value", "invalid-barcode-dac", "fgts-barcode", "z-filler",
    "z-shifted-occurrence", "misaligned-protocol", "inconsistent-total", "header-shifted-occurrence",
    "trailer-shifted-occurrence",
])
def test_sicredi_concession_return_preserves_incomplete_confirmations_for_review(detail, receipt, options):
    payment, = pagfor.parse_sicredi_concession_return(
        return_file(batch(detail, receipt, **options)), production=True,
    ).batches[0].payments

    assert payment.payer_reference == detail[122:142].decode().rstrip(" ")
    assert not payment.is_settled


@pytest.mark.parametrize("data", [
    return_file(batch(o(), z(sequence=2)), version="082"),
    return_file(batch(o(), z(sequence=2)), version="042"),
    return_file(batch(o(), z(sequence=2), version="045")),
    return_file(batch(o(), z(sequence=2), service="20")),
    return_file(batch(o(), z(sequence=1))),
    return_file(batch(z(sequence=1), o(sequence=2))),
    return_file(batch(o(), z(sequence=2), z(sequence=3))),
    return_file(batch(o(), z(sequence=2), w(sequence=3))),
])
def test_sicredi_concession_return_rejects_wrong_profile_or_unlinked_complement(data):
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_concession_return(data)


@pytest.mark.parametrize("identity", ["barcode", "payer", "authentication", "protocol"])
def test_sicredi_concession_return_blocks_duplicate_settlement_identities(identity):
    barcode = BARCODE if identity == "barcode" else OTHER_BARCODE
    payer = PAYER if identity == "payer" else "GUIA-0002"
    authentication = "A" * 64 if identity == "authentication" else "B" * 64
    protocol = "P" * 25 if identity == "protocol" else "Q" * 25
    first = batch(o(), z(sequence=2))
    second = batch(
        o(lot=2, barcode=barcode, payer=payer),
        z(lot=2, sequence=2, authentication=authentication, protocol=protocol),
        lot=2,
    )

    returned = pagfor.parse_sicredi_concession_return(return_file(first, second), production=True)

    assert [payment.payer_reference for group in returned.batches for payment in group.payments] == [PAYER, payer]
    assert not any(payment.is_settled for group in returned.batches for payment in group.payments)


def test_sicredi_concession_return_does_not_treat_blank_bank_numbers_as_duplicates():
    first = batch(o(), z(sequence=2))
    second = batch(
        o(lot=2, barcode=OTHER_BARCODE, payer="GUIA-0002"),
        z(lot=2, sequence=2, authentication="B" * 64, protocol="Q" * 25),
        lot=2,
    )

    returned = pagfor.parse_sicredi_concession_return(return_file(first, second), production=True)

    assert all(payment.our_number == "" and payment.is_settled
               for group in returned.batches for payment in group.payments)
