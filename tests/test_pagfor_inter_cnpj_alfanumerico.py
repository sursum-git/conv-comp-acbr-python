from dataclasses import replace

import pytest

import pagfor
from pagfor import IdentifiedParty
from test_pagfor_inter import ACCOUNT, BOLETO, concession, gps, remittance


COMPANY_ID = "12ABC34501DE35"
BENEFICIARY_ID = "12DEF34501AB35"


@pytest.mark.parametrize("kind", ["account", "boleto", "qr", "concession", "tax"])
def test_legacy_company_and_parties_accept_alphanumeric_cnpj(kind):
    account = replace(ACCOUNT, beneficiary=replace(ACCOUNT.beneficiary, tax_id=BENEFICIARY_ID))
    boleto = replace(BOLETO, payer=IdentifiedParty("PAGADOR", COMPANY_ID),
                     beneficiary=IdentifiedParty("BENEFICIARIO", BENEFICIARY_ID))
    if kind == "qr":
        boleto = replace(boleto, pix_key="pix.exemplo.com/cobranca/123", pix_txid="TXID-123")
    payment = {"account": account, "boleto": boleto, "qr": boleto,
               "concession": concession(), "tax": gps()}[kind]
    envelope = remittance(payment)
    envelope = replace(envelope, company=replace(envelope.company, tax_id=COMPANY_ID))
    options = {"tax_profile": "acbr_compatibility"} if kind == "tax" else {}
    result = pagfor.InterPagForGenerator().generate(envelope, **options)
    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[0][18:32] == rows[1][18:32] == COMPANY_ID.encode()
    if kind == "account":
        assert rows[3][17:32] == ("2" + BENEFICIARY_ID).encode()
    if kind in ("boleto", "qr"):
        j52s = [row for row in rows if row[13:14] == b"J" and row[17:19] == b"52"]
        assert len(j52s) == (2 if kind == "qr" else 1)
        for row in j52s:
            assert row[19:35] == ("20" + COMPANY_ID).encode()
            assert row[75:91] == ("20" + BENEFICIARY_ID).encode()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned = pagfor.parse_inter_legacy_return(b"\r\n".join(rows) + b"\r\n")
    assert all(not p.is_settled for batch in returned.batches for p in batch.payments)


def test_current_107_does_not_expand_account_beneficiary_identifier():
    account = replace(ACCOUNT.beneficiary.bank_account, branch_account_digit=None)
    payment = replace(ACCOUNT, beneficiary=replace(ACCOUNT.beneficiary, tax_id=BENEFICIARY_ID,
                                                   bank_account=account))
    envelope = remittance(payment)
    # Layout 107/046 requires a separate origin account and still validates B numerically.
    origin = replace(envelope.company.bank_account, branch_account_digit=None)
    envelope = replace(envelope, company=replace(envelope.company, bank_account=origin))
    result = pagfor.InterPagForGenerator().generate(envelope, layout="current_107")
    assert result.content is None
    assert result.errors[0].field == "tax_id"
