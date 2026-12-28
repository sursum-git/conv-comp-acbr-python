import pagfor
import pytest

from test_pagfor_itau_account_return import a, change, lot as account_lot, z
from test_pagfor_itau_boleto_tax_return import GPS, batch as payment_lot, j, j52
from test_pagfor_itau_concession_return import batch as concession_lot, o
from test_pagfor_itau_payroll_return import a as payroll_a, file, lot as payroll_lot


def numbered(lot, number):
    return [change(row, 4, f"{number:04d}") for row in lot]


def receipt(code):
    return change(z(), 15, code * 64)


def mixed_lots():
    return (
        account_lot(a(), receipt("A")),
        payroll_lot(payroll_a(number=2), number=2),
        numbered(payment_lot(j(), j52(), receipt("B")), 3),
        numbered(concession_lot(o(), receipt("C")), 4),
        numbered(payment_lot(GPS, receipt("D"), form="17", totals=(12000, 200, 145, 12345)), 5),
    )


def test_reads_mixed_return_in_order_and_distinguishes_modalities():
    result = pagfor.parse_itau_return(file(*mixed_lots()), production=True)
    assert isinstance(result, pagfor.ItauReturn)
    assert result.batch_types == ("account", "payroll", "boleto", "concession", "tax")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, True, True, True]
    assert not any(batch.payments[0].is_settled for batch in pagfor.parse_itau_return(file(*mixed_lots())).batches)
    assert not any(batch.payments[0].is_settled for batch in
                   pagfor.parse_itau_return(file(*mixed_lots(), version="081"), production=True).batches)


def test_duplicate_authentication_in_different_modalities_requires_review():
    account = account_lot(a(), receipt("A"))
    boleto = numbered(payment_lot(j(), j52(), receipt("A")), 2)
    result = pagfor.parse_itau_return(file(account, boleto), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_duplicate_bank_number_across_account_lots_requires_review():
    first = account_lot(a(), receipt("A"))
    second = account_lot(a(number=2), numbered([receipt("B")], 2)[0], number=2)
    result = pagfor.parse_itau_return(file(first, second), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_pix_qr_mixed_with_ordinary_lots_stays_for_review():
    account = account_lot(a(), receipt("A"))
    qr = change(j52(), 132, "pix.example.com/qr/123".ljust(77) + "TXID".ljust(32))
    boleto = numbered(payment_lot(j("0" * 44), qr, form="47"), 2)
    result = pagfor.parse_itau_return(file(account, boleto), production=True)
    assert result.batch_types == ("account", "boleto")
    assert not any(batch.payments[0].is_settled for batch in result.batches)


def test_unknown_form_and_dda_require_their_own_unsupported_or_dedicated_routes():
    with pytest.raises(ValueError, match="não suportado"):
        pagfor.parse_itau_return(file(account_lot(a(), form="46")), production=True)
    with pytest.raises(ValueError, match="parse_itau_dda_return"):
        pagfor.parse_itau_return(file(account_lot(a()), version="084"))


def test_invalid_later_batch_is_rejected_atomically():
    account, _, boleto, *_ = mixed_lots()
    boleto = numbered(boleto, 2)
    boleto[0] = change(boleto[0], 10, "99")
    with pytest.raises(ValueError, match="não suportado"):
        pagfor.parse_itau_return(file(account, boleto), production=True)
