from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record


ORIGIN = "212345678000195000321" + " " * 14 + "0012300000001234567 " + "EMPRESA"
OURS = "BR123456"


def a(seq=1, lot=1, **changes):
    fields = {1: f"041{lot:04d}3{seq:05d}A0000000410123400000001234567 ", 44: "FAVORECIDO",
              74: "NF-123", 94: "10122026BRL" + "0" * 15 + f"{12345:015d}", 135: OURS,
              155: "10122026" + f"{12345:015d}", 230: "000"}
    fields.update((int(k[1:]), v) for k, v in changes.items())
    return record(*fields.items())


def b(seq=2, *, pix=False):
    fields = [(1, f"04100013{seq:05d}B"), (18, "100012345678901")]
    if pix:
        fields.extend([(15, "02"), (33, "ID"), (124, "AB12"), (128, "nome@exemplo.br"), (233, "01234567")])
    return record(*fields)


def c(seq=2):
    return record((1, f"04100013{seq:05d}C"), (93, "0123400000001234567"), (128, "CRED-1"))


def z(seq=2, *, lot=1, tracking="INDICE", auth1="012345671234561012", auth2="202600000012345", codes="00"):
    return record((1, f"041{lot:04d}3{seq:05d}Z"), (15, tracking), (56, auth1), (79, auth2), (231, codes))


def batch(*rows, form="01", lot=1, total=12345, head="", tail="", version="107"):
    return [record((1, f"041{lot:04d}1C20{form}{version}"), (18, ORIGIN), (231, head)), *rows,
            record((1, f"041{lot:04d}5"), (18, f"{len(rows) + 2:06}{total:018}" + "0" * 24), (231, tail))]


def content(*batches, message="", codes="", version="107"):
    rows = [row for item in batches for row in item]
    return b"\r\n".join([record((1, "04100000"), (18, ORIGIN), (103, "BANRISUL"), (143, "211122026090000000001" + version + "01600"),
                                (172, message), (182, codes)), *rows,
                        record((1, "04199999"), (18, f"{len(batches):06}{len(rows)+2:06}" + "0" * 6))]) + b"\r\n\x1a"


def read(data, **opts):
    return pagfor.parse_banrisul_account_return(data, **{"production": True, "payment_file": True, **opts})


def test_credit_and_composite_authentication_in_payment_file():
    data = content(batch(a(), b(), z(3), a(4, p135="Outro"), total=24690))
    parsed = read(data)
    assert parsed.generated_on == date(2026, 12, 11) and parsed.file_version == "107"
    assert parsed.batches[0].agreement_code == "000321" and parsed.batches[0].total_amount == Decimal("246.90")
    first, second = parsed.batches[0].payments
    assert first.payer_reference == "NF-123" and first.our_number == OURS and first.is_settled and second.is_settled
    assert first.scheduled_amount == first.effective_amount == Decimal("123.45")
    assert first.scheduled_date == first.effective_date == date(2026, 12, 10)
    assert first.beneficiary_document == "00012345678901" and first.authentication.tracking_index == "INDICE"
    assert first.authentication.authentication_1 == "012345671234561012"
    assert first.authentication.authentication_2 == "202600000012345"
    assert second.authentication is None and second.sequence == 4
    assert read(data[:-1]) == parsed


def test_alphanumeric_beneficiary_is_preserved_for_manual_review():
    document = "12ABC34501DE35"
    complement = record((1, "0410001300002B"), (18, "2" + document))
    payment = read(content(batch(a(), complement, z(3)))).batches[0].payments[0]

    assert payment.beneficiary_document == document
    assert not payment.is_settled


@pytest.mark.parametrize("opts", [{"production": False}, {"payment_file": False}])
def test_requires_known_production_and_payment_file(opts):
    data = content(batch(a()))
    assert not read(data, **opts).batches[0].payments[0].is_settled
    assert not pagfor.parse_banrisul_account_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("opts", [{"message": "CONSIST", "codes": "BD"}, {"message": "DUPLO.IGN"},
                                  {"message": "ERRO ARQ", "codes": "HI"}, {"codes": "HI"}])
def test_file_status_has_own_offsets(opts):
    parsed = read(content(batch(a()), **opts))
    assert parsed.bank_message == opts.get("message", "")
    assert parsed.header_occurrences == ((opts["codes"],) if "codes" in opts else ())
    assert not parsed.batches[0].payments[0].is_settled


@pytest.mark.parametrize("row", [a(p15="999"), a(p231="00BD"), a(p231="02"), a(p135="000"),
                                a(p155="12122026"), a(p163=f"{120:015d}"), a(p94="32022026"),
                                a(p21="001"), a(p24="00000"), a(p30="0" * 12), a(p42="X"), a(p220="00010")])
