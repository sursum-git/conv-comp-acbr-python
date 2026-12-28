from dataclasses import replace

import pytest

from pagfor import PagForGenerator
from pagfor.bb_judicial_return import BBJudicialReturnBatch, parse_bb_judicial_return
from pagfor.bb_return import parse_bb_return
from pagfor.models import BBJudicialDepositPayment
from pagfor_bb_return_fixtures import contents
from test_pagfor_banco_do_brasil import remittance
from test_pagfor_bb_account_return import account, batch


def judicial(remittance, **changes):
    payment = replace(remittance.payments[0], transfer_code=None, **changes)
    return BBJudicialDepositPayment(payment, "ID-JUD-2026-42")


@pytest.mark.parametrize("cancel, movement", [(False, b"000"), (True, b"999")])
def test_bb_judicial_segment_and_movement(remittance, cancel, movement):
    item = judicial(remittance, bb_conventional_b=True)
    result = PagForGenerator().generate(replace(remittance, payments=(item,)), cancel_scheduled=cancel)
    assert not result.errors
    header, batch_header, a, b, trailer, file_trailer = result.content.splitlines()
    assert batch_header[7:16] == b"1C3071003"
    assert a[13:20] == b"A" + movement + b"018"
    assert a[177:217] == b"ID-JUD-2026-42".ljust(40)
    assert a[217:229] == b" " * 12
    assert b[13:18] == b"B   1"
    assert trailer[17:41] == b"000004000000000000012345"
    assert file_trailer[17:29] == b"000001000006"


def test_bb_judicial_ispb_requires_b_and_preserves_code(remittance):
    item = judicial(remittance, clearing_house_code="988", ispb="12345678")
    result = PagForGenerator().generate(replace(remittance, payments=(item,)))
    assert not result.errors
    assert result.content.splitlines()[3][232:240] == b"12345678"
    without_ispb = replace(item, payment=replace(item.payment, ispb=None))
    result = PagForGenerator().generate(replace(remittance, payments=(without_ispb,)))
    assert result.content is None and result.errors[0].field == "ispb"
    conflicting = replace(item, payment=replace(item.payment, ispb="00000000"))
    result = PagForGenerator().generate(replace(remittance, payments=(conflicting,)))
    assert result.content is None and result.errors[0].field == "ispb"
    bank_bb = replace(item.payment.beneficiary.bank_account, bank_code="001", branch_account_digit=None)
    beneficiary = replace(item.payment.beneficiary, bank_account=bank_bb)
    valid_bb = replace(item, payment=replace(item.payment, beneficiary=beneficiary, ispb="00000000"))
    result = PagForGenerator().generate(replace(remittance, payments=(valid_bb,)))
    assert not result.errors and result.content.splitlines()[3][232:240] == b"00000000"


def test_bb_judicial_rejects_invalid_or_mixed_batches(remittance):
    good = judicial(remittance)
    generator = PagForGenerator()
    for bad in (replace(good, judicial_identifier=""),
                replace(good, payment=replace(good.payment, clearing_house_code="000", transfer_method=None)),
                replace(good, payment=replace(good.payment, transfer_code="00010")),
                replace(good, payment=replace(good.payment, ispb="12345678"))):
        result = generator.generate(replace(remittance, payments=(good, bad)))
        assert result.content is None and result.errors
    result = generator.generate(replace(remittance, payments=(good, remittance.payments[0])))
    assert result.content is None and result.errors


def test_bb_judicial_requires_same_payer_document_within_lot(remittance):
    first = judicial(remittance)
    second = replace(first, payment=replace(first.payment, reference="fatura-02"))
    result = PagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors[0].field == "reference"


@pytest.mark.parametrize("field", ["bank_code", "branch_number", "account_number"])
def test_bb_judicial_rejects_unidentified_destination(remittance, field):
    item = judicial(remittance)
    beneficiary = item.payment.beneficiary
    invalid_account = replace(beneficiary.bank_account, **{field: "0" if field != "bank_code" else "000"})
    invalid_payment = replace(item.payment, beneficiary=replace(beneficiary, bank_account=invalid_account))
    result = PagForGenerator().generate(replace(remittance, payments=(replace(item, payment=invalid_payment),)))
    assert result.content is None and result.errors[0].field == field


def test_bb_judicial_return_and_mixed_reader_never_settle():
    row = bytearray(account())
    row[177:217] = b"ID JUDICIAL 123".ljust(40)
    lot = batch(bytes(row), form="71")
    lot[0] = lot[0][:9] + b"30" + lot[0][11:]
    source = contents(lot, stage="PROCESSAMEN")
    result = parse_bb_judicial_return(source)
    item = result.batches[0].payments[0]
    assert item.judicial_identifier == "ID JUDICIAL 123"
    assert item.raw_information == "ID JUDICIAL 123".ljust(40) and not item.is_settled
    mixed = parse_bb_return(source)
    assert isinstance(mixed.batches[0], BBJudicialReturnBatch)
    assert not mixed.batches[0].payments[0].is_settled
