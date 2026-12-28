from dataclasses import replace

import pytest

import pagfor
from test_pagfor_banrisul import remittance
from test_pagfor_banrisul_account_return import a, b, batch, content, z


def test_payroll_serializes_optional_purpose_and_multilot(remittance):
    first = pagfor.BanrisulPayrollPayment(remittance.payments[0], "12")
    second = pagfor.BanrisulPayrollPayment(replace(remittance.payments[0], reference="OUTRO"))
    payroll = replace(remittance, payments=(first, second))
    generator = pagfor.BanrisulPagForGenerator()
    result = generator.generate_payroll(payroll)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C3001107"
    assert [row[224:226] for row in rows if row[7] == "3" and row[13] == "A"] == ["12", "  "]
    mixed = generator.generate_batches((remittance, payroll), operations=("include", "payroll"))
    assert mixed.errors == ()
    lines = mixed.content.decode("ascii").splitlines()
    assert [row[9:11] for row in lines if row[7] == "1"] == ["20", "30"]


@pytest.mark.parametrize("purpose", ["06", "02", "00", "1", "XX"])
def test_payroll_rejects_unknown_purpose(remittance, purpose):
    item = pagfor.BanrisulPayrollPayment(remittance.payments[0], purpose)
    result = pagfor.BanrisulPagForGenerator().generate_payroll(replace(remittance, payments=(item,)))
    assert result.errors and result.errors[0].field == "purpose"


def test_payroll_return_remains_for_manual_reconciliation():
    rows = batch(a(), b(), z(3))
    original = pagfor.parse_banrisul_return(content(rows), production=True, payment_file=True)
    assert original.batches[0].payments[0].is_settled
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    data = content(rows)
    parsed = pagfor.parse_banrisul_payroll_return(data)
    assert parsed.batches[0].service == "30"
    assert not parsed.batches[0].payments[0].is_settled
    mixed = pagfor.parse_banrisul_return(data, production=True, payment_file=True)
    assert mixed.batch_types == ("payroll",)
    assert not mixed.batches[0].payments[0].is_settled
