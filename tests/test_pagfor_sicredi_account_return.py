from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195A042" + " " * 16 + "01234 0000000005476 Empresa"


def a(sequence=1, lot=1, **changes):
    fields = {
        1: f"748{lot:04d}3{sequence:05d}A00000074804321 0000000001238 ",
        44: "FAVORECIDA12345678901234567890",
        74: "CLIENTE1234567890ABC",
        94: "10122026BRL" + "0" * 15 + f"{12345:015d}",
        135: "BANCO1234567890ABCDE",
        155: "10122026" + f"{12345:015d}",
        230: "000",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def b(sequence=2, lot=1, document="100001234567890", due="00000000"):
    return record((1, f"748{lot:04d}3{sequence:05d}B"), (18, document), (128, due + "0" * 75), (226, "0"))


def z(sequence=3, lot=1, *, codes="00", filler="", protocol="P" * 25, authentication="A" * 64):
    return record((1, f"748{lot:04d}3{sequence:05d}Z"), (15, authentication), (79, protocol),
                  (104, filler), (231, codes))


def batch(*details, lot=1, form="01", version="045", total=12345, codes="", origin=ORIGIN, trailer_filler=""):
    return (
        record((1, f"748{lot:04d}1C20{form}{version}"), (18, origin)),
        *details,
        record((1, f"748{lot:04d}5"), (9, trailer_filler),
               (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 18), (231, codes)),
    )


def return_file(*batches, version="089", direction="2", count=None, bank="SICREDI", density="00000", bank_reserved=""):
    rows = [row for group in batches for row in group]
    header = record((1, "74800000"), (18, ORIGIN), (103, bank),
                    (143, direction + "11122026" + " " * 6 + "000008" + version + density), (172, bank_reserved))
    trailer = record((1, "74899999"), (18, f"{len(batches):06d}{count or len(rows) + 2:06d}000000"))
    return b"\r\n".join([header, *rows, trailer]) + b"\r\n"


@pytest.mark.parametrize("form,detail", [
    ("01", a()), ("41", a(p18="018001", p220="00005")), ("41", a(p18="018001", p220="00101")),
])
def test_sicredi_account_return_reads_layout_and_settles_only_in_production(form, detail):
    content = return_file(batch(detail, b(), z(), form=form))
    returned = pagfor.parse_sicredi_account_return(content, production=True)
    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("089", 8, date(2026, 12, 11))
    group, = returned.batches
    assert (group.form, group.version, group.agreement_code, group.total_amount) == (form, "045", "A042", Decimal("123.45"))
    payment, = group.payments
    assert isinstance(payment, pagfor.SicrediAccountReturnPayment)
    assert payment.beneficiary_name == "FAVORECIDA12345678901234567890"
    assert (payment.payer_reference, payment.our_number) == ("CLIENTE1234567890ABC", "BANCO1234567890ABCDE")
    assert payment.scheduled_amount == payment.effective_amount == Decimal("123.45")
    assert payment.scheduled_date == payment.effective_date == date(2026, 12, 10)
    assert (payment.beneficiary_document_type, payment.beneficiary_document) == ("1", "00001234567890")
    assert (payment.sequence, payment.authentication.sequence) == (1, 3)
    assert (payment.authentication.code, payment.authentication.protocol) == ("A" * 64, "P" * 25)
    assert payment.is_settled
    assert not pagfor.parse_sicredi_account_return(content).batches[0].payments[0].is_settled


def test_sicredi_account_return_reads_current_order_payment():
    """Catches the account-return parser rejecting the current C/20/10/045 OP envelope."""
    content = return_file(batch(a(p21="341"), b(), z(), form="10"))

    returned = pagfor.parse_sicredi_account_return(content, production=True)

    group, = returned.batches
    payment, = group.payments
    assert (group.form, group.version, payment.beneficiary_bank) == ("10", "045", "341")
    assert payment.ted_purpose == " " * 5
    assert payment.is_settled


def test_sicredi_order_payment_return_preserves_invalid_chamber_without_settlement():
    """Catches form 10 being treated as a TED or settling when its OP chamber is wrong."""
    content = return_file(batch(a(p18="018341"), b(), z(), form="10"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.clearing_house == "018"
    assert not payment.is_settled


def test_sicredi_order_payment_return_above_limit_never_settles():
    """Catches an OP above R$ 10 mil being automatically settled from a structurally valid return."""
    cents = 1_000_001
    content = return_file(batch(
        a(p21="341", p120=f"{cents:015d}", p163=f"{cents:015d}"), b(), z(), form="10", total=cents,
    ))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.scheduled_amount == Decimal("10000.01")
    assert not payment.is_settled


@pytest.mark.parametrize("details, options", [
    ((a(p231="BD"), b()), {}), ((a(p15="999", p231="BF"), b()), {}),
    ((a(p231="0001"), b(), z()), {}), ((a(p231="03"), b(), z()), {}),
    ((a(),), {}), ((a(), z(2)), {}), ((a(), b()), {}),
    ((a(), b(document="200000000000000"), z()), {}), ((a(), b(), z(codes="BF")), {}),
    ((a(), b(due="32122026"), z()), {}), ((a(), b(), z(codes="0000")), {}),
    ((a(), b(), z(filler="X")), {}), ((a(p42=" "), b(), z()), {}),
    ((a(p155="12122026"), b(), z()), {}), ((a(p163="0" * 15), b(), z()), {}),
    ((a(p135=" " * 20), b(), z()), {}), ((a(), b(), z()), {"total": 12346}),
    ((a(), b(), z()), {"codes": "AE"}), ((a(), b(), z()), {"origin": ORIGIN.replace("A042", "C042")}),
    ((a(p18="888001", p220="00005"), b(), z()), {"form": "41"}),
])
def test_sicredi_return_preserves_unconfirmed_entries_without_settlement(details, options):
    payment, = pagfor.parse_sicredi_account_return(return_file(batch(*details, **options)), production=True).batches[0].payments
    assert not payment.is_settled
    assert payment.payer_reference == "CLIENTE1234567890ABC"


@pytest.mark.parametrize("options", [
    {"bank": "BANCO DIFERENTE"}, {"density": "1234X"}, {"density": " " * 5}, {"bank_reserved": "PIX"},
])
def test_sicredi_return_preserves_payment_if_file_header_is_inconsistent(options):
    payment, = pagfor.parse_sicredi_account_return(
        return_file(batch(a(), b(), z()), **options), production=True,
    ).batches[0].payments
    assert payment.our_number == "BANCO1234567890ABCDE" and not payment.is_settled


def test_sicredi_return_requires_blank_batch_trailer_filler_for_settlement():
    payment, = pagfor.parse_sicredi_account_return(
        return_file(batch(a(), b(), z(), trailer_filler="X")), production=True,
    ).batches[0].payments
    assert payment.our_number == "BANCO1234567890ABCDE" and not payment.is_settled


def test_sicredi_return_preserves_misaligned_payer_reference_for_review():
    payment, = pagfor.parse_sicredi_account_return(
        return_file(batch(a(p74=" REF"), b(), z())), production=True,
    ).batches[0].payments
    assert payment.payer_reference == " REF" and not payment.is_settled


@pytest.mark.parametrize("bank_number,protocol,authentication,settled", [
    ("BANCO1234567890ABCDE", "OUTRO PROTOCOLO", "OUTRO CODIGO", False),
    ("OUTRO NUMERO", "P" * 25, "OUTRO CODIGO", False),
    ("OUTRO NUMERO", "OUTRO PROTOCOLO", "A" * 64, False),
    ("OUTRO NUMERO", "OUTRO PROTOCOLO", "OUTRO CODIGO", True),
])
def test_sicredi_return_checks_duplicate_settlement_identity_across_batches(bank_number, protocol, authentication, settled):
    first = batch(a(), b(), z())
    second = batch(a(lot=2, p74="OUTRO DOC", p135=bank_number), b(lot=2),
                   z(lot=2, protocol=protocol, authentication=authentication), lot=2)
    result = pagfor.parse_sicredi_account_return(return_file(first, second), production=True)
    assert [group.payments[0].payer_reference for group in result.batches] == ["CLIENTE1234567890ABC", "OUTRO DOC"]
    assert all(group.payments[0].is_settled is settled for group in result.batches)


@pytest.mark.parametrize("content", [
    return_file(batch(a()), version="082"), return_file(batch(a(), version="042")),
    return_file(batch(a(), form="45")), return_file(batch(a()), direction="1"),
    return_file(batch(a()), count=11), return_file(batch(b(1), a(2))),
    return_file(batch(a(), b(1))), return_file(batch(a(), z(2), b(3))),
    return_file(batch(a(), b(), z(), z(4))), return_file(batch()),
])
def test_sicredi_return_rejects_unsupported_envelopes_and_unlinked_complements(content):
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_account_return(content)
