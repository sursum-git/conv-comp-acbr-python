from dataclasses import replace

import pagfor

from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_acbr_supplier_segment_b import rich_segment
from test_pagfor_safra import boleto, concession, payment, remittance


COMPANY_ID = "12ABC34501DE35"
PARTY_ID = "12DEF34501AB35"


def _company_remittance(*payments):
    batch = remittance(*payments)
    return replace(batch, company=replace(batch.company, tax_id=COMPANY_ID))


def test_safra_account_headers_and_segments_preserve_alphanumeric_ids():
    initial = payment()
    payee = replace(initial.beneficiary, tax_id=PARTY_ID)
    account = replace(initial, beneficiary=payee)
    for item in (account, pagfor.AcbrSupplierSegmentBPayment(account, (rich_segment(tax_id=PARTY_ID),))):
        result = pagfor.SafraPagForGenerator().generate(_company_remittance(item))
        assert result.errors == ()
        header, batch, _, segment_b, *_ = result.content.decode("ascii").splitlines()
        assert header[17:32] == batch[17:32] == "2" + COMPANY_ID
        assert segment_b[17:32] == "2" + PARTY_ID


def test_safra_qr_j52s_keep_alphanumeric_parties_and_return_for_review():
    original = boleto()
    payer = replace(original.payer, tax_id=COMPANY_ID)
    beneficiary = replace(original.beneficiary, tax_id=PARTY_ID)
    item = replace(original, barcode="", pix_key="pix.example.com/cob/AbC", payer=payer, beneficiary=beneficiary)
    result = pagfor.SafraPagForGenerator().generate(_company_remittance(item))
    assert result.errors == ()
    rows = result.content.splitlines()
    for row in rows[3:5]:
        assert row[19:35] == ("20" + COMPANY_ID).encode("ascii")
        assert row[75:91] == ("20" + PARTY_ID).encode("ascii")
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned = pagfor.parse_safra_return(b"\r\n".join(rows) + b"\r\n")
    assert not returned.batches[0].payments[0].is_settled


def test_safra_alphanumeric_origin_is_preserved_across_mixed_batches_for_review():
    batches = tuple(_company_remittance(item) for item in (payment(), boleto(), concession(), _gps()))
    options = ({}, {}, {"concession_profile": "acbr_compatibility", "concession_service": "22",
                       "concession_form": "11"}, {"tax_profile": "acbr_compatibility"})
    result = pagfor.SafraPagForGenerator().generate_batches(batches, batch_options=options)
    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[0][17:32] == ("2" + COMPANY_ID).encode("ascii")
    for row in rows:
        if row[7:8] == b"1":
            assert row[17:32] == ("2" + COMPANY_ID).encode("ascii")
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned = pagfor.parse_safra_return(b"\r\n".join(rows) + b"\r\n")
    assert returned.batch_types == ("account", "boleto", "concession", "tax")
    assert all(not item.is_settled for batch in returned.batches for item in batch.payments)
