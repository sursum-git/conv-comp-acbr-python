"""Mensagem BB em A sem alterar o pagamento ou seus complementos."""

from dataclasses import replace
from decimal import Decimal

import pytest

import pagfor
from test_pagfor_banco_do_brasil import remittance
from test_pagfor_bb_payroll import employee
from test_pagfor_bb_judicial import judicial
from test_pagfor_bb_pix_transfer import pix
from test_pagfor_bb_supplier_b import rich


def _lines(result):
    assert not result.errors
    return result.content.decode("ascii").splitlines()


def test_ted_message_preserves_b_c_and_financial_totals(remittance, rich):
    payment, segment = rich
    entry = pagfor.BBRetentionPayment(
        pagfor.AcbrSupplierSegmentBPayment(payment, (segment,)),
        (pagfor.Cnab240Retention(income_tax=Decimal("1.23")),),
    )
    generator = pagfor.PagForGenerator()
    plain = _lines(generator.generate(replace(remittance, payments=(entry,))))
    wrapped = pagfor.BBAccountMessagePayment(entry, "Pagamento da fatura")
    rows = _lines(generator.generate(replace(remittance, payments=(wrapped,))))
    assert rows[2][177:217] == "Pagamento da fatura".ljust(40)
    assert rows[2][:177] == plain[2][:177] and rows[2][217:] == plain[2][217:]
    assert rows[3:] == plain[3:]


def test_payroll_savings_and_cancellation_preserve_savings_marker(remittance):
    payment = employee(remittance, kind="03", optional_b=True)
    generator = pagfor.PagForGenerator()
    wrapped = pagfor.BBAccountMessagePayment(payment, "DEZEMBRO")
    inclusion = _lines(generator.generate_payroll(replace(remittance, payments=(wrapped,))))
    assert inclusion[2][177:217] == "11" + "DEZEMBRO".ljust(38)
    cancellation = pagfor.BBAccountMessagePayment(pagfor.BBAccountScheduleCancellation(payment), "DEZEMBRO")
    rows = _lines(generator.generate_payroll_cancellation(replace(remittance, payments=(cancellation,))))
    assert rows[2][14:17] == "999" and rows[2][177:217] == inclusion[2][177:217]
    assert rows[3][13] == "B"


@pytest.mark.parametrize("message", ["11 RESERVADO", "x" * 41, "", "mensagem\nextra", "crédito"])
def test_invalid_or_reserved_message_is_rejected_atomically(remittance, message):
    wrapped = pagfor.BBAccountMessagePayment(remittance.payments[0], message)
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(wrapped,)))
    assert result.content is None and result.errors[0].field == "message"


def test_wrapper_rejects_non_account_and_preserves_multilot(remittance):
    account = remittance.payments[0]
    invalid = pagfor.BBAccountMessagePayment(object(), "teste")
    result = pagfor.PagForGenerator().generate(replace(remittance, payments=(invalid,)))
    assert result.content is None
    wrapped = replace(remittance, payments=(pagfor.BBAccountMessagePayment(account, "COMPLEMENTO"),))
    result = pagfor.PagForGenerator().generate_batches((wrapped, remittance))
    rows = _lines(result)
    assert rows[2][177:217] == "COMPLEMENTO".ljust(40)
    assert rows[5][177:217] == " " * 40


def test_message_preserves_explicit_ted_and_its_cancellation(remittance):
    payment = pagfor.BBTedPayment(remittance.payments[0], "41")
    generator = pagfor.PagForGenerator()
    wrapped = pagfor.BBAccountMessagePayment(payment, "REFERENCIA")
    rows = _lines(generator.generate(replace(remittance, payments=(wrapped,))))
    assert rows[1][11:13] == "41" and rows[2][177:217] == "REFERENCIA".ljust(40)
    wrapped = pagfor.BBAccountMessagePayment(pagfor.BBAccountScheduleCancellation(payment), "REFERENCIA")
    rows = _lines(generator.generate(replace(remittance, payments=(wrapped,))))
    assert rows[2][14:17] == "999" and rows[2][177:217] == "REFERENCIA".ljust(40)


def test_message_does_not_overwrite_pix_or_judicial_identification(remittance):
    generator = pagfor.PagForGenerator()
    for payment in (pix("a@example.com"), judicial(remittance)):
        wrapped = pagfor.BBAccountMessagePayment(payment, "NAO PERDER")
        result = generator.generate(replace(remittance, payments=(wrapped,)))
        assert result.content is None and result.errors[0].field == "payment"
