from dataclasses import replace

import pytest

import pagfor
from test_pagfor_banco_do_brasil import remittance as bb_remittance
from test_pagfor_banrisul import remittance as banrisul_remittance
from test_pagfor_bradesco import remittance as bradesco_remittance
from test_pagfor_acbr_supplier_segment_b import (
    account_payment as safra_account_payment, cresol_account_payment, cresol_remittance, safra_remittance,
)
from test_pagfor_inter import ACCOUNT as inter_account_payment, remittance as inter_remittance


def with_account(remittance, **fields):
    payment, = remittance.payments
    beneficiary = payment.beneficiary
    account = replace(beneficiary.bank_account, **fields)
    return replace(remittance, payments=(replace(payment, beneficiary=replace(beneficiary, bank_account=account)),))


@pytest.mark.parametrize("generator,remittance", [
    (pagfor.CresolPagForGenerator, lambda: cresol_remittance(cresol_account_payment())),
    (pagfor.SafraPagForGenerator, lambda: safra_remittance(safra_account_payment())),
    (pagfor.InterPagForGenerator, lambda: inter_remittance(inter_account_payment)),
])
@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
def test_supplier_legacy_rejects_unrepresented_destination(generator, remittance, field, value):
    envelope = remittance()
    result = generator().generate(with_account(envelope, **{field: value}))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, envelope.payments[0].reference)]
    explicit_current = generator().generate(with_account(envelope, account_type="01"))
    implicit_current = generator().generate(envelope)
    assert not explicit_current.errors and explicit_current.content == implicit_current.content


@pytest.mark.parametrize("kind", ["02", "99"])
def test_bb_rejects_unrepresented_account_type(bb_remittance, kind):
    result = pagfor.PagForGenerator().generate(with_account(bb_remittance, account_type=kind))
    assert result.content is None and result.errors[0].field == "account_type"


def bb_savings(remittance):
    payment, = remittance.payments
    beneficiary = payment.beneficiary
    account = replace(beneficiary.bank_account, bank_code="001", branch_account_digit=None, account_type="03")
    return replace(payment, beneficiary=replace(beneficiary, bank_account=account), clearing_house_code="000",
                   transfer_method=None, transfer_code=None)


def test_bb_internal_savings_uses_form_05_and_credit_indicator(bb_remittance):
    payment = bb_savings(bb_remittance)
    result = pagfor.PagForGenerator().generate(replace(bb_remittance, payments=(payment,)))
    assert not result.errors
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2005003"
    assert a[17:23] == "000001" and a[177:217] == "11" + " " * 38


def test_bb_savings_cannot_mix_with_current_accounts(bb_remittance):
    savings = bb_savings(bb_remittance)
    current = replace(savings, beneficiary=replace(savings.beneficiary,
                      bank_account=replace(savings.beneficiary.bank_account, account_type="01")))
    result = pagfor.PagForGenerator().generate(replace(bb_remittance, payments=(savings, current)))
    assert result.content is None and result.errors[0].field == "transfer_method"


def test_bb_savings_can_use_separate_batch_from_current_account(bb_remittance):
    savings = bb_savings(bb_remittance)
    current = replace(savings, beneficiary=replace(savings.beneficiary,
                      bank_account=replace(savings.beneficiary.bank_account, account_type="01")))
    generator = pagfor.PagForGenerator()
    result = generator.generate_batches((replace(bb_remittance, payments=(savings,)),
                                         replace(bb_remittance, payments=(current,))))
    assert not result.errors
    headers = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    assert [row[11:13] for row in headers] == ["05", "01"]


def test_bb_savings_cancellation_preserves_original_account_and_indicator(bb_remittance):
    payment = bb_savings(bb_remittance)
    generator = pagfor.PagForGenerator()
    original = generator.generate(replace(bb_remittance, payments=(payment,)))
    cancel = generator.generate(replace(bb_remittance, payments=(pagfor.BBAccountScheduleCancellation(payment),)))
    assert not cancel.errors
    original_rows, cancel_rows = original.content.splitlines(), cancel.content.splitlines()
    assert cancel_rows[1][11:13] == b"05"
    assert cancel_rows[2] == original_rows[2][:14] + b"999" + original_rows[2][17:]


@pytest.mark.parametrize("change", [
    {"clearing_house_code": "018"},
    {"transfer_method": "TED", "clearing_house_code": "018", "transfer_code": "00010"},
    {"ispb": "12345678"},
])
def test_bb_savings_rejects_unproven_transfer_modes(bb_remittance, change):
    result = pagfor.PagForGenerator().generate(replace(bb_remittance, payments=(replace(bb_savings(bb_remittance), **change),)))
    assert result.content is None and result.errors[0].field in ("account_type", "clearing_house_code")


def test_bb_savings_rejects_external_bank(bb_remittance):
    payment = bb_savings(bb_remittance)
    account = replace(payment.beneficiary.bank_account, bank_code="237")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = pagfor.PagForGenerator().generate(replace(bb_remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "account_type"


def test_bb_rejects_unrepresented_payment_account_number(bb_remittance):
    result = pagfor.PagForGenerator().generate(with_account(bb_remittance, payment_account_number="12345678901234567890"))
    assert result.content is None and result.errors[0].field == "payment_account_number"


@pytest.mark.parametrize("kind", ["02", "99"])
def test_bradesco_internal_credit_rejects_unrepresented_account_type(bradesco_remittance, kind):
    result = pagfor.BradescoPagForGenerator().generate(with_account(bradesco_remittance, account_type=kind))
    assert result.content is None and result.errors[0].field == "account_type"


def test_bradesco_rejects_unrepresented_payment_account_number(bradesco_remittance):
    result = pagfor.BradescoPagForGenerator().generate(with_account(bradesco_remittance, payment_account_number="12345678901234567890"))
    assert result.content is None and result.errors[0].field == "payment_account_number"


@pytest.mark.parametrize("key", [None, "+14155552671"])
def test_bradesco_pix_rejects_unrepresented_payment_account_number(bradesco_remittance, key):
    original, = bradesco_remittance.payments
    beneficiary = original.beneficiary
    account = replace(beneficiary.bank_account, account_type="02", payment_account_number="12345678901234567890")
    payment = pagfor.PixTransferPayment(replace(beneficiary, bank_account=account), original.payment_date,
                                       original.amount, original.reference, key, ispb="00000000")
    result = pagfor.BradescoPagForGenerator().generate(replace(bradesco_remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "payment_account_number"


@pytest.mark.parametrize("kind", ["02", "03", "99"])
def test_banrisul_conventional_rejects_unrepresented_account_type(banrisul_remittance, kind):
    result = pagfor.BanrisulPagForGenerator().generate(with_account(banrisul_remittance, account_type=kind))
    assert result.content is None and result.errors[0].field == "account_type"


def test_bradesco_savings_remains_supported(bradesco_remittance):
    result = pagfor.BradescoPagForGenerator().generate(with_account(bradesco_remittance, account_type="03"))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[1][11:13] == "05"
