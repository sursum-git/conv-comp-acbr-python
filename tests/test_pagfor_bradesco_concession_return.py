from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor._cnab240_fgts import _read_fgts_w1_complements, _read_fgts_w1_return
from pagfor_bb_return_fixtures import record
from test_pagfor_bradesco_account_return import ORIGIN, change, complement, z
from test_pagfor_bradesco_boleto_return import contents
from test_pagfor_caixa_concession_return import BARCODE, MOD11_BARCODE


def o(*fields, sequence=1):
    return complement("O", sequence, (15, "000"), (18, BARCODE), (62, "COMPANHIA DE AGUAS"),
                      (92, "1812202615122026"), (108, f"{3627:015d}"), (123, "EMPRESA" * 2 + "000001"),
                      (143, "BRADESCO" * 2 + "0001"), (231, "00"), *fields)


def w1(sequence=2, *fields):
    return complement(
        "W", sequence, (15, "19"), (177, "01"), (179, "0418  "), (185, "01"),
        (187, "12345678000195"), (201, "1234567890123456"), (217, "123456789"),
        (226, "01"), (231, "00"), *fields,
    )


def test_reads_fgts_w1_return_fields_from_official_offsets():
    """Catches a shifted W1 slice or loss of a documented FGTS return field."""
    item = _read_fgts_w1_return(w1().decode("latin-1"))

    assert item is not None
    assert (item.sequence, item.tax_identifier, item.revenue_code) == (2, "01", "0418")
    assert (item.contributor_type, item.contributor_id) == ("01", "12345678000195")
    assert (item.fgts_identifier, item.seal_number, item.seal_digit) == (
        "1234567890123456", "123456789", "01",
    )
    assert item.occurrences == ("00",)


@pytest.mark.parametrize("position,value", [
    (15, "29"), (16, "1"), (177, "02"), (177, "  "),
])
def test_recognizes_only_w19_with_fgts_tax_identifier(position, value):
    """Catches a decoder that assigns FGTS semantics to another W complement."""
    assert _read_fgts_w1_return(change(w1(), position, value).decode("latin-1")) is None


@pytest.mark.parametrize("position,value", [
    (179, "      "), (185, "XX"), (187, " " * 14), (217, " " * 9), (226, "  "),
])
def test_preserves_w19_return_with_nonconclusive_business_fields(position, value):
    """Catches rejection of a structurally valid W1 that must remain reconcilable."""
    assert _read_fgts_w1_return(change(w1(), position, value).decode("latin-1")) is not None


def test_w1_projection_skips_only_malformed_occurrences_in_physical_order():
    """Catches a malformed W1 preventing a later valid W1 from being read."""
    malformed = change(w1(2), 231, "0 ").decode("latin-1")
    valid = w1(3).decode("latin-1")

    assert [item.sequence for item in _read_fgts_w1_complements((malformed, valid))] == [3]


def batch(*details, number=1, total=3627, form="11", version="012", head=(), tail=()):
    return (record((1, f"237{number:04d}1C22{form}{version}"), (18, ORIGIN), (223, "01"), *head),
            *(change(row, 4, f"{number:04d}") for row in details),
            record((1, f"237{number:04d}5"), (18, f"{len(details)+2:06d}{total:018d}" + "0" * 18 + "000014"), *tail))


def read(*details, **options):
    return pagfor.parse_bradesco_concession_return(contents(batch(*details, **options)), production=True).batches[0].payments[0]


@pytest.mark.parametrize("barcode,cents", [(BARCODE, 3627), (MOD11_BARCODE, 12345),
                                          ("86690000000362700001234444444444444444444444", 3627)])
