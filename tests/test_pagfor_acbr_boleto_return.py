from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrBoletoReturn, AcbrBoletoReturnPixJ52,
    AcbrBoletoReturnParty,
    parse_cecred_boleto_return,
    parse_cresol_boleto_return,
    parse_hsbc_boleto_return,
    parse_safra_boleto_return,
    parse_unicred_boleto_return,
)
from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
BARCODE = "34191111111111111111111111111111111111111111"
PAYER = "2012345678000195" + "EMPRESA".ljust(40)
BENEFICIARY = "1012345678901234" + "LOJA".ljust(40)
GUARANTOR = "2012345678000195" + "AVALISTA".ljust(40)
PROFILES = (
    (parse_cecred_boleto_return, "085", "088", "30", "045"),
    (parse_cecred_boleto_return, "085", "088", "31", "045"),
    (parse_cresol_boleto_return, "133", "087", "30", "000"),
    (parse_cresol_boleto_return, "133", "087", "31", "040"),
    (parse_hsbc_boleto_return, "269", "020", "30", "020"),
    (parse_hsbc_boleto_return, "269", "020", "31", "020"),
    (parse_safra_boleto_return, "422", "103", "30", "000"),
    (parse_safra_boleto_return, "422", "103", "31", "000"),
    (parse_unicred_boleto_return, "136", "103", "30", "042"),
    (parse_unicred_boleto_return, "136", "103", "31", "042"),
)


def j(*changes, bank="085", lot=1, sequence=1, hsbc=False, codes="00"):
    fields = [
        (1, f"{bank}{lot:04d}3{sequence:05d}J000"),
        (18, BARCODE),
        (62, "BENEFICIARIO"),
        (92, "18122026"),
        (183, "REF-0001"),
        (231, codes),
    ]
    if hsbc:
        fields.extend([
            (102, f"{12345:013d}"), (117, f"{123:013d}"), (132, f"{45:013d}"),
            (145, "15122026"), (155, f"{12267:013d}"), (170, "0" * 13), (225, "N"),
        ])
    else:
        fields.extend([
            (100, f"{12345:015d}"), (115, f"{123:015d}"), (130, f"{45:015d}"),
            (145, "15122026"), (153, f"{12267:015d}"), (168, "0" * 15),
            (203, "NOSSO-0001"), (223, "09"),
        ])
    return record(*fields, *changes)


def j52(*changes, bank="085", lot=1, sequence=2, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}J 0152"),
        (20, PAYER), (76, BENEFICIARY), (132, GUARANTOR), (231, codes), *changes,
    )


def pix_j52(*changes, bank="085", lot=1, sequence=3, codes=None):
    fields = [
        (1, f"{bank}{lot:04d}3{sequence:05d}J 0152"),
        (20, PAYER), (76, BENEFICIARY), (132, "pix.exemplo.com/cobranca/123"), (211, "TXID-SAFRA-123"),
    ]
    if codes is not None:
        fields.append((231, codes))
    return record(*fields, *changes)


def j53(*changes, bank="085", lot=1, sequence=3, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}J 0053"),
        (20, PAYER), (76, BENEFICIARY), (231, codes), *changes,
    )


def raw(kind, *changes, bank="085", lot=1, sequence=2, codes="00"):
    if kind == "J99":
        marker = "J 0099"
        payload_position = 20
    else:
        marker = kind
        payload_position = 15
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}{marker}"),
        (payload_position, f"COMPLEMENTO {kind}"), (231, codes), *changes,
    )


def z(*changes, bank="085", lot=1, sequence=4, codes="00"):
    return record(
        (1, f"{bank}{lot:04d}3{sequence:05d}Z"),
        (15, "AUTENTICACAO-0001"), (79, "REFERENCIA-RETORNO"), (231, codes), *changes,
    )


def batch(*rows, bank="085", form="30", lot=1, total=12267, version="045", tail_count=None):
    count = len(rows) + 2 if tail_count is None else tail_count
    return [
        record((1, f"{bank}{lot:04d}1C20{form}{version}"), (18, ORIGIN)),
        *rows,
        record((1, f"{bank}{lot:04d}5"), (18, f"{count:06}{total:018}")),
    ]


