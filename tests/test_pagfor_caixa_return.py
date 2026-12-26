import pagfor
import pytest

from test_pagfor_caixa_account_return import a, b, batch as account_batch, change
from test_pagfor_caixa_boleto_return import batch as boleto_batch, j, j52, pix_j52
from test_pagfor_caixa_concession_return import batch as concession_batch, content, o, z
from test_pagfor_caixa_payroll_return import a as salary_a, b as salary_b, batch as salary_batch, content as salary_content
from test_pagfor_caixa_order_return import a as order_a, b as order_b, batch as order_batch
from test_pagfor_caixa_tax_return import n as tax_n


def test_financial_return_preserves_lot_order_and_existing_settlement():
    account = account_batch(a(), b())
    boleto = boleto_batch(j(lot=2, p183="000029"), j52(lot=2), z(3, lot=2), lot=2)
    concession = concession_batch(o(lot=3), z(lot=3, protocol="0" * 5 + "2" * 20), lot=3)
    result = pagfor.parse_caixa_return(content(account, boleto, concession), production=True)
    assert result.batch_types == ("account", "boleto", "concession")
    assert [batch.number for batch in result.batches] == [1, 2, 3]
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True, True]
    assert not any(batch.payments[0].is_settled for batch in pagfor.parse_caixa_return(content(account, boleto, concession)).batches)


def test_cross_family_duplicate_reference_blocks_settlement_without_account_z():
    account = account_batch(a(), b())
    boleto = boleto_batch(j(lot=2), j52(lot=2), z(3, lot=2), lot=2)
    result = pagfor.parse_caixa_return(content(account, boleto), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_cross_family_duplicate_protocol_blocks_settlement():
    account = account_batch(a(), b())
    boleto = boleto_batch(j(lot=2, p183="000029"), j52(lot=2), z(3, lot=2), lot=2)
    concession = concession_batch(o(lot=3), z(lot=3), lot=3)
    result = pagfor.parse_caixa_return(content(account, boleto, concession), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, False]


def test_pix_return_is_exclusive_and_never_settled():
    qr = boleto_batch(j(p18="0" * 44), pix_j52(), form="47")
    result = pagfor.parse_caixa_return(content(qr, reserved="PIX"), production=True)
    assert result.batch_types == ("boleto",)
    assert result.batches[0].payments[0].pix_j52 is not None
    assert not result.batches[0].payments[0].is_settled
    account = account_batch(a(), b(), number=2)
    with pytest.raises(ValueError):
        pagfor.parse_caixa_return(content(qr, account, reserved="PIX"), production=True)


def test_salary_reuses_strict_controls_and_stays_for_review():
    salary = salary_batch(salary_a(), salary_b())
    result = pagfor.parse_caixa_return(salary_content(salary), production=True)
    assert result.batch_types == ("payroll",)
    assert not result.batches[0].payments[0].is_settled
    payload = salary_content(salary)
    payload = change(payload, 152, "999999")
    with pytest.raises(ValueError):
        pagfor.parse_caixa_return(payload, production=True)


def test_salary_and_order_can_coexist_with_account_but_stay_for_review():
    salary = salary_batch(salary_a(), salary_b())
    account = account_batch(a(reference="000029"), b(), number=2)
    order = order_batch(order_a(reference="000030"), order_b(), number=3)
    result = pagfor.parse_caixa_return(salary_content(salary, account, order), production=True)
    assert result.batch_types == ("payroll", "account", "order")
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, True, False]


def test_tax_fiscal_duplicate_is_checked_within_mixed_file():
    account = account_batch(a(), b())
    first = concession_batch(tax_n(lot=2, p18="29".ljust(20)), z(lot=2, protocol="0" * 5 + "1" * 20),
                             lot=2, form="16", total=12345)
    second = concession_batch(tax_n(lot=3, p18="30".ljust(20)), z(lot=3, protocol="0" * 5 + "2" * 20),
                              lot=3, form="16", total=12345)
    result = pagfor.parse_caixa_return(content(account, first, second), production=True)
    assert result.batch_types == ("account", "tax", "tax")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, False]


def test_unrecognized_batch_is_rejected():
    lot = list(account_batch(a(), b()))
    lot[0] = change(lot[0], 12, "99")
    with pytest.raises(ValueError):
        pagfor.parse_caixa_return(content(lot), production=True)
