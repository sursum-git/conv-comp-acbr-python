from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_bradesco_account_return import ORIGIN, change, complement, z
from test_pagfor_caixa_boleto_return import barcode


REFERENCE = "000REF EMPRESA"
OUR_NUMBER = "01234567890123456789"
PAYER = "20" + ORIGIN[1:15] + "Empresa"
BENEFICIARY = "2012345678000195" + "Loja do Sul"


def j(sequence=1, **changes):
    fields = {
        1: f"23700013{sequence:05d}J000", 18: barcode("237"), 62: "Loja do Sul",
        92: "18122026", 100: f"{12345:015d}" + "0" * 30, 145: "15122026",
        153: f"{12345:015d}" + "0" * 15, 183: REFERENCE, 203: OUR_NUMBER, 223: "09", 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def j52(sequence=2, payer=PAYER, beneficiary=BENEFICIARY, guarantor="0" * 16, trailer="", movement="01"):
    return complement("J", sequence, (15, " " + movement + "52"), (20, payer), (76, beneficiary),
                      (132, guarantor), (188, trailer))


def pix_j52(sequence=2, payer=PAYER, beneficiary=BENEFICIARY, pix_key="", pix_txid="", movement="01"):
    return complement("J", sequence, (15, " " + movement + "52"), (20, payer), (76, beneficiary),
                      (132, pix_key), (211, pix_txid))


def batch(*details, form="30", number=1, total=12345, version="040", codes=""):
    return (
        record((1, f"237{number:04d}1C20{form}{version}"), (18, ORIGIN)),
        *(change(line, 4, f"{number:04d}") for line in details),
        record((1, f"237{number:04d}5"), (18, f"{len(details) + 2:06d}{total:018d}" + "0" * 24), (231, codes)),
    )


def contents(*lots, marker="   ", direction="2", bank="BANCO BRADESCO S.A", count=None, clock="120000"):
    details = [row for lot in lots for row in lot]
    rows = [record((1, "23700000"), (18, ORIGIN), (103, bank),
                   (143, direction + "16122026" + clock + "00004508901600"), (172, marker)), *details,
            record((1, "23799999"), (18, f"{len(lots):06d}{count or len(details) + 2:06d}000000"))]
    return b"\r\n".join(rows) + b"\r\n"


@pytest.mark.parametrize("bank,form", [("237", "30"), ("341", "31"), ("520", "31")])
def test_multipag_reads_j_j52_z_and_confirms_a_conventional_boleto(bank, form):
    data = contents(batch(j(p18=barcode(bank)), j52(), z(3), form=form))
    returned = pagfor.parse_bradesco_boleto_return(data, production=True)
    assert isinstance(returned, pagfor.BradescoBoletoReturn)
    assert (returned.file_version, returned.file_sequence, returned.generated_on) == ("089", 45, date(2026, 12, 16))
    lot, = returned.batches
    payment, = lot.payments
    assert (lot.form, lot.agreement_code, lot.total_amount) == (form, "Conv-A", Decimal("123.45"))
    assert (payment.payer_reference, payment.our_number, payment.barcode) == (REFERENCE, OUR_NUMBER, barcode(bank))
    assert (payment.due_date, payment.payment_date) == (date(2026, 12, 18), date(2026, 12, 15))
    assert payment.title_amount == payment.payment_amount == Decimal("123.45")
    assert payment.j52.payer.registration_number == "012345678000195"
    assert payment.j52.beneficiary.name == "Loja do Sul" and payment.j52.sequence == 2
    assert payment.authentication.sequence == 3 and payment.authentication.protocol == "0Protocolo"
    assert payment.is_settled
    assert not pagfor.parse_bradesco_boleto_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("details,options", [
    ((j(), z()), {}), ((j(), j52()), {}), ((j(p231="BD"), j52()), {}),
    ((j(p15="999", p231="BF"),), {}), ((j(p15="519", p231="BE"),), {}),
    ((j(p231="0001"), j52(), z(3)), {}), ((j(p18=barcode(factor="1665")), j52(), z(3)), {}),
    ((j(p115=f"{100:015d}", p153=f"{12245:015d}"), j52(), z(3)), {"total": 12245}),
    ((j(p203="0" * 20), j52(), z(3)), {}), ((j(p203=" " + OUR_NUMBER[:19]), j52(), z(3)), {}),
    ((j(p62=""), j52(beneficiary=BENEFICIARY[:16] + " " * 30 + "Loja"), z(3)), {}),
    ((j(), j52(payer=BENEFICIARY), z(3)), {}),
    ((j(), j52(trailer="X"), z(3)), {}), ((j(), j52(), change(z(3), 104, "PIX")), {}),
    ((j(), j52(), change(z(3), 79, " X".ljust(25))), {}), ((j(), j52(), change(z(3), 231, "BD")), {}),
    ((j(), j52(), z(3)), {"total": 0}), ((j(), j52(), z(3)), {"codes": "HA"}),
])
def test_multipag_retains_nonconclusive_evidence_without_settlement(details, options):
    item, = pagfor.parse_bradesco_boleto_return(contents(batch(*details, **options)), production=True).batches[0].payments
    assert not item.is_settled
    assert item.our_number == details[0][202:222].decode().rstrip(" ")


@pytest.mark.parametrize("movement,settled", [("01", True), ("00", False), ("02", False), ("  ", False)])
def test_multipag_conventional_j52_uses_c004_entry_movement(movement, settled):
    data = contents(batch(j(), j52(movement=movement), z(3)))
    item, = pagfor.parse_bradesco_boleto_return(data, production=True).batches[0].payments
    assert item.j52.instruction == movement and item.is_settled is settled


@pytest.mark.parametrize("clock,settled", [
    ("000000", True), ("235959", True), ("240000", False), ("126000", False),
    ("125960", False), ("      ", False), ("12000X", False),
])
def test_multipag_requires_valid_generation_clock_to_settle(clock, settled):
    data = contents(batch(j(), j52(), z(3)), clock=clock)
    item, = pagfor.parse_bradesco_boleto_return(data, production=True).batches[0].payments
    assert item.payer_reference == REFERENCE and item.is_settled is settled


def test_multipag_special_complements_and_pix_stay_manual():
    link = complement("J", 3, (15, "  053"), (20, "IDENTIDADE A CONFERIR"))
    with_link = batch(j(), j52(), link, z(4))
    tagged = batch(j(), j52(), complement("5", 3, (18, "000000012")), z(4), number=2)
    pix = batch(j(p18="0" * 44), j52(trailer="TXID"), z(3), form="47", number=3)
    result = pagfor.parse_bradesco_boleto_return(contents(with_link, tagged, pix), production=True)
    assert result.batches[0].payments[0].raw_j53 == link[14:].decode()
    assert result.batches[1].payments[0].debit_list.number == "000000012"
    assert result.batches[2].payments[0].raw_j52.endswith("TXID".ljust(53))
    assert all(not group.payments[0].is_settled for group in result.batches)


def test_multipag_pix_batch_blocks_automatic_settlement_in_mixed_file():
    ordinary = batch(j(), j52(), z(3))
    pix = batch(j(p18="0" * 44, p203="OUTRO NUMERO"), j52(trailer="TXID"), form="47", number=2)
    result = pagfor.parse_bradesco_boleto_return(contents(ordinary, pix), production=True)
    assert all(not group.payments[0].is_settled for group in result.batches)


def test_multipag_pix_j52_exposes_dynamic_url_and_txid_without_settlement():
    pix_url = "https://pix.exemplo/cobv/" + "A" * 54
    pix_txid = "T" * 30
    pix = pix_j52(pix_key=pix_url, pix_txid=pix_txid)
    data = contents(batch(j(p18="0" * 44), pix, z(3), form="47"))

    item, = pagfor.parse_bradesco_boleto_return(data, production=True).batches[0].payments

    assert isinstance(item.pix_j52, pagfor.BradescoBoletoReturnPixJ52)
    assert item.pix_j52.pix_key == pix_url
    assert item.pix_j52.pix_txid == pix_txid
    assert item.j52 is None and item.raw_j52 == pix[14:].decode() and not item.is_settled


def test_multipag_pix_j52_keeps_static_key_without_txid():
    item, = pagfor.parse_bradesco_boleto_return(contents(
        batch(j(p18="0" * 44), pix_j52(pix_key="chave@example.com"), form="47"),
    )).batches[0].payments

    assert item.pix_j52.pix_key == "chave@example.com"
    assert item.pix_j52.pix_txid == ""
    assert item.j52 is None and not item.is_settled


def test_multipag_pix_effectuation_accepts_j_and_z_without_j52():
    item, = pagfor.parse_bradesco_boleto_return(contents(
        batch(j(p18="0" * 44), z(2), form="47"),
    ), production=True).batches[0].payments

    assert item.pix_j52 is None
    assert item.raw_j52 is None and item.authentication.sequence == 2 and not item.is_settled


@pytest.mark.parametrize("field", ["our_number", "protocol", "code", "barcode"])
def test_multipag_conflicting_identity_survives_but_disables_settlement(field):
    second_number = " " + OUR_NUMBER[:19] if field == "our_number" else "OUTRO BANCO"
    first_number = OUR_NUMBER[:19]
    second_z = z(3)
    second_z = change(second_z, 15, ("A" * 64 if field == "code" else "OUTRA AUTENTICACAO").ljust(64))
    second_z = change(second_z, 79, (" 0Protocolo" if field == "protocol" else "OUTRO").ljust(25))
    second_form, second_bank = ("30", "237") if field == "barcode" else ("31", "341")
    payload = contents(batch(j(p203=first_number), j52(), z(3)), batch(
        j(p18=barcode(second_bank), p183="OUTRA REFERENCIA", p203=second_number), j52(), second_z,
        form=second_form, number=2,
    ))
    returned = pagfor.parse_bradesco_boleto_return(payload, production=True)
    assert all(not group.payments[0].is_settled for group in returned.batches)


@pytest.mark.parametrize("data", [contents(), contents(batch()), contents(batch(j(), version="045")),
    contents(batch(j(), form="01")), contents(batch(j()), direction="1"), contents(batch(j()), count=9),
    contents(batch(j52(1), j(2))), contents(batch(j(), j52(1))), contents(batch(j(), z(), j52(3))),
    contents(batch(j(), j52(), j52(3))), contents(batch(j(), j52(), z(3), z(4))),
])
def test_multipag_rejects_invalid_structure_and_profiles(data):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_boleto_return(data)
