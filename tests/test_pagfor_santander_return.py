import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_santander_account_return import detail as account_detail
from test_pagfor_santander_account_return import auth as account_auth
from test_pagfor_santander_account_return import make_batch as account_batch
from test_pagfor_santander_account_return import make_file as account_file
from test_pagfor_santander_boleto_return import COMPANY, batch as boleto_batch
from test_pagfor_santander_boleto_return import content, j, j52, z
from test_pagfor_santander_concession_return import batch as concession_batch
from test_pagfor_santander_concession_return import o
from test_pagfor_santander_tax_return import batch as tax_batch
from test_pagfor_santander_tax_return import n


def payment_batches():
    return (
        account_batch(account_detail(lot=1), lot=1),
        boleto_batch(j(lot=2), j52(lot=2), lot=2),
        tax_batch(n(lot=3), lot=3),
        concession_batch(o(lot=4), number=4),
    )


def test_reads_mixed_payment_lots_in_physical_order_with_dedicated_parser_parity():
    """Catches a route being skipped, reordered, or parsed by a different Santander contract."""
    account, boleto, tax, concession = payment_batches()
    result = pagfor.parse_santander_return(content(account, boleto, tax, concession))

    expected_payments = (
        pagfor.parse_santander_account_return(content(account)).batches[0].payments,
        pagfor.parse_santander_boleto_return(content(boleto_batch(j(), j52()))).batches[0].payments,
        pagfor.parse_santander_tax_return(content(tax_batch(n()))).batches[0].payments,
        pagfor.parse_santander_concession_return(content(concession_batch(o()))).batches[0].payments,
    )
    assert isinstance(result, pagfor.SantanderReturn)
    assert tuple(type(batch) for batch in result.batches) == (
        pagfor.SantanderAccountReturnBatch,
        pagfor.SantanderBoletoReturnBatch,
        pagfor.SantanderTaxReturnBatch,
        pagfor.SantanderConcessionReturnBatch,
    )
    assert tuple(batch.payments for batch in result.batches) == expected_payments
    assert not any(payment.is_settled for batch in result.batches for payment in batch.payments)


def test_keeps_santander_boleto_duplicate_protection_across_mixed_file_batches():
    """Catches dispatcher output bypassing duplicate-barcode protection after per-lot parsing."""
    first = boleto_batch(j(lot=1), j52(lot=1), z(lot=1, seq=3), lot=1)
    second = boleto_batch(j(lot=2), j52(lot=2), z(lot=2, seq=3), lot=2)

    result = pagfor.parse_santander_return(content(first, second), production=True)

    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_preserves_dedicated_account_and_boleto_confirmation_contracts():
    """Catches the unified dispatcher weakening or over-tightening either confirmation route."""
    account = account_file(account_batch(account_detail(), account_auth()))
    boleto = content(boleto_batch(j(), j52(), z(seq=3)))

    mixed_account = pagfor.parse_santander_return(account, production=True).batches[0].payments[0]
    dedicated_account = pagfor.parse_santander_account_return(account, production=True).batches[0].payments[0]
    mixed_boleto = pagfor.parse_santander_return(boleto, production=True).batches[0].payments[0]
    dedicated_boleto = pagfor.parse_santander_boleto_return(boleto, production=True).batches[0].payments[0]

    assert mixed_account.is_settled is dedicated_account.is_settled is True
    assert mixed_boleto.is_settled is dedicated_boleto.is_settled is True


def test_dispatches_order_payment_return_for_manual_reconciliation():
    order = account_detail(p18="000033", p24="00000 " + "0" * 12 + "  ")
    receiver = record((1, "0330001300002B"), (18, "100001234567890"))

    result = pagfor.parse_santander_return(
        account_file(account_batch(order, receiver, account_auth(3), form="10")), production=True,
    )

    batch, = result.batches
    payment, = batch.payments
    assert isinstance(batch, pagfor.SantanderAccountReturnBatch)
    assert batch.form == "10" and payment.authentication.sequence == 3
    assert not payment.is_settled


