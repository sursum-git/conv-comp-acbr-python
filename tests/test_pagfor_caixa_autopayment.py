from dataclasses import replace

import pytest
import pagfor

from test_pagfor_caixa import boleto, concession, darf, external, remittance, retention
from test_pagfor_caixa_account_return import a, b, batch as account_batch, change
from test_pagfor_caixa_boleto_return import batch as boleto_batch, j, j52
from test_pagfor_caixa_concession_return import batch as concession_batch, content, o, z


@pytest.fixture
def autopayment(remittance):
    company = replace(remittance.company, agreement_code="001234030098")
    return replace(remittance, company=company)


def own_ted(remittance):
    payment = external(remittance.payments[0], "TED")
    return replace(payment, beneficiary=replace(payment.beneficiary, tax_id=remittance.company.tax_id))


def generator():
    return pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T"))


@pytest.mark.parametrize("kind,form", [("ted", "41"), ("boleto", "30"), ("concession", "11")])
def test_autopayment_inclusion_and_cancellation(autopayment, boleto, concession, kind, form):
    payment = {"ted": own_ted(autopayment), "boleto": boleto, "concession": concession}[kind]
    remittance = replace(autopayment, payments=(payment,))
    gen = generator()
    initial = gen.generate(remittance)
    cancel = getattr(gen, {"ted": "generate_account_cancellation", "boleto": "generate_boleto_cancellation",
                           "concession": "generate_concession_cancellation"}[kind])(
        remittance, original_agreement_code=autopayment.company.agreement_code, last_file_sequence=6)
    assert not initial.errors and not cancel.errors
    before, after = initial.content.splitlines(), cancel.content.splitlines()
    assert before[1][11:13] == form.encode() and before[1][38:40] == b"03"
    movement = b"999" if kind == "boleto" else b"900"
    assert after[2][14:17] == movement and after[-2][23:41] == b"0" * 18
    assert before[2][:14] + movement + before[2][17:] == after[2]


def test_autopayment_multilot_uses_common_agreement(autopayment, boleto, concession):
    ted = own_ted(autopayment)
    lot1 = replace(autopayment, payments=(ted,))
    lot2 = replace(autopayment, payments=(replace(boleto, payer_reference="29"),))
    lot3 = replace(autopayment, payments=(replace(concession, payer_reference="30"),))
    result = generator().generate_batches((lot1, lot2, lot3))
    assert not result.errors
    batches = [row for row in result.content.splitlines() if row[7:8] == b"1"]
    assert [row[11:13] for row in batches] == [b"41", b"30", b"11"]
    assert all(row[38:40] == b"03" for row in batches)


def test_autopayment_rejects_wrong_titular_and_ineligible_services(autopayment, boleto, darf, retention):
    ted = own_ted(autopayment)
    other = replace(ted, beneficiary=replace(ted.beneficiary, tax_id="01234567890"))
    invalid = (other, autopayment.payments[0], darf,
               pagfor.CaixaRetentionPayment(ted, (retention,)),
               replace(boleto, pix_key="https://example.com/cobv/abc", pix_txid="txid"))
    for payment in invalid:
        result = generator().generate(replace(autopayment, payments=(payment,)))
        assert result.content is None and result.errors


@pytest.mark.parametrize("kind", ["ted", "boleto", "concession"])
def test_autopayment_return_is_available_for_review_only(kind):
    if kind == "ted":
        details = account_batch(change(a(), 18, "018001"), b(), form="41")
        batch = (change(details[0], 39, "03"), *details[1:])
        reader = pagfor.parse_caixa_account_return
    elif kind == "boleto":
        batch = boleto_batch(j(), j52(), z(3), commitment="030098")
        reader = pagfor.parse_caixa_boleto_return
    else:
        batch = concession_batch(o(), z(), commitment="030098")
        reader = pagfor.parse_caixa_concession_return
    payload = content(batch)
    assert not reader(payload, production=True).batches[0].payments[0].is_settled
    assert not pagfor.parse_caixa_return(payload, production=True).batches[0].payments[0].is_settled
