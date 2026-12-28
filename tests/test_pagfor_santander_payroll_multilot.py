from dataclasses import replace

import pagfor

from test_pagfor_santander import payroll_payment, remittance
from test_pagfor_santander_payroll_return import a, b, payroll_batch, payroll_file


def batches(remittance):
    current = payroll_payment(remittance, reference="SALARIO")
    savings = payroll_payment(remittance, account_type="03", reference="FERIAS")
    return replace(remittance, payments=(current,)), replace(remittance, payments=(savings,))


def test_payroll_batches_mixes_current_and_savings_with_histories(remittance):
    current, savings = batches(remittance)
    generator = pagfor.SantanderPagForGenerator()
    assert generator.generate_payroll_batches((current,)).content == generator.generate_payroll(current).content
    result = generator.generate_payroll_batches(
        (current, savings), credit_history_codes=({"SALARIO": "2007"}, {"FERIAS": "0087"}),
    )
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C3001031" and rows[5][7:16] == "1C3005031"
    assert [row[3:7] for row in rows[1:-1]] == ["0001"] * 4 + ["0002"] * 4
    assert (rows[3][225:230], rows[7][225:230]) == ("02007", "00087")
    assert rows[4][17:41] == rows[8][17:41] == "000004" + "0" * 14 + "2513"
    assert rows[-1][17:29] == "000002000010"


def test_payroll_maintenance_batches_and_duplicate_bank_number(remittance):
    current, savings = batches(remittance)
    first = pagfor.SantanderScheduleInstruction(current.payments[0], "NOSSO-1", "block")
    second = pagfor.SantanderScheduleInstruction(savings.payments[0], "NOSSO-2", "unblock")
    first_lot = replace(current, payments=(first,))
    second_lot = replace(savings, payments=(second,))
    generator = pagfor.SantanderPagForGenerator()
    assert (generator.generate_payroll_maintenance_batches((first_lot,)).content
            == generator.generate_payroll_maintenance(first_lot).content)
    result = generator.generate_payroll_maintenance_batches((first_lot, second_lot))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert (rows[2][14:17], rows[6][14:17]) == ("510", "511")
    assert (rows[2][134:154].strip(), rows[6][134:154].strip()) == ("NOSSO-1", "NOSSO-2")
    duplicate = replace(second_lot, payments=(replace(second, our_number="NOSSO-1"),))
    result = generator.generate_payroll_maintenance_batches((first_lot, duplicate))
    assert result.content is None and result.errors[0].field == "our_number"


def test_payroll_batches_reject_different_context_and_invalid_histories(remittance):
    current, savings = batches(remittance)
    generator = pagfor.SantanderPagForGenerator()
    for result, field in (
        (generator.generate_payroll_batches((current, replace(savings, sequence=current.sequence + 1)),), "sequence"),
        (generator.generate_payroll_batches((current, savings), credit_history_codes=({},)), "credit_history_codes"),
        (generator.generate_payroll_batches((current, savings), credit_history_codes=({}, {"OUTRO": "2007"})), "credit_history_codes"),
        (generator.generate_payroll_batches((current, replace(savings, test_mode=True))), "test_mode"),
    ):
        assert result.content is None and result.errors[0].field == field


def test_payroll_return_accepts_multiple_batches_for_manual_review():
    content = payroll_file(
        payroll_batch(a(lot=1), b(lot=1), lot=1),
        payroll_batch(a(lot=2), b(lot=2), lot=2, form="05"),
    )
    for result in (pagfor.parse_santander_payroll_return(content, production=True),
                   pagfor.parse_santander_return(content, production=True)):
        assert [batch.form for batch in result.batches] == ["01", "05"]
        assert all(not batch.payments[0].is_settled for batch in result.batches)
