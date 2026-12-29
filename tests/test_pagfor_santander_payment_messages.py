"""Mensagem individual G016 em remessas e retornos Santander."""

from dataclasses import replace

import pagfor
import pytest

from test_pagfor_santander import boleto, pix_transfer, remittance  # noqa: F401
from test_pagfor_santander_account_return import detail, make_batch, make_file
from test_pagfor_santander_order_payment import order_payment, remittance as order_remittance  # noqa: F401


def test_account_message_changes_only_its_segment_a(remittance):
    generator = pagfor.SantanderPagForGenerator()
    before = generator.generate(remittance)
    after = generator.generate(remittance, payment_messages=("Nota de pagamento",))
    assert not before.errors and not after.errors
    original, actual = before.content.splitlines(), after.content.splitlines()
    assert actual[:2] == original[:2] and actual[3:] == original[3:]
    assert actual[2][:177] == original[2][:177] and actual[2][217:] == original[2][217:]
    assert actual[2][177:217] == b"NOTA DE PAGAMENTO".ljust(40)
    assert generator.generate(remittance, payment_messages=(None,)).content == before.content


def test_pix_preserves_its_segment_b_message(remittance):
    payment = replace(pix_transfer(remittance), message="Mensagem Pix")
    result = pagfor.SantanderPagForGenerator().generate(
        replace(remittance, payments=(payment,)), payment_messages=("Mensagem do aviso",),
    )
    assert not result.errors
    a, b = result.content.splitlines()[2:4]
    assert a[177:217] == b"MENSAGEM DO AVISO".ljust(40)
    assert b[67:127].rstrip() == b"Mensagem Pix"


def test_mixed_lots_apply_messages_by_payment_and_validate_atomically(remittance, boleto):
    generator = pagfor.SantanderPagForGenerator()
    batches = (remittance, replace(remittance, payments=(boleto,)))
    result = generator.generate_batches(batches, payment_messages=(("Primeiro",), None))
    assert not result.errors
    rows = result.content.splitlines()
    assert rows[2][177:217] == b"PRIMEIRO".ljust(40)
    result = generator.generate_batches(batches, payment_messages=(("Primeiro",), ("Sem A",)))
    assert result.content is None and result.errors[0].field == "payment_messages"
    result = generator.generate_batches(batches, payment_messages=(("Primeiro",),))
    assert result.content is None and result.errors[0].field == "payment_messages"


def test_rejects_overwrite_and_invalid_message(remittance, order_remittance, order_payment):
    generator = pagfor.SantanderPagForGenerator()
    order = replace(order_remittance, payments=(order_payment,))
    result = generator.generate(order, payment_messages=("Outra mensagem",))
    assert result.content is None and result.errors[0].field == "payment_messages"
    for messages in (("X" * 41,), ("A", "B"), "texto"):
        result = generator.generate(remittance, payment_messages=messages)
        assert result.content is None and result.errors[0].field == "payment_messages"


def test_account_return_exposes_information_without_changing_settlement():
    row = detail(p178="AVISO AO FAVORECIDO".ljust(40))
    result = pagfor.parse_santander_account_return(make_file(make_batch(row)), production=True)
    payment, = result.batches[0].payments
    assert payment.information_2 == "AVISO AO FAVORECIDO" and payment.is_settled

@pytest.mark.parametrize("parser", [pagfor.parse_santander_account_return, pagfor.parse_santander_return])
def test_ted_free_message_with_jud_prefix_is_preserved_without_false_judicial_classification(parser):
    from pagfor_bb_return_fixtures import record

    receiver = record((1, "0330001300002B"), (18, "212345678000195"))
    ordinary = detail(p18="018001", p178="PAGAMENTO NORMAL".ljust(40))
    baseline = parser(make_file(make_batch(ordinary, receiver, form="03")), production=True)
    assert baseline.batches[0].payments[0].is_settled
    row = detail(p18="018001", p178="JUDITE PAGAMENTO".ljust(40))
    payment = parser(make_file(make_batch(row, receiver, form="03")), production=True).batches[0].payments[0]
    assert payment.information_2 == "JUDITE PAGAMENTO"
    assert payment.judicial is None
    assert not payment.is_settled


@pytest.mark.parametrize("parser", [pagfor.parse_santander_account_return, pagfor.parse_santander_return])
@pytest.mark.parametrize("with_indicator", [False, True])
def test_judicial_ted_retains_data_only_in_judicial_field(parser, with_indicator):
    from pagfor_bb_return_fixtures import record

    information = "JUD" + "123456789012345678" + "52998224725".ljust(14) + "00000"
    a = detail(p18="018001", p178=information, p220="00012")
    rows = (a, record((1, "0330001300002B"), (18, "212345678000195"), (232, "J"))) if with_indicator else (a,)
    payment = parser(make_file(make_batch(*rows, form="03")), production=True).batches[0].payments[0]
    assert payment.judicial.raw_information == information
    assert payment.judicial.process_number == "123456789012345678"
    assert payment.information_2 == ""
    assert not payment.is_settled


def test_indicator_j_keeps_partial_judicial_return_out_of_free_message():
    from pagfor_bb_return_fixtures import record

    raw = "DADOS JUDICIAIS INCOMPLETOS".ljust(40)
    a = detail(p18="018001", p178=raw)
    b = record((1, "0330001300002B"), (18, "212345678000195"), (232, "J"))
    payment = pagfor.parse_santander_account_return(
        make_file(make_batch(a, b, form="03")), production=True,
    ).batches[0].payments[0]
    assert payment.judicial.raw_information == raw
    assert payment.information_2 == "" and not payment.is_settled