def test_reads_ordinary_collection_with_receipt(barcode, cents):
    item = read(o((18, barcode), (108, f"{cents:015d}")), z(), total=cents)
    assert item.is_settled and item.barcode == barcode
    assert (item.payer_reference, item.our_number) == ("EMPRESAEMPRESA000001", "BRADESCOBRADESCO0001")
    assert (item.concessionaire_name, item.due_date, item.payment_date) == ("COMPANHIA DE AGUAS", date(2026,12,18), date(2026,12,15))
    assert item.payment_amount == Decimal(cents) / 100
    assert item.authentication.code == z()[14:78].decode().rstrip() and item.authentication.protocol == z()[78:103].decode().rstrip()
    assert not pagfor.parse_bradesco_concession_return(contents(batch(o(),z()))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("barcode", [
    "85650000000362701810002000102000000457986596", "85640000000362701820002000102000000457986596",
    "89650000000362701040002000102000000457986596", "84660000000362700001234512345123451234512345",
    BARCODE[:2] + "7" + BARCODE[3:],
    BARCODE[:3] + "0" + BARCODE[4:], "0" * 44,
])
def test_nonstandard_receipts_and_invalid_barcodes(barcode):
    item = read(o((18, barcode)), z())
    assert not item.is_settled and item.barcode == barcode


@pytest.mark.parametrize("barcode,settled", [
    ("84690000000362712340000000000000000000000000", False),
    ("86670000000362700001234000000000000000000000", False),
    ("84670000000362712340000000000000000000000001", True),
    ("86650000000362700001234000000000000000000001", True),
])
def test_collection_identity_requires_nonzero_free_field(barcode, settled):
    item = read(o((18, barcode)), z())
    assert item.barcode == barcode and item.payment_amount == Decimal("36.27")
    assert item.is_settled is settled


@pytest.mark.parametrize("fields", [
    ((15, "999"),), ((231, "BD"),), ((231, "00AJ"),), ((62, " "*30),), ((62, " AGUAS".ljust(30)),),
    ((92, "01010001"),), ((100, "17122026"),), ((108, f"{1800:015d}"),), ((123, " "*20),),
    ((143, "0"*20),), ((163, "X"),),
])
def test_preserves_nonconclusive_payments(fields):
    item = read(o(*fields), z())
    assert item.sequence == 1 and not item.is_settled


@pytest.mark.parametrize("fields", [((15," RECIBO".ljust(64)),), ((79,"0"*25),), ((104,"X"),), ((231,"BD"),)])
def test_irregular_receipts_stay_manual(fields):
    assert not read(o(), complement("Z", 2, (15, "RECIBO"), (79, "PROTOCOLO"), *fields)).is_settled


def test_exposes_obb_fields_and_special_complements():
    proof = complement("Z", 5, (15, "RECIBO"), (79, "PROTOCOLO"), (153,"REFERENCIA"), (193,"PRODUTO"), (216,"DOCUMENTO"))
    item = read(o(), complement("W",2,(15,"11"),(17,"DADOS")), complement("W",3,(15,"21")),
                complement("5",4), proof, complement("B",6))
    assert not item.is_settled and len(item.raw_w_complements) == 2
    assert item.raw_w_complements[0][16:21] == "DADOS" and item.raw_b_complement[13] == "B"
    assert item.debit_list is not None
    assert (item.authentication.obb_reference, item.authentication.obb_description, item.authentication.obb_document) == (
        "REFERENCIA", "PRODUTO", "DOCUMENTO")
    assert not read(o(), change(z(), 153, "OBB")).is_settled
    assert not read(o()).is_settled and not read(o(), complement("W",2,(15,"11")), z(3)).is_settled


@pytest.mark.parametrize("first,second", [("0", "0"), ("0", "1"), ("2", "3")])
def test_preserves_w_subsequences_without_settlement(first, second):
    fields = [complement("W", 2, (15, first)), complement("W", 3, (15, second))]
    item = read(o(), *fields, z(4))
    assert item.raw_w_complements == tuple(row.decode("latin-1") for row in fields)
    assert item.authentication.sequence == 4 and not item.is_settled


def test_exposes_fgts_w1_alongside_raw_return_evidence():
    """Catches dropping the structured W1 or the raw audit record during integration."""
    detail = w1()
    item = read(o(), detail, z(3))

    fgts, = item.fgts_w1_complements
    assert (fgts.sequence, fgts.revenue_code, fgts.fgts_identifier) == (2, "0418", "1234567890123456")
    assert item.raw_w_complements == (detail.decode("latin-1"),)
    assert not item.is_settled


def test_keeps_only_confirmed_fgts_w1s_in_structured_return_data():
    """Catches treating another W subtype as if it were a confirmed FGTS W1."""
    known_first, unknown, known_second = w1(2), complement("W", 3, (15, "11")), w1(4)
    item = read(o(), known_first, unknown, known_second, z(5))

    assert tuple(item.sequence for item in item.fgts_w1_complements) == (2, 4)
    assert item.raw_w_complements == tuple(row.decode("latin-1") for row in (known_first, unknown, known_second))
    assert item.authentication.sequence == 5 and not item.is_settled


def test_malformed_fgts_w1_does_not_discard_following_bradesco_payment():
    """Catches aborting a batch when one W1 occurrence is malformed."""
    malformed = change(w1(2), 231, "0 ")
    valid = w1(5)
    result = pagfor.parse_bradesco_concession_return(
        contents(batch(
            o(), malformed, z(3),
            o((123, "SEGUNDO".ljust(20)), sequence=4), valid, z(6), total=7254,
        )), production=True,
    )
    first, second = result.batches[0].payments

    assert first.raw_w_complements == (malformed.decode("latin-1"),)
    assert first.fgts_w1_complements == () and not first.is_settled
    assert [item.sequence for item in second.fgts_w1_complements] == [5]
    assert not second.is_settled


@pytest.mark.parametrize("tag", ["barcode","bank","auth","protocol"])
def test_detects_duplicate_settlements_across_lots(tag):
    first = batch(o((143, "BANCO".ljust(20))), complement("Z",2,(15,"RECIBO"),(79,"PROTOCOLO")))
    second_barcode = BARCODE if tag == "barcode" else "84650000000362701820002000102000000457986596"
    second = batch(o((18,second_barcode),(123,"OUTRO".ljust(20)),
                     (143,(" BANCO" if tag == "bank" else "OUTRO").ljust(20))),
                   complement("Z",2,(15," RECIBO" if tag=="auth" else "OUTRO"),
                              (79," PROTOCOLO" if tag=="protocol" else "OUTRO")), number=2)
    groups = pagfor.parse_bradesco_concession_return(contents(first,second),production=True).batches
    assert all(not group.payments[0].is_settled for group in groups)


@pytest.mark.parametrize("options", [{"total":3628}, {"head":((223,"02"),)}, {"tail":((60,"000000"),)},
                                      {"tail":((231,"BD"),)}, {"head":((73,"OUTRA"),)}])
def test_batch_controls(options):
    assert not read(o(),z(),**options).is_settled


@pytest.mark.parametrize("payload", [
    contents(), contents(batch()), contents(batch(o(),z(),version="040")), contents(batch(o(),z(),form="16")),
    contents(batch(z(1))), contents(batch(o(),z(3))), contents(batch(o(),z(),z(3))),
    contents(batch(o(),complement("W",3,(15,"0")))), contents(batch(o(),complement("A",2))),
    contents(batch(o(),z()),direction="1"), contents(batch(o(),z()),count=99),
])
def test_rejects_invalid_structure(payload):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_concession_return(payload)
