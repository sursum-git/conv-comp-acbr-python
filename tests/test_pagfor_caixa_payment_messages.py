from dataclasses import replace

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator, CaixaRetentionPayment
from test_pagfor_caixa import judicial_deposit, remittance, retention


def generator():
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T"))


def test_messages_follow_each_account_payment_with_extra_segments(remittance, retention):
    payment = remittance.payments[0]
    lot = replace(remittance, payments=(CaixaRetentionPayment(payment, (retention,)),
                                        replace(payment, reference="29")))
    plain = generator().generate(lot)
    result = generator().generate(lot, payment_messages=("Pagamento NF 123", "Segundo"))
    assert not result.errors
    before = plain.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][177:217] == "PAGAMENTO NF 123".ljust(40)
    assert rows[5][177:217] == "SEGUNDO".ljust(40)
    assert rows[2][:177] == before[2][:177] and rows[2][217:] == before[2][217:]
    assert rows[3:5] == before[3:5] and rows[-2:] == before[-2:]


def test_multilot_messages_apply_to_the_correct_batch(remittance):
    second = replace(remittance, payments=(replace(remittance.payments[0], reference="29"),))
    result = generator().generate_batches((remittance, second), payment_messages=(("UM",), ("DOIS",)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[177:217].strip() for row in rows if row[7] == "3" and row[13] == "A"] == ["UM", "DOIS"]


@pytest.mark.parametrize("messages", [("x" * 41,), (), (4,)])
def test_invalid_messages_are_rejected(remittance, messages):
    result = generator().generate(remittance, payment_messages=messages)
    assert result.content is None and result.errors[0].field == "payment_messages"


def test_judicial_identifier_is_never_overwritten(remittance, judicial_deposit):
    lot = replace(remittance, payments=(judicial_deposit,))
    assert not generator().generate(lot).errors
    result = generator().generate(lot, payment_messages=("MENSAGEM",))
    assert result.content is None and result.errors[0].field == "payment_messages"