def content(*batches, bank="085", version="088", file_type="2", terminal_ctrl_z=False, file_count=None):
    rows = [row for group in batches for row in group]
    count = len(rows) + 2 if file_count is None else file_count
    result = b"\r\n".join([
        record(
            (1, f"{bank}00000"), (18, ORIGIN), (103, "RETORNO BOLETOS"),
            (143, f"{file_type}11122026090000000001{version}01600"),
        ),
        *rows,
        record((1, f"{bank}99999"), (18, f"{len(batches):06}{count:06}" + "0" * 6)),
    ]) + b"\r\n"
    return result + (b"\x1a" if terminal_ctrl_z else b"")


@pytest.mark.parametrize(("parser", "bank", "file_version", "form", "batch_version"), PROFILES)
def test_reads_each_acbr_conventional_boleto_profile(parser, bank, file_version, form, batch_version):
    returned = parser(content(
        batch(j(bank=bank, hsbc=bank == "269"), bank=bank, form=form, version=batch_version),
        bank=bank, version=file_version,
    ))

    assert isinstance(returned, AcbrBoletoReturn)
    assert (returned.bank_code, returned.file_version, returned.file_sequence, returned.generated_on) == (
        bank, file_version, 1, date(2026, 12, 11),
    )
    group, = returned.batches
    assert (group.number, group.form, group.version, group.total_amount) == (1, form, batch_version, Decimal("122.67"))
    payment, = group.payments
    assert (payment.movement, payment.barcode, payment.beneficiary_name) == ("000", BARCODE, "BENEFICIARIO")
    assert (payment.due_date, payment.title_amount, payment.discount, payment.addition) == (
        date(2026, 12, 18), Decimal("123.45"), Decimal("1.23"), Decimal("0.45"),
    )
    assert (payment.payment_date, payment.payment_amount, payment.payer_reference) == (
        date(2026, 12, 15), Decimal("122.67"), "REF-0001",
    )
    assert payment.our_number == ("" if bank == "269" else "NOSSO-0001")
    assert payment.pix_j52s == ()
    assert not payment.is_settled


def test_reads_j52_j53_z_and_keeps_all_physical_complements_including_j99():
    returned = parse_cecred_boleto_return(content(
        batch(
            j(), j52(), j53(), raw("J99", sequence=4), raw("B", sequence=5), z(sequence=6), z(sequence=7),
            version="045",
        ), terminal_ctrl_z=True,
    ))

    payment, = returned.batches[0].payments
    j52_detail, = payment.j52s
    j53_detail, = payment.j53s
    authentication, *_ = payment.authentications
    assert (j52_detail.payer.name, j52_detail.beneficiary.name, j52_detail.guarantor.name) == (
        "EMPRESA", "LOJA", "AVALISTA",
    )
    assert isinstance(j52_detail.payer, AcbrBoletoReturnParty)
    assert (j53_detail.payer.name, j53_detail.aggregator.name) == ("EMPRESA", "LOJA")
    assert (authentication.code, authentication.reference) == ("AUTENTICACAO-0001", "REFERENCIA-RETORNO")
    assert [(item.kind, item.sequence) for item in payment.complements] == [
        ("J52", 2), ("J53", 3), ("J99", 4), ("B", 5), ("Z", 6), ("Z", 7),
    ]
    assert not payment.is_settled


def test_j99_exposes_overlapping_acbr_slices_without_settling_or_losing_raw_record():
    payload = "1234567890" + "DOCUMENTO-123456789012345" + "31022026" + "PROTOCOLO-ACBR"
    j99 = raw("J99", (20, payload), sequence=2)
    payment, = parse_cecred_boleto_return(content(batch(j(), j99))).batches[0].payments

    item, = payment.j99s
    row = j99.decode("ascii")
    assert (item.sequence, item.movement, item.authentication_slice) == (2, "00", "1234567890")
    assert item.document_slice == row[29:54]
    assert item.payment_date_slice == "31022026"  # Mesmo texto inválido não bloqueia a conferência.
    assert item.protocol_slice == row[38:108]
    assert item.protocol_slice.startswith(item.document_slice[9:] + item.payment_date_slice)
    assert item.raw_record == row
    assert payment.complements[0].kind == "J99"
    assert not payment.is_settled


