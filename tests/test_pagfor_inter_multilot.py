from dataclasses import replace
from datetime import datetime

import pagfor
import pytest

from test_pagfor_inter import ACCOUNT, BOLETO, PIX, darj, gps, pix_remittance, remittance
from test_pagfor_inter_current import ACCOUNT as CURRENT_ACCOUNT
from test_pagfor_inter_payroll import payroll
from test_pagfor_inter_account_return import a, b, batch as account_batch, content
from test_pagfor_inter_boleto_return import batch as boleto_batch, j, j52
from test_pagfor_inter_concession_return import batch as concession_batch, o


def test_pix_lots_keep_header_details_totals_and_file_trailer():
    generator = pagfor.InterPagForGenerator()
    first = pix_remittance(PIX)
    second = pix_remittance(replace(PIX, reference="Pedido 2"))
    one = generator.generate(first)
    assert generator.generate_batches((first,)).content == one.content
    result = generator.generate_batches((first, second))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[0][163:166] == "107"
    assert rows[1][3:16] == "00011C2045046"
    assert rows[5][3:16] == "00021C2045046"
    assert [rows[index][3:7] for index in (1, 2, 3, 4, 5, 6, 7, 8)] == ["0001"] * 4 + ["0002"] * 4
    assert rows[-1][17:29] == "000002000010"
    assert all(len(row) == 240 for row in rows)


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "03"}, "account_type"),
    ({"account_type": "02"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_inter_rejects_unrepresented_origin_in_all_profiles(changes, field):
    generator = pagfor.InterPagForGenerator()
    scenarios = (
        (remittance(ACCOUNT), {}),
        (remittance(gps()), {"tax_profile": "acbr_compatibility"}),
        (remittance(darj()), {"darj_profile": "acbr_compatibility"}),
        (pix_remittance(PIX), {}),
        (pix_remittance(CURRENT_ACCOUNT), {"layout": "current_107"}),
        (pix_remittance(payroll()), {"layout": "current_107"}),
    )
    for batch, options in scenarios:
        is_payroll = isinstance(batch.payments[0], pagfor.InterPayrollPayment)
        single = generator.generate_payroll(batch) if is_payroll else generator.generate(batch, **options)
        assert not single.errors
        account = replace(batch.company.bank_account, **changes)
        invalid = replace(batch, company=replace(batch.company, bank_account=account))
        single = generator.generate_payroll(invalid) if is_payroll else generator.generate(invalid, **options)
        multi = generator.generate_batches((invalid,), **options)
        assert all(result.content is None and result.errors[0].field == field for result in (single, multi))


def test_inter_accepts_explicit_checking_origin():
    generator = pagfor.InterPagForGenerator()
    for batch, options in ((remittance(ACCOUNT), {}), (pix_remittance(PIX), {"layout": "current_107"})):
        account = replace(batch.company.bank_account, account_type="01")
        batch = replace(batch, company=replace(batch.company, bank_account=account))
        assert not generator.generate(batch, **options).errors


def test_legacy_lots_support_distinct_modalities_and_explicit_tax_profiles():
    generator = pagfor.InterPagForGenerator()
    result = generator.generate_batches((remittance(ACCOUNT), remittance(gps()), remittance(darj())),
                                        tax_profile="acbr_compatibility", darj_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[0][163:166] == "103"
    batches = [row for row in rows if row[7] == "1"]
    assert [row[9:16] for row in batches] == ["2001000", "2217000", "2221000"]
    assert rows[-1][17:29] == f"000003{len(rows):06d}"


def test_profiles_must_match_headers_and_validation_is_atomic():
    generator = pagfor.InterPagForGenerator()
    pix = pix_remittance(PIX)
    legacy = replace(pix, payments=(ACCOUNT,))
    result = generator.generate_batches((pix, legacy))
    assert result.content is None and result.errors[0].field == "remittances"
    result = generator.generate_batches((pix, replace(pix, payments=(replace(PIX, pix_key=""),))))
    assert result.content is None and result.errors
    result = generator.generate_batches((pix, replace(pix, generated_at=datetime(2026, 12, 11))))
    assert result.content is None and result.errors[0].field == "generated_at"
    result = generator.generate_batches((pix,), tax_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "tax_profile"
    result = generator.generate_batches((remittance(BOLETO), remittance(ACCOUNT)), dda=True)
    assert result.content is None and result.errors


def test_mixed_return_preserves_batches_and_requires_manual_reconciliation():
    payload = content(account_batch(a(), b()),
                      boleto_batch(j(lot=2), j52(lot=2), lot=2),
                      concession_batch(o(lot=3), lot=3))
    result = pagfor.parse_inter_return(payload, production=True)
    assert result.batch_types == ("account", "boleto", "concession")
    assert [batch.number for batch in result.batches] == [1, 2, 3]
    assert [batch.payments[0].payer_reference for batch in result.batches] == ["NF123", "FAT-01", "REF-001"]
    assert not any(payment.is_settled for batch in result.batches for payment in batch.payments)
    assert result.batches[1].payments[0].j52 is not None
    assert result.batches[2].payments[0].barcode == "8" * 44


def test_mixed_return_rejects_unknown_or_invalid_lots():
    with pytest.raises(ValueError):
        pagfor.parse_inter_return(content(account_batch(a(), b(), form="99")))
    with pytest.raises(ValueError):
        pagfor.parse_inter_return(content(boleto_batch(j(), j52(), total=1)))