def test_conflicting_details_stay_manual(row):
    assert not read(content(batch(row))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("opts", [{"total": 12346}, {"head": "HA"}, {"tail": "TA"}, {"form": "03"}, {"form": "05"},
                                  {"form": "10"}, {"form": "41"}, {"form": "43"}])
def test_batch_status_or_other_forms_stay_manual(opts):
    assert not read(content(batch(a(), **opts))).batches[0].payments[0].is_settled


def test_pix_b_and_substitute_account_c():
    p = read(content(batch(a(p178="REFERENCIA", p220="00010", p225="06"), b(pix=True), c(3), form="45"))).batches[0].payments[0]
    assert p.pix_key == "nome@exemplo.br" and p.pix_txid == "ID" and p.pix_rejection == "AB12"
    assert p.additional_information == "REFERENCIA" and p.ted_purpose == "00010" and p.complementary_purpose == "06"
    assert p.ispb == "01234567" and p.replacement_account.branch == "01234"
    assert p.replacement_account.payment_account == "CRED-1" and not p.is_settled
    assert not read(content(batch(a(), c(), z(3)))).batches[0].payments[0].is_settled
    assert not read(content(batch(a(), b(pix=True)))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("pos,field", [(18, "2" + "0" * 14), (128, "31022026"), (136, "0" * 14 + "1"),
                                      (151, "0" * 14 + "1"), (233, "12345678")])
def test_malformed_or_conflicting_conventional_b_remains_manual(pos, field):
    row = bytearray(b())
    row[pos - 1:pos - 1 + len(field)] = field.encode()
    assert not read(content(batch(a(), bytes(row)))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("row_idx,pos,value", [(0, 33, "000000"), (1, 33, "654321"), (1, 53, "00000"),
                                              (3, 42, "1"), (4, 30, "1"), (0, 9, "X"), (0, 103, "OUTRO  "),
                                              (0, 132, "X"), (0, 133, "X"), (0, 167, "00000"),
                                              (1, 17, "X"), (1, 103, "X"), (1, 223, "XX"), (1, 225, "X"),
                                              (3, 9, "X"), (4, 9, "X")])
def test_inconsistent_origin_or_trailers_remain_manual(row_idx, pos, value):
    rows = content(batch(a())).split(b"\r\n")
    row = bytearray(rows[row_idx])
    row[pos-1:pos-1+len(value)] = value.encode()
    rows[row_idx] = bytes(row)
    assert not read(b"\r\n".join(rows)).batches[0].payments[0].is_settled


@pytest.mark.parametrize("extra", [z(auth1="012345671234571012"), z(auth1="012345671234561112"),
                                  z(auth2="202600000012344"), z(auth2="202500000012345"), z(codes="PA")])
def test_conflicting_authentication_is_preserved(extra):
    item = read(content(batch(a(), extra))).batches[0].payments[0]
    assert item.authentication and not item.is_settled


def test_duplicate_number_in_another_lot_blocks_both():
    parsed = read(content(batch(a()), batch(a(lot=2), lot=2)))
    assert not any(lot.payments[0].is_settled for lot in parsed.batches)


@pytest.mark.parametrize("tracking,settled", [("INDICE", False), ("OUTRO", True)])
def test_authentication_collision_is_checked_across_batches(tracking, settled):
    parsed = read(content(batch(a(), z()), batch(a(lot=2, p135="OUTRO123456"), z(lot=2, tracking=tracking), lot=2)))
    first, second = (group.payments[0] for group in parsed.batches)
    assert first.our_number != second.our_number and first.authentication.authentication_1 == second.authentication.authentication_1
    assert first.is_settled is settled and second.is_settled is settled


def test_bank_accepts_both_documented_densities_and_batch_order_options():
    rows = content(batch(a())).split(b"\r\n")
    rows[0] = rows[0][:166] + b"06250" + rows[0][171:]
    for order in (b"VA", b"VD"):
        rows[1] = rows[1][:222] + order + rows[1][224:]
        assert read(b"\r\n".join(rows)).batches[0].payments[0].is_settled


@pytest.mark.parametrize("data", [content(), content(batch(a(), version="045")), content(batch(a()), version="080"),
                                 content(batch(a(), form="30")), content(batch(b(1))), content(batch(a(), z(3))),
                                 content(batch(a(), z(), c(3))), content(batch(a(), z(), z(3))),
                                 content(batch(a())).replace(b"000001000005", b"000002000005")])
def test_invalid_file_sequences_and_shapes_rejected(data):
    with pytest.raises(ValueError):
        read(data)
