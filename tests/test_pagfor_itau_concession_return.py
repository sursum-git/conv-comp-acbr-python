from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_itau_concession_return
from pagfor_bb_return_fixtures import record
from test_pagfor_itau_account_return import change, file, lot, z


OPTICAL = "84610000000362700060002000102000000457986595"
DIGITABLE = "846100000005362700060001200010200000004579865959"


def o(barcode=OPTICAL):
    return record((1, "3410001300001O000"), (18, barcode), (66, "Telecomunicacoes"),
                  (96, "19122026REA" + "0" * 15), (122, f"{3627:015d}"), (137, "10122026"),
                  (145, f"{3627:015d}"), (163, "000000000"), (175, "000Abc"), (216, "000BancoNumero1"), (231, "00"))


def batch(*details, profile="2013", total=3627, quantity=0):
    group = lot(*details, total=total)
    group[0] = change(group[0], 10, profile + "030")
    group[-1] = change(group[-1], 42, f"{quantity:015d}")
    return group


def read(group, *, version="080", production=True):
    return parse_itau_concession_return(file(group, version=version), production=production).batches[0]


@pytest.mark.parametrize("barcode", [OPTICAL, DIGITABLE])
@pytest.mark.parametrize("profile", ["2013", "9813"])
def test_reads_sispag_offsets_and_optional_authentication(barcode, profile):
    result = read(batch(o(barcode), z(), profile=profile))
    item = result.payments[0]
    assert item.is_settled and result.total_amount == Decimal("36.27")
    assert item.concessionaire_name == "Telecomunicacoes" and item.barcode == barcode
    assert item.payment_date == date(2026, 12, 10) and item.due_date == date(2026, 12, 19)
    assert item.payment_amount == item.effective_amount == Decimal("36.27")
    assert item.invoice_number == "000000000" and item.currency == "REA" and item.currency_quantity == 0
    assert (item.payer_reference, item.our_number) == ("000Abc", "000BancoNumero1")
    assert item.authentication.code == "A" * 64 and item.occurrences == ("00",)
    assert read(batch(o(barcode))).payments[0].is_settled


@pytest.mark.parametrize("position,value", [
    (15, "999"), (21, "0"), (18, DIGITABLE[:-1] + "1"), (18, "0" * 44), (66, " " * 30),
    (96, "31022026"), (104, "USD"), (107, "1" * 15), (122, f"{3626:015d}"), (137, "12122026"),
    (145, f"{3626:015d}"), (145, "0" * 15), (160, "X"), (163, "123456789"), (172, "X"),
    (195, "X"), (216, "0" * 15), (231, "00BD"),
])
def test_invalid_financial_evidence_remains_visible(position, value):
    item = read(batch(change(o(), position, value))).payments[0]
    assert not item.is_settled


@pytest.mark.parametrize("position,value", [(15, " " * 64), (15, "0" * 64), (79, "ERR"), (99, "!"), (104, "ERR"), (119, "!")])
def test_conflicting_z_retained(position, value):
    item = read(batch(o(), change(z(), position, value))).payments[0]
    assert item.authentication is not None and not item.is_settled


def test_taxes_and_currency_quantities_preserved():
    group = batch(change(change(o(), 163, "000000051"), 107, "000000001234567"), profile="2291", quantity=1234567)
    item = read(group).payments[0]
    assert item.invoice_number == "000000051" and item.currency_quantity == Decimal("0.01234567")
    assert not item.is_settled
    # Código óptico com segmento de prefeitura e DAC módulo 10.
    municipal = change(o(), 18, "8164" + OPTICAL[4:])
    assert read(batch(municipal, profile="2219")).payments[0].is_settled
    assert not read(batch(municipal, profile="2013")).payments[0].is_settled
    # A linha digitável com indicador 8 ainda depende de retorno Itaú homologado.
    municipal_typed = "818100000006362700060005200010200005004579866958"
    assert not read(batch(change(o(), 18, municipal_typed), profile="2219")).payments[0].is_settled
    # Mesmo retorno formalmente válido de GNRE continua para conferência manual.
    gnre = change(o(), 18, "85620000000362700000000000000000000000000000")
    assert not read(batch(gnre, profile="2291")).payments[0].is_settled


@pytest.mark.parametrize("barcode,settled", [
    ("84850000000362700060002000102000000457986595", True),
    ("84810000000362700060002000102000000457986592", True),
    ("84800000000362700060002000102000000457986592", False),
    ("84930000000362700060002000102000000457986595", False),
])
def test_optical_mod11_and_reference_indicators(barcode, settled):
    assert read(batch(o(barcode))).payments[0].is_settled == settled


@pytest.mark.parametrize("row,position,value", [(0, 19, "0" * 14), (0, 231, "RJ"), (-1, 57, "!"), (-1, 231, "RJ")])
def test_conflicting_batch_data(row, position, value):
    group = batch(o())
    group[row] = change(group[row], position, value)
    assert not read(group).payments[0].is_settled


def test_trailer_includes_planned_inclusions_and_excludes_cancellation():
    scheduled = change(change(change(o(), 9, "00002"), 231, "BD"), 145, "0" * 15)
    scheduled = change(scheduled, 216, "000BancoNumero2")
    canceled = change(change(o(), 9, "00003"), 15, "999")
    assert [p.is_settled for p in read(batch(o(), z(), scheduled, canceled, total=7254)).payments] == [True, False, False]
    assert not read(batch(o(), total=3626)).payments[0].is_settled
    assert not read(batch(o(), quantity=1)).payments[0].is_settled
    assert not read(batch(o()), version="081").payments[0].is_settled
    assert not parse_itau_concession_return(file(batch(o()))).batches[0].payments[0].is_settled


@pytest.mark.parametrize("movement", ["000", "001", "002", "003"])
def test_duplicate_bank_number_blocks_both_inclusions_and_preserves_other_payments(movement):
    repeated = change(change(change(o(), 9, "00002"), 15, movement), 175, "OutraReferencia")
    unique = change(change(o(), 9, "00003"), 216, "000BancoNumero2")
    first, second, third = read(batch(o(), z(), repeated, unique, total=10881)).payments
    assert not first.is_settled and not second.is_settled and third.is_settled
    assert first.authentication.code == "A" * 64 and first.our_number == second.our_number == "000BancoNumero1"
    assert second.payer_reference == "OutraReferencia" and second.effective_amount == Decimal("36.27")


@pytest.mark.parametrize("movement", ["519", "999"])
def test_maintenance_with_same_bank_number_does_not_collide_with_inclusion(movement):
    maintenance = change(change(o(), 9, "00002"), 15, movement)
    inclusion, instruction = read(batch(o(), maintenance)).payments
    assert inclusion.is_settled and not instruction.is_settled


def test_bank_number_is_scoped_to_batch():
    other = [change(row, 4, "0002") for row in batch(o())]
    result = parse_itau_concession_return(file(batch(o()), other), production=True)
    assert all(group.payments[0].is_settled for group in result.batches)


@pytest.mark.parametrize("group", [
    batch(), batch(z()), batch(o(), z(), z()), batch(o(), change(z(), 9, "00002")),
    batch(o(), change(z(), 14, "W")), batch(o(), profile="2213"), batch(o(), profile="2019"),
])
def test_bad_structure_is_rejected(group):
    with pytest.raises(ValueError):
        read(group)
