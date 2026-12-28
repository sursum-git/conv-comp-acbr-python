"""TED para poupança externa e CNPJ alfanumérico em QR Pix Sicoob."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_sicoob import boleto, external, generate, remittance
from test_pagfor_sicoob_account_return import a, b, payment


@pytest.mark.parametrize(("same_owner", "form"), [(False, "41"), (True, "43")])
def test_ted_savings_records_purpose_and_total(remittance, same_owner, form):
    original, = remittance.payments
    ted = external(original, "TED", "018", "00010")
    beneficiary = replace(ted.beneficiary,
                          tax_id=remittance.company.tax_id if same_owner else ted.beneficiary.tax_id,
                          bank_account=replace(ted.beneficiary.bank_account, account_type="03"))
    ted = replace(ted, beneficiary=beneficiary)
    result = generate(replace(remittance, payments=(ted,)))
    assert not result.errors
    _, batch, detail, identification, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "045"
    assert detail[17:23] == "018341"
    assert detail[219:226] == "00010PP"
    assert identification[13] == "B"
    assert subtotal[17:41] == "000004" + f"{2513:018d}"
    assert trailer[17:29] == "000001000006"


def test_savings_doc_is_not_represented_as_ted(remittance):
    original, = remittance.payments
    doc = external(original, "DOC", "700", "07")
    doc = replace(doc, beneficiary=replace(doc.beneficiary,
                  bank_account=replace(doc.beneficiary.bank_account, account_type="03")))
    result = generate(replace(remittance, payments=(doc,)))
    assert result.content is None and result.errors[0].field == "account_type"


def test_savings_return_preserves_purpose_without_automatic_settlement():
    standard = payment(a((18, "018341"), (220, "00010")), b(), form="41")
    item = payment(a((18, "018341"), (220, "00010"), (225, "PP")), b(), form="41")
    assert standard.is_settled
    assert item.purpose_complement == "PP"
    assert not item.is_settled


@pytest.mark.parametrize("key", ["pix@example.com", "34GHI56703JK53"])
def test_pix_qr_accepts_alphanumeric_parties_without_changing_key(remittance, boleto, key):
    company_id, payer_id, recipient_id = "12ABC34501DE35", "23DEF45602FG42", "34GHI56703JK53"
    entry = replace(boleto, payer=pagfor.IdentifiedParty("Pagador", payer_id),
                    beneficiary=pagfor.IdentifiedParty("Beneficiario", recipient_id),
                    pix_key=key, pix_txid="TX123")
    result = generate(replace(remittance, company=replace(remittance.company, tax_id=company_id), payments=(entry,)))
    assert not result.errors
    header, batch, _, j52, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "2" + company_id
    assert j52[19:35] == "20" + payer_id
    assert j52[75:91] == "20" + recipient_id
    assert j52[131:210] == key.ljust(79) and j52[210:240] == "TX123".ljust(30)
