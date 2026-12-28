"""TED Bradesco para poupança externa e retorno conservador."""

from dataclasses import replace
from datetime import date

import pytest

from pagfor import BradescoRetentionPayment, BradescoScheduleInstruction, BradescoSegment5Payment
from test_pagfor_bradesco import external, generate, remittance, retention, segment5
from test_pagfor_bradesco_account_return import a, b, change, read


def _savings(remittance, same_owner=False):
    payment = external(remittance.payments[0], "TED")
    account = replace(payment.beneficiary.bank_account, account_type="03")
    beneficiary = replace(payment.beneficiary, bank_account=account,
                          tax_id=remittance.company.tax_id if same_owner else payment.beneficiary.tax_id)
    return replace(payment, beneficiary=beneficiary)


@pytest.mark.parametrize(("same_owner", "form"), [(False, "03"), (True, "43")])
def test_savings_ted_records_purpose_and_total(remittance, same_owner, form):
    payment = _savings(remittance, same_owner)
    result = generate(replace(remittance, payments=(payment,)))
    assert not result.errors
    _, batch, a_row, b_row, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[8:16] == "C20" + form + "045"
    assert a_row[17:23] == "018001" and a_row[219:226] == "00010PP"
    assert b_row[13] == "B" and subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize(("action", "movement"), [("cancel", "999"), ("reschedule", "519"),
                                                   ("block", "510"), ("unblock", "511")])
def test_savings_maintenance_retains_account_type(remittance, action, movement):
    payment = _savings(remittance)
    original = generate(replace(remittance, payments=(payment,))).content.decode("ascii").splitlines()[2]
    new_date = date(2027, 1, 4) if action == "reschedule" else None
    instruction = BradescoScheduleInstruction(payment, "BANCO-1", action, new_date)
    result = generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[14:17] == movement and detail[224:226] == "PP"
    assert detail[17:93] == original[17:93] and detail[134:154] == "BANCO-1".ljust(20)


def test_current_and_savings_ted_share_form_03(remittance):
    savings = _savings(remittance)
    current = replace(savings, reference="OUTRA", beneficiary=replace(
        savings.beneficiary, bank_account=replace(savings.beneficiary.bank_account, account_type="01")))
    result = generate(replace(remittance, payments=(current, savings)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][224:226] == "CC" and rows[4][224:226] == "PP"


def test_savings_ted_preserves_retention_and_segment_five(remittance, retention, segment5):
    payment = _savings(remittance)
    entry = BradescoSegment5Payment(BradescoRetentionPayment(payment, (retention,)), segment5)
    result = generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[13] for row in rows[2:-2]] == ["A", "B", "C", "5"]
    assert rows[2][224:226] == "PP" and rows[-2][17:23] == "000006"


def test_unsupported_ispb_or_zero_compe_cannot_be_silently_discarded(remittance):
    payment = _savings(remittance)
    zero_bank = replace(payment, beneficiary=replace(payment.beneficiary,
                        bank_account=replace(payment.beneficiary.bank_account, bank_code="000")))
    for invalid, field in ((replace(payment, ispb="12345678"), "ispb"), (zero_bank, "bank_code")):
        result = generate(replace(remittance, payments=(invalid,)))
        assert result.content is None and result.errors[0].field == field
    current = replace(payment, ispb="12345678", beneficiary=replace(payment.beneficiary,
                      bank_account=replace(payment.beneficiary.bank_account, account_type="01")))
    result = generate(replace(remittance, payments=(current,)))
    assert result.content is None and result.errors[0].field == "ispb"


def test_return_exposes_pp_without_automatic_settlement():
    ted = change(change(a(), 18, "018001"), 220, "00010CC")
    current = read(ted, b(), form="03")
    savings = read(change(ted, 225, "PP"), b(), form="03")
    assert current.is_settled and current.purpose_complement == "CC"
    assert not savings.is_settled and savings.purpose_complement == "PP"
