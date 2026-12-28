from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import contents
from test_pagfor_banco_do_brasil import remittance
from test_pagfor_bb_account_return import account, account_with_references, batch, b, z


def employee(remittance, *, kind="01", optional_b=False):
    item, = remittance.payments
    beneficiary = item.beneficiary
    account_ = replace(beneficiary.bank_account, bank_code="001", branch_account_digit=None, account_type=kind)
    return replace(item, beneficiary=replace(beneficiary, bank_account=account_), clearing_house_code="000",
                   transfer_method=None, transfer_code=None, bb_conventional_b=optional_b)


@pytest.mark.parametrize("kind,form,information", [("01", "01", " " * 40), ("03", "05", "11" + " " * 38)])
@pytest.mark.parametrize("optional_b", [False, True])
def test_payroll_uses_bank_fields_and_allows_optional_b(remittance, kind, form, information, optional_b):
    item = employee(remittance, kind=kind, optional_b=optional_b)
    result = pagfor.PagForGenerator().generate_payroll(replace(remittance, payments=(item,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C30" + form + "003"
    assert rows[2][177:217] == information
    assert [row[13] for row in rows if row[7] == "3"] == (["A", "B"] if optional_b else ["A"])
    assert rows[-2][17:23] == f"{4 if optional_b else 3:06d}"


@pytest.mark.parametrize("change,field", [
    ({"clearing_house_code": "018"}, "clearing_house_code"),
    ({"transfer_method": "TED"}, "transfer_method"),
    ({"transfer_code": "00010"}, "transfer_code"),
    ({"ispb": "12345678"}, "ispb"),
])
def test_payroll_rejects_unsupported_account_modes(remittance, change, field):
    item = replace(employee(remittance), **change)
    result = pagfor.PagForGenerator().generate_payroll(replace(remittance, payments=(item,)))
    assert result.content is None and result.errors[0].field == field


def test_payroll_rejects_mixed_accounts_and_other_banks(remittance):
    current, savings = employee(remittance), employee(remittance, kind="03")
    generator = pagfor.PagForGenerator()
    assert generator.generate_payroll(replace(remittance, payments=(current, savings))).errors
    external = replace(current.beneficiary.bank_account, bank_code="237")
    item = replace(current, beneficiary=replace(current.beneficiary, bank_account=external))
    assert generator.generate_payroll(replace(remittance, payments=(item,))).errors[0].field == "bank_code"


def test_payroll_return_reads_a_b_and_z_but_never_settles():
    rows = batch(account(), b(), z(sequence=3), form="01")
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    result = pagfor.parse_bb_payroll_return(contents(rows, stage="PROCESSAMEN"))
    payment = result.batches[0].payments[0]
    assert result.kind == "PROCESSAMEN" and payment.authentication is not None
    assert payment.registration_number == "00123456000199" and not payment.is_settled
    mixed = pagfor.parse_bb_return(contents(rows, stage="PROCESSAMEN"))
    assert isinstance(mixed.batches[0], pagfor.BBPayrollReturnBatch)
    assert not mixed.batches[0].payments[0].is_settled


def test_payroll_reader_rejects_unsupported_form():
    rows = batch(account(), form="03")
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    with pytest.raises(ValueError):
        pagfor.parse_bb_payroll_return(contents(rows, stage="PROCESSAMEN"))


def test_multilot_can_combine_supplier_and_explicit_payroll(remittance):
    generator = pagfor.PagForGenerator()
    payroll = replace(remittance, payments=(employee(remittance, optional_b=True),))
    result = generator.generate_batches((remittance, payroll), payroll_batches=(2,))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    supplier_rows = generator.generate(remittance).content.decode("ascii").splitlines()
    payroll_rows = generator.generate_payroll(payroll).content.decode("ascii").splitlines()
    assert rows[1:-1] == supplier_rows[1:-1] + [row[:3] + "0002" + row[7:] for row in payroll_rows[1:-1]]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


def test_multilot_with_only_payroll_matches_single_file(remittance):
    payroll = replace(remittance, payments=(employee(remittance),))
    generator = pagfor.PagForGenerator()
    assert generator.generate_batches((payroll,), payroll_batches=(1,)).content == generator.generate_payroll(payroll).content


@pytest.mark.parametrize("indexes", [(0,), (3,), (True,), (1, 1), [1], None])
def test_multilot_rejects_invalid_payroll_selection(remittance, indexes):
    result = pagfor.PagForGenerator().generate_batches((remittance, remittance), payroll_batches=indexes)
    assert result.content is None and result.errors[0].field == "payroll_batches"


@pytest.mark.parametrize("flag", ["cancel_concessions", "cancel_scheduled"])
def test_multilot_rejects_payroll_with_global_cancellation(remittance, flag):
    payroll = replace(remittance, payments=(employee(remittance),))
    result = pagfor.PagForGenerator().generate_batches((payroll,), payroll_batches=(1,), **{flag: True})
    assert result.content is None and result.errors[0].field == "payroll_batches"


def test_mixed_return_keeps_payroll_manual_and_supplier_rules():
    supplier = batch(account(), form="01")
    payroll = batch(account_with_references(1, 2, "PAYROLL-1", "PAYROLL-BANK-1"), number=2, form="01")
    payroll[0] = payroll[0][:9] + b"30" + payroll[0][11:]
    result = pagfor.parse_bb_return(contents(supplier, payroll, stage="PROCESSAMEN"))
    assert not isinstance(result.batches[0], pagfor.BBPayrollReturnBatch)
    assert isinstance(result.batches[1], pagfor.BBPayrollReturnBatch)
    assert result.batches[0].payments[0].is_settled
    assert not result.batches[1].payments[0].is_settled


def test_multilot_rejects_invalid_payroll_after_valid_supplier_atomically(remittance):
    bad = replace(employee(remittance), clearing_house_code="018")
    result = pagfor.PagForGenerator().generate_batches((remittance, replace(remittance, payments=(bad,))),
                                                       payroll_batches=(2,))
    assert result.content is None and result.errors[0].field == "clearing_house_code"


@pytest.mark.parametrize("kind,form", [("01", "01"), ("03", "05")])
@pytest.mark.parametrize("optional_b", [False, True])
def test_payroll_cancellation_preserves_original_fields_and_total(remittance, kind, form, optional_b):
    payment = employee(remittance, kind=kind, optional_b=optional_b)
    generator = pagfor.PagForGenerator()
    original = generator.generate_payroll(replace(remittance, payments=(payment,)))
    cancellation = generator.generate_payroll_cancellation(replace(
        remittance, payments=(pagfor.BBAccountScheduleCancellation(payment),)))
    assert not original.errors and not cancellation.errors
    before, after = (result.content.decode("ascii").splitlines() for result in (original, cancellation))
    assert after[1][7:16] == "1C30" + form + "003"
    assert after[2][:14] == before[2][:14] and after[2][14:17] == "999"
    assert after[2][17:] == before[2][17:]
    assert after[3:] == before[3:]


def test_payroll_cancellation_multilot_and_validation_are_atomic(remittance):
    generator = pagfor.PagForGenerator()
    first = employee(remittance)
    second = employee(remittance, kind="03", optional_b=True)
    original = replace(remittance, payments=(first,))
    cancel = replace(remittance, payments=(pagfor.BBAccountScheduleCancellation(second),))
    result = generator.generate_batches((original, cancel), payroll_batches=(1,), payroll_cancellation_batches=(2,))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[14:17] for row in rows if row[7] == "3" and row[13] == "A"] == ["000", "999"]
    assert [row[9:16] for row in rows if row[7] == "1"] == ["3001003", "3005003"]
    assert rows[-1][17:29] == f"000002{len(rows):06d}"
    assert generator.generate_payroll_cancellation(original).errors
    assert generator.generate_payroll(cancel).errors
    assert generator.generate_batches((cancel,), payroll_batches=(1,), payroll_cancellation_batches=(1,)).errors
    wrong = replace(second, clearing_house_code="018")
    invalid = replace(cancel, payments=(pagfor.BBAccountScheduleCancellation(wrong),))
    assert generator.generate_batches((original, invalid), payroll_batches=(1,), payroll_cancellation_batches=(2,)).content is None
