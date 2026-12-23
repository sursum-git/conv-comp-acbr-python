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


def b(sequence=2, lot=1, document="100001234567890", due="00000000", ispb=None):
    fields = [(1, f"748{lot:04d}3{sequence:05d}B"), (18, document), (128, due + "0" * 75), (226, "0")]
    if ispb is not None:
        fields.append((233, ispb))
    return record(*fields)


def pix_a(sequence=1, lot=1, *, banking=False):
    destination = "3410432150000000001238X" if banking else "0" * 8 + " " + "0" * 13 + " "
    return record(
        (1, f"748{lot:04d}3{sequence:05d}A000009" + destination),
        (44, "FAVORECIDA12345678901234567890"),
        (74, "PIX-CLIENTE-1234567"),
        (94, "10122026BRL" + "0" * 15 + f"{12345:015d}"),
        (135, "PIX-BANCO-1234567890"),
        (155, "10122026" + f"{12345:015d}"),
        (230, "000"),
    )


def pix_b(code, sequence=2, lot=1):
    registration = "100001234567890"
    fields = [(1, f"748{lot:04d}3{sequence:05d}B{code} "), (18, registration)]
    if code == "05":
        fields.extend(((33, "TXID-PIX-RETORNO".ljust(30)), (63, " " * 5),
                       (68, "000012345678900123456701"), (92, " " * 149)))
    else:
        key = {
            "01": "+5511991234567",
            "02": "contato@exemplo.com.br",
            "03": "",
            "04": "6abcbde0-1234-5678-90ab-112233445566",
        }[code]
        fields.extend(((33, "TXID-PIX-RETORNO".ljust(30)), (63, "mensagem".ljust(65)),
                       (128, key.ljust(99))))
    return record(*fields)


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


@pytest.mark.parametrize("form,detail,complement", [
    ("01", a(), b()),
    ("41", a(p18="018001", p220="00005"), b()),
    ("41", a(p18="018001", p220="00101"), b()),
    ("41", a(p18="888001", p220="00010"), b(ispb="01234567")),
])
def test_sicredi_account_return_reads_layout_and_settles_only_in_production(form, detail, complement):
    content = return_file(batch(detail, complement, z(), form=form))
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


@pytest.mark.parametrize("detail,complement", [
    (a(p18="888001", p220="00010"), b()),
    (a(p18="888001", p220="00010"), b(ispb="00000000")),
    (a(p18="018001", p220="00010"), b(ispb="01234567")),
])
def test_sicredi_ted_ispb_return_with_incoherent_a_or_b_remains_for_review(detail, complement):
    content = return_file(batch(detail, complement, z(), form="41"))

    returned = pagfor.parse_sicredi_account_return(content, production=True)

    payment, = returned.batches[0].payments
    assert payment.is_settled is False
def test_sicredi_account_return_reads_current_order_payment():
    """Catches the account-return parser rejecting the current C/20/10/045 OP envelope."""
    content = return_file(batch(a(p21="341"), b(), z(), form="10"))

    returned = pagfor.parse_sicredi_account_return(content, production=True)

    group, = returned.batches
    payment, = group.payments
    assert (group.form, group.version, payment.beneficiary_bank) == ("10", "045", "341")
    assert payment.ted_purpose == " " * 5
    assert payment.is_settled


@pytest.mark.parametrize("code", ["01", "02", "03", "04", "05"])
def test_sicredi_current_pix_return_reads_b01_to_b05_and_settles_when_confirmed(code):
    content = return_file(batch(pix_a(banking=code == "05"), pix_b(code), z(), form="45"))

    returned = pagfor.parse_sicredi_account_return(content, production=True)

    group, = returned.batches
    payment, = group.payments
    assert (group.form, group.version, payment.clearing_house, payment.beneficiary_bank) == ("45", "045", "009", "000" if code != "05" else "341")
    assert isinstance(payment.pix, pagfor.SicrediPixReturn)
    assert payment.pix is not None
    assert (payment.pix.initiation, payment.pix.txid) == (code, "TXID-PIX-RETORNO")
    assert payment.pix.key == ({"01": "+5511991234567", "02": "contato@exemplo.com.br", "03": "01234567890", "04": "6abcbde0-1234-5678-90ab-112233445566", "05": None}[code])
    assert (payment.pix.ispb, payment.pix.account_type) == (("01234567", "01") if code == "05" else (None, None))
    assert payment.is_settled


@pytest.mark.parametrize("code,position,value", [
    ("01", 128, "chave invalida".ljust(99)),
    ("03", 128, "CPF-NAO-PERMITIDO".ljust(99)),
    ("05", 90, "04"),
])
def test_sicredi_current_pix_return_preserves_invalid_b_without_settlement(code, position, value):
    malformed_b = pix_b(code)
    encoded = value.encode("ascii")
    malformed_b = malformed_b[:position - 1] + encoded + malformed_b[position - 1 + len(encoded):]
    content = return_file(batch(pix_a(banking=code == "05"), malformed_b, z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is None
    assert payment.raw_b_complement == malformed_b[14:].decode("ascii")
    assert not payment.is_settled


def test_sicredi_current_pix_b05_preserves_optional_zero_txid():
    b05 = pix_b("05")
    b05 = b05[:32] + b"0".ljust(30) + b05[62:]
    content = return_file(batch(pix_a(banking=True), b05, z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is not None
    assert payment.pix.txid == "0"
    assert payment.is_settled


@pytest.mark.parametrize("code", ["01", "02", "04"])
def test_sicredi_current_pix_key_return_preserves_informed_a_destination_without_settlement(code):
    detail = pix_a()
    detail = detail[:20] + b"3410432150000000001238X" + detail[43:]
    content = return_file(batch(detail, pix_b(code), z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is not None
    assert payment.beneficiary_bank == "341"
    assert not payment.is_settled


def test_sicredi_current_pix_b05_accepts_free_field_without_settlement():
    b05 = pix_b("05")
    b05 = b05[:62] + b"LIVRE" + b05[67:]
    content = return_file(batch(pix_a(banking=True), b05, z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is not None
    assert payment.raw_b_complement == b05[14:].decode("ascii")
    assert not payment.is_settled


def test_sicredi_current_pix_b05_with_zero_destination_never_settles():
    detail = pix_a(banking=True)
    detail = detail[:20] + b"00000000 0000000000000 " + detail[43:]
    content = return_file(batch(detail, pix_b("05"), z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is not None
    assert not payment.is_settled


def test_sicredi_current_pix_uppercase_email_is_not_a_validated_return_key():
    b02 = pix_b("02")
    b02 = b02[:127] + b"CONTATO@EXEMPLO.COM.BR".ljust(99) + b02[226:]
    content = return_file(batch(pix_a(), b02, z(), form="45"))

    payment, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments

    assert payment.pix is None
    assert not payment.is_settled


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
    return_file(batch(a()), direction="1"),
    return_file(batch(a()), count=11), return_file(batch(b(1), a(2))),
    return_file(batch(a(), b(1))), return_file(batch(a(), z(2), b(3))),
    return_file(batch(a(), b(), z(), z(4))), return_file(batch()),
])
def test_sicredi_return_rejects_unsupported_envelopes_and_unlinked_complements(content):
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_account_return(content)
