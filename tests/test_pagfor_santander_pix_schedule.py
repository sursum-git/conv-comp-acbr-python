from dataclasses import replace

import pytest

from pagfor import SantanderPagForGenerator, SantanderScheduleInstruction, SantanderStaticQrPixPayment
from test_pagfor_santander import boleto, qr, remittance
from test_pagfor_santander_cash import cash
from test_pagfor_santander_order_payment import order_payment
from test_pagfor_santander_static_qr_pix import pix, static_qr_payment_account


@pytest.mark.parametrize("kind", ("key", "bank", "static", "static_account", "dynamic"))
@pytest.mark.parametrize("action,movement", (("block", "510"), ("unblock", "511")))
def test_pix_maintenance_preserves_original_records(remittance, qr, kind, action, movement):
    original_pix = pix(remittance)
    options = {
        "key": original_pix,
        "bank": replace(original_pix, pix_key=None),
        "static": SantanderStaticQrPixPayment(pix(remittance, txid="12345")),
        "static_account": static_qr_payment_account(remittance),
        "dynamic": qr,
    }
    original_payment = options[kind]
    generator = SantanderPagForGenerator()
    original = generator.generate(replace(remittance, payments=(original_payment,)))
    assert not original.errors
    entry = SantanderScheduleInstruction(original_payment, "BANK-PIX-1", action, pix_maintenance_profile="structural")
    result = generator.generate(replace(remittance, payments=(entry,)))
    assert not result.errors
    before, after = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    number = 202 if kind == "dynamic" else 134
    assert after[2] == before[2][:14] + movement + before[2][17:number] + "BANK-PIX-1".ljust(20) + before[2][number + 20:]
    assert after[:2] + after[3:] == before[:2] + before[3:]


def test_pix_qr_maintenance_preserves_alphanumeric_cnpj_j52(remittance, qr):
    payment = replace(qr, payer=replace(qr.payer, tax_id="12ABC34501DE35"),
                      beneficiary=replace(qr.beneficiary, tax_id="23DEF45602FG42"))
    generator = SantanderPagForGenerator()
    initial = generator.generate(replace(remittance, payments=(payment,)))
    entry = SantanderScheduleInstruction(payment, "BANK-1", "block", pix_maintenance_profile="structural")
    blocked = generator.generate(replace(remittance, payments=(entry,)))

    assert not initial.errors and not blocked.errors
    assert initial.content.decode("ascii").splitlines()[3] == blocked.content.decode("ascii").splitlines()[3]
    cancel = replace(entry, action="cancel")
    assert generator.generate(replace(remittance, payments=(cancel,))).errors[0].field == "action"


def test_pix_maintenance_requires_opt_in_and_rejects_cancel_and_duplicate(remittance):
    payment = pix(remittance)
    generator = SantanderPagForGenerator()
    entry = SantanderScheduleInstruction(payment, "BANK-PIX-1", "block")
    assert generator.generate(replace(remittance, payments=(entry,))).errors[0].field == "original_payment"
    entry = replace(entry, pix_maintenance_profile="structural")
    assert generator.generate(replace(remittance, payments=(replace(entry, action="cancel"),))).errors[0].field == "action"
    assert generator.generate(replace(remittance, payments=(entry, entry))).errors[0].field == "our_number"


def test_pix_maintenance_supports_multilote_atomically(remittance):
    item = pix(remittance)
    generator = SantanderPagForGenerator()
    good = SantanderScheduleInstruction(item, "BANK-1", "block", pix_maintenance_profile="structural")
    bad = SantanderScheduleInstruction(item, "BANK-2", "cancel", pix_maintenance_profile="structural")
    first = replace(remittance, payments=(good,))
    second = replace(remittance, payments=(bad,))
    assert generator.generate_batches((first, second)).content is None
    result = generator.generate_batches((first, replace(second, payments=(replace(bad, action="unblock"),))))
    assert not result.errors
    details = [row for row in result.content.decode("ascii").splitlines() if row[7] == "3" and row[13] == "A"]
    assert [row[14:17] for row in details] == ["510", "511"]


def test_pix_profile_is_not_ignored_for_order_cash_or_payroll(remittance, order_payment):
    generator = SantanderPagForGenerator()
    account = remittance.payments[0]
    for payment, method in ((order_payment, generator.generate), (cash(order_payment), generator.generate),
                            (account, generator.generate_payroll_maintenance)):
        entry = SantanderScheduleInstruction(payment, "BANK-1", "block", pix_maintenance_profile="structural")
        result = method(replace(remittance, payments=(entry,)))
        assert result.content is None and result.errors[0].field == "pix_maintenance_profile"
