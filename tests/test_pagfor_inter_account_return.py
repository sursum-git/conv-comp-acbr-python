from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


OWNER = "2AB123456000195" + " " * 20 + "0000190001234567897 EMPRESA INTER"


def a(lot=1, seq=1, reference="NF123", **extra):
    fields = {1: f"077{lot:04d}3{seq:05d}A0000000770000190009876543217 ", 44: "FORNECEDOR",
              74: reference, 94: "10122026BRL" + "0" * 15 + f"{12345:015}", 155: "10122026" + f"{12345:015}",
              200: "01", 220: "00005", 231: "00"}
    fields.update((int(k[1:]), v) for k, v in extra.items())
    return record(*fields.items())


def b(lot=1, seq=2, **extra):
    fields = {1: f"077{lot:04d}3{seq:05d}B", 18: "100012345678901", 233: "00000000"}
    fields.update((int(k[1:]), v) for k, v in extra.items())
    return record(*fields.items())


def batch(*details, lot=1, form="01", total=12345, code="", tail="", version="046"):
    return [record((1, f"077{lot:04d}1C20{form}{version}"), (18, OWNER), (231, code)), *details,
            record((1, f"077{lot:04d}5"), (18, f"{len(details)+2:06}{total:018}" + "0"*18), (231, tail))]


def content(*groups):
    rows = [r for group in groups for r in group]
    return b"\r\n".join([record((1, "07700000"), (18, OWNER), (103, "BANCO INTER"),
                                 (143, "21112202616300000000110701600")), *rows,
                         record((1, "07799999"), (18, f"{len(groups):06}{len(rows)+2:06}"))])


def read(data):
    return pagfor.parse_inter_account_return(data, production=True)


