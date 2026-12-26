from decimal import Decimal

import pytest

from pagfor import parse_bb_boleto_return
from test_pagfor_bb_boleto_tax_return import boleto, contents, lot


# Somas manuais do módulo 11, com pesos 2 a 9 da direita para a esquerda,
# excluindo a quinta posição: 561, 551, 591, 666, 615 e 690.
# Os exemplos com restos 0, 1 e 10 têm dígito geral 1.
@pytest.mark.parametrize("form,barcode", [
    ("30", "00191000000000000001234567890123456789010007"),  # resto 0
    ("30", "00191000000000000001234567890123456789010002"),  # resto 1
    ("30", "00193000000000000001234567890123456789012345"),
    ("30", "00195000000000125451234567890123456789012345"),
    ("31", "34191000000000000001234567890123456789012345"),
    ("31", "34193000000000125451234567890123456789012345"),
])
@pytest.mark.parametrize("valid_dv", [True, False])
def test_bb_boleto_general_barcode_digit_controls_settlement(form, barcode, valid_dv):
    # O fator é 0000 e o valor codificado pode ser zero ou positivo.
    # O registro J tem título de 125,45, desconto de 3,00 e acréscimo de 1,00.
    if not valid_dv:
        barcode = barcode[:4] + ("2" if barcode[4] != "2" else "3") + barcode[5:]
    row = boleto()[:17] + barcode.encode("ascii") + boleto()[61:]
    payment = parse_bb_boleto_return(
        contents(lot(row, form=form), stage="PROCESSAMEN")
    ).batches[0].payments[0]

    assert payment.barcode == barcode
    assert payment.title_amount == Decimal("125.45")
    assert payment.discount == Decimal("3.00")
    assert payment.addition == Decimal("1.00")
    assert payment.payment_amount == Decimal("123.45")
    assert payment.is_settled is valid_dv
