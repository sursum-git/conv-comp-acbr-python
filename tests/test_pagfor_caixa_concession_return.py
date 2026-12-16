from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ACCOUNT = "0012340003000001335 "
ORIGIN = "201234567000189001234"
REFERENCE = "12345678901234567890"
BARCODE = "84690000000362700060002000102000000457986596"
MOD11_BARCODE = "83890000001234512340000000000000000000000001"
PROTOCOL = "0" * 5 + "1" * 20


def o(sequence=1, lot=1, **changes):
    fields = {
        1: f"104{lot:04d}3{sequence:05d}O000", 18: BARCODE, 62: "Águas do Sul",
        92: "18122026", 100: "15122026", 108: f"{3627:015d}", 123: REFERENCE, 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def z(sequence=2, lot=1, *, protocol=PROTOCOL, tax_auth="", reserved=""):
    return record((1, f"104{lot:04d}3{sequence:05d}Z"), (15, tax_auth), (79, protocol), (104, reserved))


def w(sequence=2, lot=1, *, complement="COMPLEMENTO FGTS"):
    return record((1, f"104{lot:04d}3{sequence:05d}W19"), (17, complement))


def w1(*fields, sequence=2, lot=1):
    return record(
        (1, f"104{lot:04d}3{sequence:05d}W19"), (177, "01"), (179, " " * 6),
        (185, "1 "), (187, "12345678000195"), (201, "1234567890123456"),
        (217, "123456789"), (226, "01"), (231, "00"), *fields,
    )


def batch(*details, lot=1, service="22", form="11", version="041", total=3627, codes="", commitment="010098"):
    return (
        record((1, f"104{lot:04d}1C{service}{form}{version}"), (18, ORIGIN + commitment + "07"), (53, ACCOUNT)),
        *details,
        record((1, f"104{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24), (231, codes)),
    )


def content(*batches, environment="P", version="080", direction="2", count=None, bank="CAIXA", density="01600",
            reserved="", filler=""):
    details = [row for group in batches for row in group]
    return b"\r\n".join([
        record((1, "10400000"), (9, filler), (18, ORIGIN + "07" + environment), (46, "0000"), (53, ACCOUNT), (73, "EMPRESA"),
               (103, bank), (143, direction + "16122026121500000022" + version + density), (172, reserved), (226, "000")),
        *details,
        record((1, "10499999"), (18, f"{len(batches):06d}{count or len(details) + 2:06d}000000")),
    ]) + b"\r\n"


@pytest.mark.parametrize("barcode,cents", [(BARCODE, 3627), (MOD11_BARCODE, 12345)])
def test_caixa_o_z_financial_return_preserves_offsets_and_settles(barcode, cents):
    payload = content(batch(o(p18=barcode, p108=f"{cents:015d}"), z(), total=cents))
    returned = pagfor.parse_caixa_concession_return(payload, production=True)
    assert (returned.file_version, returned.file_sequence, returned.environment) == ("080", 22, "P")
    assert returned.generated_on == date(2026, 12, 16)
    group, = returned.batches
    assert (group.agreement_code, group.form, group.total_amount) == ("001234010098", "11", Decimal(cents) / 100)
    payment, = group.payments
    assert isinstance(payment, pagfor.CaixaConcessionReturnPayment)
    assert (payment.movement, payment.barcode, payment.concessionaire_name) == ("000", barcode, "Águas do Sul")
    assert (payment.due_date, payment.payment_date) == (date(2026, 12, 18), date(2026, 12, 15))
    assert payment.payment_amount == Decimal(cents) / 100
    assert payment.payer_reference == REFERENCE and payment.our_number == ""
    assert (payment.sequence, payment.authentication.sequence, payment.authentication.protocol) == (1, 2, PROTOCOL)
    assert payment.raw_w_complements == ()
    assert payment.fgts_w1_complements == ()
    assert payment.is_settled
    assert not pagfor.parse_caixa_concession_return(payload).batches[0].payments[0].is_settled


@pytest.mark.parametrize("details, modifiers", [
    ((o(),), {}), ((o(p231="BD"),), {}), ((o(p15="900", p231="BF"),), {"total": 0}),
    ((o(p231="0001"), z()), {}), ((o(p231="03"), z()), {}), ((o(p231="0000"), z()), {}),
    ((o(p18="8461" + BARCODE[4:]), z()), {}), ((o(p108=f"{3628:015d}"), z()), {"total": 3628}),
    ((o(p92="32122026"), z()), {}), ((o(p100="17122026"), z()), {}), ((o(p123="0" * 20), z()), {}),
    ((o(p143="INVALIDO123456789012"), z()), {}), ((o(p217="12345678000189"), z()), {}),
    ((o(), z(protocol="0" * 25)), {}), ((o(), z(protocol="A" * 25)), {}),
    ((o(), z(tax_auth="1")), {}), ((o(), z(reserved="INVALIDO")), {}),
    ((o(), z()), {"total": 0}), ((o(), z()), {"codes": "HA"}),
])
def test_caixa_o_z_preserves_unconfirmed_items_without_settlement(details, modifiers):
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(*details, **modifiers)), production=True,
    ).batches[0].payments
    assert not payment.is_settled
    assert payment.barcode == details[0][17:61].decode()
    assert payment.our_number == details[0][142:162].decode().rstrip(" ")
    assert payment.raw_reserved == details[0][162:230].decode()


@pytest.mark.parametrize("first_ref,second_ref,protocol,settled", [
    (REFERENCE, REFERENCE, "2" * 25, False), ("21", "0021", "2" * 25, False),
    (REFERENCE, "20", PROTOCOL, False), (REFERENCE, "20", "2" * 25, True),
])
def test_caixa_o_z_checks_repeated_document_and_protocol_across_batches(first_ref, second_ref, protocol, settled):
    payload = content(batch(o(p123=first_ref), z()), batch(o(lot=2, p123=second_ref), z(lot=2, protocol=protocol), lot=2))
    result = pagfor.parse_caixa_concession_return(payload, production=True)
    assert all(group.payments[0].is_settled is settled for group in result.batches)


def test_caixa_o_z_needs_production_environment_in_header():
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(o(), z()), environment="T"), production=True,
    ).batches[0].payments
    assert not payment.is_settled