def test_credit_with_real_date_amount_and_b_identity():
    data = content(batch(a(), b()))
    result = read(data)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("107", 1, date(2026, 12, 11))
    group, = result.batches
    item, = group.payments
    assert (group.company_tax_id, group.total_amount) == ("AB123456000195", Decimal("123.45"))
    assert (item.sequence, item.payer_reference, item.our_number) == (1, "NF123", "")
    assert item.scheduled_date == item.effective_date == date(2026, 12, 10)
    assert item.scheduled_amount == item.effective_amount == Decimal("123.45")
    assert (item.beneficiary_document, item.beneficiary_bank, item.beneficiary_name) == ("00012345678901", "077", "FORNECEDOR")
    assert item.occurrences == ("00",) and item.is_settled
    assert not pagfor.parse_inter_account_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("primary,details,opts", [
    (a(p231="BD"), b(), {}), (a(p231="02"), b(), {}), (a(p231="00HA"), b(), {}),
    (a(p15="999"), b(), {}), (a(reference=""), b(), {}), (a(reference=" NF"), b(), {}),
    (a(p135="UNEXPECTED"), b(), {}), (a(p178="OUTRAINFO"), b(), {}), (a(p155="12122026"), b(), {}),
    (a(p163=f"{123:015}"), b(), {}), (a(p200="99"), b(), {}), (a(p220="99999"), b(), {}),
    (a(p21="341"), b(), {}), (a(p29="X"), b(), {}), (a(p42="X"), b(), {}),
    (a(), b(p18="2"+"0"*14), {}), (a(), b(p128="X"), {}), (a(), b(p15="02"), {}),
    (a(), b(), {"total": 12346}), (a(), b(), {"tail":"HA"}), (a(), b(), {"code":"BD"}),
    (a(), b(), {"form":"03"}),
])
def test_unconfirmed_details_remain_for_review(primary, details, opts):
    assert not read(content(batch(primary, details, **opts))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("ispb,reference,settled", [
    ("00416968", "NF123", True),
    ("00000000", "NF123", True),
    ("60746948", "NF123", False),
    ("00416968", "NF-123", False),
])
def test_internal_account_ispb_and_reference(ispb, reference, settled):
    item, = read(content(batch(a(reference=reference), b(p233=ispb)))).batches[0].payments
    assert item.ispb == ispb and item.payer_reference == reference
    assert item.is_settled is settled


def test_pix_has_ispb_in_last_eight_positions_not_occurrences():
    result = read(content(batch(a(p178="00012345678901"), b(p15="02", p33="TXID", p128="user@dominio.br",
                                                           p233="12345678"), form="45")))
    item, = result.batches[0].payments
    assert (item.pix_initiation, item.pix_txid, item.pix_key, item.ispb) == ("02", "TXID", "user@dominio.br", "12345678")
    assert item.pix_document == "00012345678901" and not item.is_settled


def test_pix_b05_return_exposes_banking_destination_for_manual_conference():
    result = read(content(batch(
        a(p18="0003410123450009876543217 ", p44="FORNECEDOR PIX", p178="12345678000195", p192="0123456701"),
        b(p15="05 ", p18="212345678000195", p33="TXID B05", p233="01234567"), form="45",
    )))
    item, = result.batches[0].payments
    assert (item.beneficiary_bank, item.beneficiary_account, item.beneficiary_name) == (
        "341", "0123450009876543217 ", "FORNECEDOR PIX",
    )
    assert (item.account_type, item.pix_document, item.pix_initiation, item.pix_txid, item.pix_key, item.ispb) == (
        "01", "12345678000195", "05", "TXID B05", "", "01234567",
    )
    assert not item.is_settled


def test_reference_collision_between_lots_preserves_both():
    result = read(content(batch(a(), b()), batch(a(2), b(2), lot=2)))
    assert [x.payments[0].is_settled for x in result.batches] == [False, False]


@pytest.mark.parametrize("idx,pos,value", [(0,103,b"OUTRO"), (0,167,b"00000"), (0,152,b"246000"),
                                        (0,172,b"TESTE"), (1,19,b"X"), (1,223,b"X"), (4,60,b"9"), (5,30,b"X")])
def test_envelope_controls(idx,pos,value):
    rows = content(batch(a(), b())).split(b"\r\n")
    rows[idx] = rows[idx][:pos-1] + value + rows[idx][pos-1+len(value):]
    assert not read(b"\r\n".join(rows)).batches[0].payments[0].is_settled


@pytest.mark.parametrize("group", [batch(a()), batch(b(seq=1)), batch(a(), b(seq=3)), batch(a(), b(), b(seq=3,p14="Z")),
                                  batch(a(), b(seq=2,p14="C")), batch(a(), b(), b(seq=3,p14="C"), b(seq=4,p14="C")),
                                  batch(a(), b(), version="000"), batch(a(), b(), form="31")])
def test_unsupported_shapes_do_not_yield_partial_file(group):
    with pytest.raises(ValueError):
        read(content(group))


def test_optional_segment_c_is_preserved_for_conference_in_direct_and_mixed_returns():
    raw_c = record((1, "0770001300003C"), (15, "CAMPOS LIVRES"), (231, "@!RETORNO"))
    data = content(batch(a(), b(), raw_c))
    direct = read(data).batches[0].payments[0]
    mixed = pagfor.parse_inter_return(data, production=True).batches[0].payments[0]
    assert direct.raw_c_complement.encode("latin-1") == raw_c
    assert mixed.raw_c_complement.encode("latin-1") == raw_c
    assert not direct.is_settled and not mixed.is_settled
    assert read(content(batch(a(), b()))).batches[0].payments[0].raw_c_complement is None


def test_optional_segment_c_is_preserved_on_pix_return():
    raw_c = record((1, "0770001300003C"), (15, "DADOS C"))
    item = read(content(batch(a(), b(p15="02", p128="pix@example.com"), raw_c, form="45"))).batches[0].payments[0]
    assert item.raw_c_complement.encode("latin-1") == raw_c and not item.is_settled
