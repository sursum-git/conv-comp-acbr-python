from decimal import Decimal

import pytest

from pagfor import parse_bb_boleto_return
from test_pagfor_bb_boleto_tax_return import boleto, contents, lot


# Todos os vetores têm DV válido. O valor nominal no segmento J é 125,45;
# após desconto e acréscimo, o valor efetivamente pago é 123,45.
@pytest.mark.parametrize("form,barcode,settled", [
    ("30", "00193000000000000001234567890123456789012345", True),
    ("30", "00195000000000125451234567890123456789012345", True),
    ("30", "00192000000000125461234567890123456789012345", False),
    ("30", "00194000000000123451234567890123456789012345", False),
    ("31", "34191000000000000001234567890123456789012345", True),
    ("31", "34193000000000125451234567890123456789012345", True),
    ("31", "34191000000000125461234567890123456789012345", False),
    ("31", "34192000000000123451234567890123456789012345", False),
])
def test_barcode_amount_must_match_title_amount_when_fixed(form, barcode, settled):
    row = boleto()[:17] + barcode.encode("ascii") + boleto()[61:]
    item = parse_bb_boleto_return(contents(lot(row, form=form))).batches[0].payments[0]
    assert item.barcode == barcode
    assert item.title_amount == Decimal("125.45")
    assert item.payment_amount == Decimal("123.45")
    assert item.is_settled is settled