def test_caixa_fgts_o_w_z_preserves_repeated_w_complements_and_blocks_settlement():
    first_w, second_w = w(2), w(3, complement="SEGUNDO COMPLEMENTO")
    payload = content(batch(o(), first_w, second_w, z(4)))

    payment, = pagfor.parse_caixa_concession_return(payload, production=True).batches[0].payments

    assert payment.raw_w_complements == (first_w.decode("ascii"), second_w.decode("ascii"))
    assert payment.authentication.sequence == 4
    assert not payment.is_settled


def test_caixa_o_exposes_fgts_w1_alongside_raw_return_evidence():
    """Catches loss or normalization of Caixa-specific W1 return values."""
    detail = w1()
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(o(), detail, z(3))), production=True,
    ).batches[0].payments

    fgts, = payment.fgts_w1_complements
    assert (fgts.sequence, fgts.tax_identifier, fgts.revenue_code) == (2, "01", "")
    assert (fgts.contributor_type, fgts.contributor_id) == ("1 ", "12345678000195")
    assert (fgts.fgts_identifier, fgts.seal_number, fgts.seal_digit, fgts.occurrences) == (
        "1234567890123456", "123456789", "01", ("00",),
    )
    assert payment.raw_w_complements == (detail.decode("ascii"),)
    assert not payment.is_settled


def test_caixa_o_keeps_only_confirmed_fgts_w1s_structured_and_in_physical_order():
    """Catches false FGTS decoding while retaining CEI and unknown W evidence."""
    cei = w1((185, "4 "), (187, "123456789012  "), sequence=2)
    unknown_tax = w1((177, "02"), sequence=3)
    unknown_subtype = record((1, "1040001300004W11"), (177, "01"))
    cnpj = w1(sequence=5)
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(o(), cei, unknown_tax, unknown_subtype, cnpj, z(6))), production=True,
    ).batches[0].payments

    assert [(item.sequence, item.revenue_code, item.contributor_type, item.contributor_id)
            for item in payment.fgts_w1_complements] == [
        (2, "", "4 ", "123456789012"), (5, "", "1 ", "12345678000195"),
    ]
    assert payment.raw_w_complements == tuple(
        row.decode("ascii") for row in (cei, unknown_tax, unknown_subtype, cnpj)
    )
    assert payment.authentication.sequence == 6 and not payment.is_settled


def test_malformed_fgts_w1_does_not_discard_following_caixa_payment():
    """Catches aborting a batch when one W1 occurrence is malformed."""
    malformed = w1((231, "0 "), sequence=2)
    valid = w1(sequence=5)
    result = pagfor.parse_caixa_concession_return(
        content(batch(
            o(), malformed, z(3),
            o(sequence=4, p123="SEGUNDO".ljust(20)), valid, z(6), total=7254,
        )), production=True,
    )
    first, second = result.batches[0].payments

    assert first.raw_w_complements == (malformed.decode("ascii"),)
    assert first.fgts_w1_complements == () and not first.is_settled
    assert [item.sequence for item in second.fgts_w1_complements] == [5]
    assert not second.is_settled


@pytest.mark.parametrize("barcode,settled", [
    ("89650000000362701040002000102000000457986596", False),
    ("85650000000362701810002000102000000457986596", False),
    ("85640000000362701820002000102000000457986596", False),
    ("85630000000362701830002000102000000457986596", True),
    ("84650000000362701820002000102000000457986596", True),
])
def test_caixa_o_z_requires_a_confirmed_collection_profile(barcode, settled):
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(o(p18=barcode), z())), production=True,
    ).batches[0].payments
    assert payment.barcode == barcode and payment.authentication.protocol == PROTOCOL
    assert payment.is_settled is settled


@pytest.mark.parametrize("options", [
    {"bank": "BANCO DIFERENTE"}, {"density": "16000"}, {"reserved": "PIX"}, {"filler": "X"},
])
def test_caixa_o_z_requires_the_confirmed_header_to_settle(options):
    payment, = pagfor.parse_caixa_concession_return(
        content(batch(o(), z()), **options), production=True,
    ).batches[0].payments
    assert payment.payer_reference == REFERENCE and not payment.is_settled


@pytest.mark.parametrize("payload", [
    content(batch(o()), version="081"), content(batch(o(), version="040")),
    content(batch(o(), service="20")), content(batch(o(), form="13")), content(batch(o(), commitment="030098")),
    content(batch(o()), direction="1"), content(batch(o()), count=12),
    content(batch(z(1), o(2))), content(batch(o(), z(1))), content(batch(o(), z(), z(3))), content(batch()),
])
def test_caixa_o_z_rejects_other_profiles_and_invalid_envelopes(payload):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_concession_return(payload)
