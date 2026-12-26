import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_bradesco_account_return import a, batch as account_batch, change, z
from test_pagfor_bradesco_boleto_return import batch as boleto_batch, contents, j, j52, pix_j52
from test_pagfor_bradesco_concession_return import batch as collection_batch, o
from test_pagfor_bradesco_payroll_return import a as payroll_a, batch as payroll_batch
from test_pagfor_bradesco_tax_return import n


def receipt(sequence, code, protocol):
    return change(change(z(sequence), 15, code * 64), 79, protocol.ljust(25))


def mixed_lots():
    return (
        account_batch(a(), receipt(2, "A", "PROTO-A"), number=1),
        payroll_batch(payroll_a(), number=2),
        boleto_batch(j(), j52(), receipt(3, "B", "PROTO-B"), number=3),
        collection_batch(o(), receipt(2, "C", "PROTO-C"), number=4),
        collection_batch(n(), receipt(2, "D", "PROTO-D"), number=5, form="16", total=12345),
    )


def test_mixed_file_routes_all_families_and_preserves_order_and_payroll_rules():
    result = pagfor.parse_bradesco_return(contents(*mixed_lots()), production=True)
    assert isinstance(result, pagfor.BradescoReturn)
    assert tuple(type(batch) for batch in result.batches) == (
        pagfor.BradescoAccountReturnBatch, pagfor.BradescoAccountReturnBatch,
        pagfor.BradescoBoletoReturnBatch, pagfor.BradescoConcessionReturnBatch, pagfor.BradescoTaxReturnBatch,
    )
    assert result.batch_types == ("account", "payroll", "boleto", "concession", "tax")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, True, True, True]
    assert not any(batch.payments[0].is_settled for batch in pagfor.parse_bradesco_return(contents(*mixed_lots())).batches)


@pytest.mark.parametrize("duplicate", ["code", "protocol"])
def test_repeated_authentication_across_families_prevents_automatic_settlement(duplicate):
    account, _, boleto, _, _ = mixed_lots()
    auth = receipt(3, "A" if duplicate == "code" else "B", "PROTO-A" if duplicate == "protocol" else "PROTO-B")
    boleto = boleto_batch(j(), j52(), auth, number=2)
    result = pagfor.parse_bradesco_return(contents(account, boleto), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_pix_lot_mixed_with_normal_modalities_forces_manual_review():
    account, _, _, concession, _ = mixed_lots()
    pix = boleto_batch(j(), pix_j52(pix_key="pix.example.com/qr/abc"), receipt(3, "B", "PROTO-B"),
                       form="47", number=2)
    concession = collection_batch(o(), receipt(2, "C", "PROTO-C"), number=3)
    result = pagfor.parse_bradesco_return(contents(account, pix, concession), production=True)
    assert not any(batch.payments[0].is_settled for batch in result.batches)


@pytest.mark.parametrize("family", ["account", "boleto", "tax", "concession"])
def test_duplicate_identifiers_across_lots_disable_confirmation(family):
    if family == "account":
        build = lambda number, code: account_batch(a(), receipt(2, code, "PROTO-" + code), number=number)
    elif family == "boleto":
        build = lambda number, code: boleto_batch(j(), j52(), receipt(3, code, "PROTO-" + code), number=number)
    elif family == "tax":
        build = lambda number, code: collection_batch(n(), receipt(2, code, "PROTO-" + code),
                                                      number=number, form="16", total=12345)
    else:
        build = lambda number, code: collection_batch(o(), receipt(2, code, "PROTO-" + code), number=number)
    result = pagfor.parse_bradesco_return(contents(build(1, "A"), build(2, "B")), production=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]


def test_payroll_marker_and_dda_are_not_treated_as_financial_return():
    with pytest.raises(ValueError, match="folha.*marcador Pix"):
        pagfor.parse_bradesco_return(contents(payroll_batch(payroll_a()), marker="PIX"), production=True)
    dda = [record((1, "23700011I03  022")), record((1, "23700015"), (18, "000002"))]
    with pytest.raises(ValueError, match="parse_bradesco_dda_return"):
        pagfor.parse_bradesco_return(contents(dda))


def test_invalid_later_lot_rejects_the_whole_return():
    account, _, boleto, _, _ = mixed_lots()
    boleto = boleto_batch(j(), j52(), number=2)
    bad = list(boleto)
    bad[0] = change(bad[0], 10, "99")
    with pytest.raises(ValueError, match="não suportado"):
        pagfor.parse_bradesco_return(contents(account, bad), production=True)
