from dataclasses import replace
from datetime import date

import pytest

from pagfor import InterPagForGenerator
from test_pagfor_inter import PIX, pix_remittance
from test_pagfor_inter_current import ACCOUNT, BOLETO, CONCESSION, current


@pytest.mark.parametrize("payment", [ACCOUNT, BOLETO, CONCESSION])
@pytest.mark.parametrize("weekend", [date(2026, 12, 19), date(2026, 12, 20)])
def test_current_non_pix_rejects_weekend_payment_atomically(payment, weekend):
    invalid = replace(payment, payment_date=weekend)
    result = current(payment, invalid)
    assert result.content is None
    assert result.errors[0].field == "payment_date"


def test_current_pix_transfer_and_pix_qr_accept_weekend():
    weekend = date(2026, 12, 19)
    transfer = InterPagForGenerator().generate(
        pix_remittance(replace(PIX, payment_date=weekend)), layout="current_107",
    )
    qr = current(replace(BOLETO, payment_date=weekend, pix_key="pix@example.com", pix_txid="TX42"))
    assert transfer.errors == qr.errors == ()
