"""Pagamento com autenticação Bradesco em compatibilidade estrutural ACBr."""

from dataclasses import fields, replace

import pagfor
import pytest

from test_pagfor_bradesco_order_payment import generate, order_payment, remittance
from test_pagfor_bradesco_account_return import a, b, batch, content
from test_pagfor_bradesco import retention


@pytest.fixture
def authenticated(order_payment):
    return pagfor.BradescoAuthenticatedPayment(**{
        field.name: getattr(order_payment, field.name) for field in fields(order_payment)
    })


def test_form_20_keeps_explicit_a_b_c_and_optional_segment_5(remittance, authenticated, retention):
    detail5 = pagfor.BradescoSegment5(debit_list="1")
    item = pagfor.BradescoSegment5Payment(pagfor.BradescoRetentionPayment(authenticated, (retention,)), detail5)
    result = generate(replace(remittance, payments=(item,)))
    assert not result.errors
    _, head, a_row, b_row, c_row, five, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert head[8:16] == "C2020045"
    assert [row[8:14] for row in (a_row, b_row, c_row, five)] == ["00001A", "00002B", "00003C", "000045"]
    assert a_row[17:23] == "000237" and a_row[73:93] == "OP-BRAD-01".ljust(20)
    assert b_row[17:32] == "1" + "52998224725".zfill(14)
    assert subtotal[17:41] == "000006000000000000002513"
    assert trailer[17:29] == "000001000008"


def test_maintenance_and_multilot_keep_form_20(remittance, authenticated, order_payment):
    instruction = pagfor.BradescoScheduleInstruction(authenticated, "BANCO-1", "cancel")
    generator = pagfor.BradescoPagForGenerator()
    result = generator.generate(replace(remittance, payments=(instruction,)))
    assert not result.errors
    _, head, a_row, _, _ = result.content.decode("ascii").splitlines()
    assert head[8:16] == "C2020045" and a_row[14:17] == "999"
    assert a_row[134:154] == "BANCO-1".ljust(20)
    result = generator.generate_batches((replace(remittance, payments=(authenticated,)),
                                         replace(remittance, payments=(order_payment,))))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][11:13] == "20" and rows[5][11:13] == "10"


def test_mixed_forms_are_rejected_without_partial_content(remittance, authenticated, order_payment):
    result = generate(replace(remittance, payments=(authenticated, order_payment)))
    assert result.content is None and result.errors[0].field == "payments"
    first = pagfor.BradescoScheduleInstruction(authenticated, "NUM1", "cancel")
    second = pagfor.BradescoScheduleInstruction(order_payment, "NUM2", "cancel")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors[0].field == "payments"


def test_rich_b_for_authentication_is_not_silently_discarded(remittance, authenticated, retention):
    rich = pagfor.AcbrSupplierSegmentBPayment(authenticated, ())
    entry = pagfor.BradescoRetentionPayment(rich, (retention,))
    result = generate(replace(remittance, payments=(entry,)))
    assert result.content is None and result.errors[0].field == "payment"


def test_return_form_20_is_for_review_in_specific_and_mixed_reader():
    data = content(batch(a(), b(), form="20"))
    single = pagfor.parse_bradesco_account_return(data, production=True)
    mixed = pagfor.parse_bradesco_return(data, production=True)
    for result in (single, mixed):
        assert result.batches[0].form == "20"
        assert result.batches[0].payments[0].payer_reference == "000EmpresaDoc"
        assert not result.batches[0].payments[0].is_settled