def test_reads_safra_qr_pix_with_conventional_and_pix_j52_for_manual_conference():
    returned = parse_safra_boleto_return(content(
        batch(j(bank="422"), j52(bank="422"), pix_j52(bank="422"), bank="422", form="47", version="000"),
        bank="422", version="103",
    ))

    payment, = returned.batches[0].payments
    assert returned.batches[0].form == "47"
    assert len(payment.j52s) == 1
    assert isinstance(payment.pix_j52s[0], AcbrBoletoReturnPixJ52)
    pix = payment.pix_j52s[0]
    assert pix.sequence == 3 and pix.movement == "01"
    assert pix.payer.name == "EMPRESA" and pix.beneficiary.name == "LOJA"
    assert pix.pix_key == "pix.exemplo.com/cobranca/123" and pix.pix_txid == "TXID-SAFRA-123"
    assert not payment.is_settled


def test_safra_qr_pix_preserves_all_30_txid_positions_including_zeros_at_the_end():
    txid = "SAFRA-QR-PIX-TXID-000000000000"
    returned = parse_safra_boleto_return(content(
        batch(
            j(bank="422"), j52(bank="422"), pix_j52((211, txid), bank="422"),
            bank="422", form="47", version="000",
        ),
        bank="422", version="103",
    ))

    payment, = returned.batches[0].payments
    assert payment.pix_j52s[0].pix_txid == txid


def test_safra_pix_txid_tail_is_not_interpreted_as_occurrences():
    txid = "A" * 20 + "AB-CD12345"
    returned = parse_safra_boleto_return(content(
        batch(j(bank="422"), j52(bank="422"), pix_j52((211, txid), bank="422"),
              bank="422", form="47", version="000"), bank="422", version="103",
    ))
    payment, = returned.batches[0].payments
    assert payment.pix_j52s[0].pix_txid == txid
    assert payment.complements[1].occurrences == ()
    assert payment.complements[1].raw_occurrences == txid[-10:]
    assert not payment.is_settled


def test_safra_qr_pix_keeps_an_empty_optional_txid_and_rejects_missing_j52_pair():
    returned = parse_safra_boleto_return(content(
        batch(j(bank="422"), j52(bank="422"), pix_j52((211, " " * 30), bank="422"),
              bank="422", form="47", version="000"),
        bank="422", version="103",
    ))
    payment, = returned.batches[0].payments
    assert payment.pix_j52s[0].pix_txid == "" and not payment.is_settled

    with pytest.raises(ValueError, match="dois J52"):
        parse_safra_boleto_return(content(
            batch(j(bank="422"), j52(bank="422"), bank="422", form="47", version="000"),
            bank="422", version="103",
        ))


def test_j53_is_a_complement_not_a_spurious_second_title():
    returned = parse_unicred_boleto_return(content(
        batch(j(bank="136"), j53(bank="136", sequence=2), bank="136", version="042"),
        bank="136", version="103",
    ))

    payment, = returned.batches[0].payments
    assert len(payment.j53s) == 1
    assert len(returned.batches[0].payments) == 1
    assert not payment.is_settled


@pytest.mark.parametrize(("form", "version"), (("30", "040"), ("31", "000")))
def test_cresol_rejects_the_batch_version_of_the_other_boleto_form(form, version):
    with pytest.raises(ValueError):
        parse_cresol_boleto_return(content(
            batch(j(bank="133"), bank="133", form=form, version=version), bank="133", version="087",
        ))


@pytest.mark.parametrize("data", [
    b"",
    content(batch(j(), version="045"), bank="133", version="087"),
    content(batch(j(), version="045"), version="999"),
    content(batch(j(), version="040")),
    content(batch(j(), form="31", version="000")),
    content(batch(j(), form="47", version="045")),
    content(batch(j52(sequence=1), version="045")),
    content(batch(j(), raw("J99", sequence=3), version="045")),
    content(batch(j(), version="045", tail_count=99)),
    content(batch(j(), version="045"), file_count=99),
    content(batch(j(), version="045"), file_type="1"),
])
def test_rejects_wrong_profiles_or_invalid_physical_and_count_envelopes(data):
    with pytest.raises(ValueError):
        parse_cecred_boleto_return(data)