def test_settles_confirmed_account_and_boleto_lots_in_the_same_file():
    """Catches one family confirmation contract invalidating another in a real mixed envelope."""
    account = list(account_batch(account_detail(), lot=1))
    account[0] = record((1, "03300011C2001031"), (18, COMPANY))
    boleto = boleto_batch(j(lot=2), j52(lot=2), z(lot=2, seq=3), lot=2)

    result = pagfor.parse_santander_return(content(tuple(account), boleto), production=True)

    assert tuple(type(batch) for batch in result.batches) == (
        pagfor.SantanderAccountReturnBatch,
        pagfor.SantanderBoletoReturnBatch,
    )
    assert [[payment.is_settled for payment in batch.payments] for batch in result.batches] == [[True], [True]]


@pytest.mark.parametrize("duplicated", ("code", "protocol"))
def test_duplicate_receipt_between_account_and_boleto_blocks_both(duplicated):
    account = list(account_batch(account_detail(), account_auth(), lot=1))
    account[0] = record((1, "03300011C2001031"), (18, COMPANY))
    fields = ((15, "A" * 64),) if duplicated == "code" else ((79, "0" + "P" * 24),)
    boleto = boleto_batch(j(lot=2), j52(lot=2), z(*fields, lot=2, seq=3), lot=2)

    result = pagfor.parse_santander_return(content(tuple(account), boleto), production=True)

    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_missing_receipt_is_not_a_duplicate_between_account_and_boleto():
    account = list(account_batch(account_detail(), lot=1))
    account[0] = record((1, "03300011C2001031"), (18, COMPANY))
    boleto = boleto_batch(j(lot=2), j52(lot=2), z(lot=2, seq=3), lot=2)

    result = pagfor.parse_santander_return(content(tuple(account), boleto), production=True)

    assert result.batches[0].payments[0].authentication is None
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True]


def test_zeroed_protocol_is_not_a_duplicate_for_distinct_account_receipts():
    lots = []
    for number in (1, 2):
        detail = account_detail(lot=number, p135=f"BANCO-{number}".ljust(20))
        receipt_code = "RECIBO" if number == 1 else "0RECIBO"
        receipt = record((1, f"033{number:04d}300002Z"), (15, receipt_code.ljust(64)),
                         (79, "0" * 25), (231, "00"))
        account = list(account_batch(detail, receipt, lot=number))
        account[0] = record((1, f"033{number:04d}1C2001031"), (18, COMPANY))
        lots.append(tuple(account))

    result = pagfor.parse_santander_return(content(*lots), production=True)

    assert [batch.payments[0].is_settled for batch in result.batches] == [True, True]


def test_dispatches_acbr_n3_as_a_manual_santander_tax_lot():
    result = pagfor.parse_santander_return(content(tax_batch(n(form="18"), z(seq=2), form="18")), production=True)

    batch, = result.batches
    payment, = batch.payments
    assert isinstance(batch, pagfor.SantanderTaxReturnBatch)
    assert payment.tax_type == "18" and payment.gross_revenue is not None
    assert not payment.is_settled


@pytest.mark.parametrize("form", ("22", "23", "24"))
def test_dispatches_gare_sp_as_manual_santander_tax_lot(form):
    result = pagfor.parse_santander_return(content(tax_batch(n(form=form), z(seq=2), form=form)), production=True)

    returned_batch, = result.batches
    payment, = returned_batch.payments
    assert isinstance(returned_batch, pagfor.SantanderTaxReturnBatch)
    assert returned_batch.form == form and payment.tax_type == form
    assert not payment.is_settled


def test_rejects_an_invalid_later_financial_lot_without_returning_partial_batches():
    """Catches a valid first route hiding an unsupported route later in the same file."""
    account, boleto, tax, concession = payment_batches()
    invalid_tax = list(tax)
    invalid_tax[0] = record((1, "03300031C2219030"))

    with pytest.raises(ValueError, match="não é um retorno financeiro Santander suportado"):
        pagfor.parse_santander_return(content(account, boleto, invalid_tax, concession))


def test_rejects_dda_capture_with_the_dedicated_parser_guidance():
    """Catches I/03/020 DDA being silently treated as a payment-return lot."""
    dda_batch = (
        record((1, "03300011I03  020")),
        record((1, "03300015"), (18, "000002000000000000000000000000000000")),
    )

    with pytest.raises(ValueError, match="parse_santander_dda_return"):
        pagfor.parse_santander_return(content(dda_batch))
