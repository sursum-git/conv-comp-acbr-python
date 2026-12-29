from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_concession_return import ACCOUNT, ORIGIN, PROTOCOL, content, z


PAYER = "20" + ORIGIN[1:15] + "EMPRESA".ljust(40)
BENEFICIARY = "2012345678000195" + "LOJA DO SUL".ljust(40)


def barcode(bank="104", *, factor="1664", value=12345):
    digits = bank + "9" + factor + f"{value:010d}" + "1234567890123456789012345"
    weighted = sum(int(digit) * (index % 8 + 2) for index, digit in enumerate(reversed(digits)))
    check = 11 - weighted % 11
    return digits[:4] + str(1 if check > 9 else check) + digits[4:]


def j(sequence=1, lot=1, **changes):
    fields = {
        1: f"104{lot:04d}3{sequence:05d}J000", 18: barcode(), 62: "LOJA DO SUL",
        92: "18122026", 100: f"{12345:015d}" + "0" * 30, 145: "15122026",
        153: f"{12345:015d}" + "0" * 15, 183: "000028", 223: "09", 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def j52(sequence=2, lot=1, *, payer=PAYER, beneficiary=BENEFICIARY, guarantor="0" * 16, filler=""):
    return record((1, f"104{lot:04d}3{sequence:05d}J   52"), (20, payer),
                  (76, beneficiary), (132, guarantor), (188, filler))


def pix_j52(sequence=2, lot=1, *, payer=PAYER, beneficiary=BENEFICIARY,
            location="Pix.Example.com/api/cobv/Ab9", txid="Tx-ABC123"):
    return record((1, f"104{lot:04d}3{sequence:05d}J   52"), (20, payer),
                  (76, beneficiary), (132, location), (211, txid))


def batch(*details, lot=1, form="30", version="041", total=12345, codes="", commitment="010098", service="20"):
    return (
        record((1, f"104{lot:04d}1C{service}{form}{version}"), (18, ORIGIN + commitment + "07"), (53, ACCOUNT)),
        *details,
        record((1, f"104{lot:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24), (231, codes)),
    )


@pytest.mark.parametrize("bank,form", [("104", "30"), ("341", "31"), ("520", "31")])
def test_caixa_j52_z_offsets_and_financial_settlement(bank, form):
    payload = content(batch(j(p18=barcode(bank)), j52(), z(3), form=form))
    result = pagfor.parse_caixa_boleto_return(payload, production=True)
    group, = result.batches
    item, = group.payments
    assert isinstance(item, pagfor.CaixaBoletoReturnPayment)
    assert (result.file_version, result.file_sequence, result.environment) == ("080", 22, "P")
    assert (group.form, group.agreement_code, group.total_amount) == (form, "001234010098", Decimal("123.45"))
    assert item.payer_reference == "000028" and item.our_number == ""
    assert item.barcode == barcode(bank) and item.beneficiary_name == "LOJA DO SUL"
    assert (item.due_date, item.payment_date) == (date(2026, 12, 18), date(2026, 12, 15))
    assert item.payment_amount == item.title_amount == Decimal("123.45")
    assert (item.sequence, item.j52.sequence, item.authentication.sequence) == (1, 2, 3)
    assert item.j52.payer.registration_number == "001234567000189"
    assert item.j52.beneficiary.registration_number == "012345678000195"
    assert item.j52.guarantor is None and item.authentication.protocol == PROTOCOL and item.is_settled
    assert not pagfor.parse_caixa_boleto_return(payload).batches[0].payments[0].is_settled


@pytest.mark.parametrize("details,options", [
    ((j(),), {}), ((j(), j52()), {}), ((j(), z()), {}),
    ((j(p145="01010001", p231="BD"),), {}), ((j(p145="01010001"), j52(), z(3)), {}),
    ((j(p145="02010001"), j52(), z(3)), {}),
    ((j(p15="999", p231="BF"), j52()), {"total": 0}), ((j(p231="00ZJ"), j52(), z(3)), {}),
    ((j(p18=barcode(factor="1665")), j52(), z(3)), {}), ((j(p18=barcode(value=12346)), j52(), z(3)), {}),
    ((j(p18=barcode()[:4] + "0" + barcode()[5:]), j52(), z(3)), {}),
    ((j(), j52(), z(3)), {"form": "31"}), ((j(), j52(), z(3)), {"total": 12346}),
    ((j(p115=f"{100:015d}", p153=f"{12245:015d}"), j52(), z(3)), {"total": 12245}),
    ((j(p203="123456789"), j52(), z(3)), {}), ((j(p189="01234567800019"), j52(), z(3)), {}),
    ((j(p223="02"), j52(), z(3)), {}), ((j(p183="000000"), j52(), z(3)), {}),
    ((j(), j52(payer=BENEFICIARY), z(3)), {}), ((j(), j52(beneficiary=PAYER), z(3)), {}),
    ((j(), j52(guarantor="2" + "0" * 15 + "AVALISTA"), z(3)), {}),
    ((j(), j52(filler="X"), z(3)), {}), ((j(), j52(), z(3, reserved="X")), {}),
])
def test_caixa_j_preserves_unconfirmed_items(details, options):
    item, = pagfor.parse_caixa_boleto_return(
        content(batch(*details, **options)), production=True,
    ).batches[0].payments
    assert item.barcode == details[0][17:61].decode()
    assert item.our_number == details[0][202:211].decode().rstrip(" ")
    assert item.public_funds_document == details[0][188:202].decode().rstrip(" ")
    assert not item.is_settled
    if details[0][144:152] == b"01010001":
        assert item.payment_date is None and item.raw_payment_date == "01010001"


def test_caixa_j_preserves_valid_guarantor_and_original_factor_cycle():
    payload = content(batch(j(p18=barcode(factor="9999"), p92="21022025", p145="20022025"),
                            j52(guarantor=BENEFICIARY), z(3)))
    item, = pagfor.parse_caixa_boleto_return(payload, production=True).batches[0].payments
    assert item.j52.guarantor.name == "LOJA DO SUL" and item.is_settled


@pytest.mark.parametrize("company,payer,cedente,beneficiary,settled", [
    ("EMPRESA", "EMPRESA", "", " " * 30 + "LOJA", False),
    ("", " " * 30 + "EMPRESA", "LOJA DO SUL", "LOJA DO SUL", False),
    ("EMPRESA", "EMPRESA", " LOJA DO SUL", " LOJA DO SUL", False),
    (" EMPRESA", " EMPRESA", "LOJA DO SUL", "LOJA DO SUL", False),
    ("EMPRESA" * 4 + " S", "EMPRESA" * 4 + " SA", "LOJA DO SUL" * 2 + " COMERCI",
     "LOJA DO SUL" * 2 + " COMERCIAL", True),
])
def test_caixa_j_requires_significant_left_aligned_names(company, payer, cedente, beneficiary, settled):
    data = content(batch(j(p62=cedente), j52(payer=PAYER[:16] + payer, beneficiary=BENEFICIARY[:16] + beneficiary), z(3)))
    data = data[:72] + company.encode().ljust(30) + data[102:]
    item, = pagfor.parse_caixa_boleto_return(data, production=True).batches[0].payments

    assert item.beneficiary_name == cedente and item.j52.beneficiary.name == beneficiary
    assert item.j52.payer.name == payer and item.is_settled is settled


@pytest.mark.parametrize("reference,protocol,settled", [
    ("000028", "2" * 25, False), ("000029", PROTOCOL, False), ("000029", "2" * 25, True),
])
def test_caixa_j_checks_duplicate_documents_and_protocols_across_batches(reference, protocol, settled):
    payload = content(batch(j(), j52(), z(3)), batch(
        j(lot=2, p183=reference), j52(lot=2), z(3, lot=2, protocol=protocol), lot=2,
    ))
    result = pagfor.parse_caixa_boleto_return(payload, production=True)
    assert all(group.payments[0].is_settled is settled for group in result.batches)


@pytest.mark.parametrize("occurrence", ["00", "BD"])
def test_caixa_pix_qr_j52_preserves_offsets_and_occurrences_without_automatic_settlement(occurrence):
    payload = content(batch(j(p231=occurrence), pix_j52(), z(3), form="47"), reserved="PIX")
    item, = pagfor.parse_caixa_boleto_return(payload, production=True).batches[0].payments

    assert isinstance(item.pix_j52, pagfor.CaixaBoletoReturnPixJ52)
    assert item.j52 is None
    assert (item.sequence, item.pix_j52.sequence, item.authentication.sequence) == (1, 2, 3)
    assert item.pix_j52.payer.name == "EMPRESA"
    assert item.pix_j52.beneficiary.name == "LOJA DO SUL"
    assert item.pix_j52.pix_location == "Pix.Example.com/api/cobv/Ab9"
    assert item.pix_j52.pix_txid == "Tx-ABC123"
    assert item.occurrences == (occurrence,)
    assert not item.is_settled


@pytest.mark.parametrize("reader", [pagfor.parse_caixa_boleto_return, pagfor.parse_caixa_return])
def test_caixa_pix_qr_preserves_alphanumeric_parties_without_settlement(reader):
    payer = "2012ABC34501DE35" + "EMPRESA".ljust(40)
    beneficiary = "2012DEF34501AB35" + "LOJA DO SUL".ljust(40)
    rows = content(batch(j(), pix_j52(payer=payer, beneficiary=beneficiary), form="47"),
                   reserved="PIX").splitlines()
    for index in (0, 1):
        rows[index] = rows[index][:17] + b"212ABC34501DE35" + rows[index][32:]

    item, = reader(b"\r\n".join(rows) + b"\r\n", production=True).batches[0].payments

    assert item.pix_j52.payer.registration_number == "012ABC34501DE35"
    assert item.pix_j52.beneficiary.registration_number == "012DEF34501AB35"
    assert not item.is_settled


@pytest.mark.parametrize("occurrence", ["00", "BF"])
def test_caixa_pix_qr_cancellation_return_is_preserved_for_conference(occurrence):
    """J999 não implica baixa nem confirmação de exclusão na aplicação."""
    payload = content(batch(j(p15="999", p231=occurrence), pix_j52(), form="47", total=0), reserved="PIX")
    item, = pagfor.parse_caixa_boleto_return(payload, production=True).batches[0].payments
    assert item.movement == "999" and item.occurrences == (occurrence,)
    assert item.pix_j52.pix_location == "Pix.Example.com/api/cobv/Ab9"
    assert not item.is_settled


def test_caixa_pix_qr_j52_accepts_missing_z_without_automatic_settlement():
    payload = content(batch(j(), pix_j52(), form="47"), reserved="PIX")
    item, = pagfor.parse_caixa_boleto_return(payload, production=True).batches[0].payments

    assert item.authentication is None
    assert item.pix_j52 is not None
    assert not item.is_settled


@pytest.mark.parametrize("reserved", ["", "P1X"])
def test_caixa_pix_qr_requires_exact_file_header_marker(reserved):
    payload = content(batch(j(), pix_j52(), form="47"), reserved=reserved)

    with pytest.raises(ValueError):
        pagfor.parse_caixa_boleto_return(payload, production=True)


def test_caixa_pix_qr_requires_j52_complement():
    payload = content(batch(j(), form="47"), reserved="PIX")

    with pytest.raises(ValueError):
        pagfor.parse_caixa_boleto_return(payload, production=True)


@pytest.mark.parametrize("form", ["30", "31"])
def test_caixa_conventional_boleto_rejects_pix_file_header_marker(form):
    payload = content(batch(j(), j52(), form=form), reserved="PIX")

    with pytest.raises(ValueError):
        pagfor.parse_caixa_boleto_return(payload, production=True)


@pytest.mark.parametrize("payload", [
    content(batch(j(), form="47")), content(batch(j(), service="03")), content(batch(j(), version="040")),
    content(batch(j(), commitment="040098")), content(batch(j()), direction="1"),
    content(batch(j()), count=99), content(batch(j52(1), j(2))), content(batch(j(), j52(1))),
    content(batch(j(), z(), j52(3))), content(batch(j(), j52(), j52(3))),
    content(batch(j(), j52(), z(3), z(4))), content(batch(j(), record((1, "1040001300002J   53")))),
])
def test_caixa_j_rejects_incompatible_profiles_and_invalid_structure(payload):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_boleto_return(payload)
