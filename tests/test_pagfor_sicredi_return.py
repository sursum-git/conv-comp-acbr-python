import pagfor
import pytest

from test_pagfor_sicredi_account_return import a, b, batch as account_batch, return_file, z
from test_pagfor_sicredi_boleto_return import batch as boleto_batch, j, j52
from test_pagfor_sicredi_concession_return import batch as concession_batch, o
from test_pagfor_sicredi_tax_return import batch as tax_batch, n


def mixed_lots():
    return (
        account_batch(a(lot=1), b(lot=1), z(lot=1, authentication="A" * 64, protocol="P" * 25)),
        boleto_batch(j(lot=2), j52(lot=2), z(lot=2, authentication="B" * 64, protocol="Q" * 25), lot=2),
        concession_batch(o(lot=3), z(sequence=2, lot=3, authentication="C" * 64, protocol="R" * 25), lot=3),
        tax_batch(n(lot=4), z(sequence=2, lot=4, authentication="D" * 64, protocol="S" * 25), lot=4),
    )


def test_reads_four_financial_modalities_in_order_without_changing_settlement_rules():
    result = pagfor.parse_sicredi_return(return_file(*mixed_lots()), production=True)
    assert isinstance(result, pagfor.SicrediReturn)
    assert tuple(type(item) for item in result.batches) == (
        pagfor.SicrediAccountReturnBatch, pagfor.SicrediBoletoReturnBatch,
        pagfor.SicrediConcessionReturnBatch, pagfor.SicrediTaxReturnBatch,
    )
    assert [item.payments[0].is_settled for item in result.batches] == [True, True, True, True]
    assert not any(item.payments[0].is_settled for item in
                   pagfor.parse_sicredi_return(return_file(*mixed_lots())).batches)


@pytest.mark.parametrize("collision", ["authentication", "protocol"])
def test_duplicate_receipts_across_modalities_remain_for_review(collision):
    account, boleto, _, _ = mixed_lots()
    options = {"authentication": "B" * 64, "protocol": "Q" * 25}
    options[collision] = "A" * 64 if collision == "authentication" else "P" * 25
    boleto = boleto_batch(j(lot=2), j52(lot=2), z(lot=2, **options), lot=2)
    result = pagfor.parse_sicredi_return(return_file(account, boleto), production=True)
    assert [item.payments[0].is_settled for item in result.batches] == [False, False]


def test_duplicate_barcode_in_separate_boleto_lots_remains_for_review():
    first = boleto_batch(j(), j52(), z())
    second = boleto_batch(j(lot=2), j52(lot=2), z(lot=2, authentication="B" * 64, protocol="Q" * 25), lot=2)
    result = pagfor.parse_sicredi_return(return_file(first, second), production=True)
    assert [item.payments[0].is_settled for item in result.batches] == [False, False]


def test_pix_qr_is_dispatched_with_the_dedicated_reader_and_stays_in_review():
    account, _, _, _ = mixed_lots()
    location = "pix.example.com.br/qr/abc123"
    qr = j52((132, location.ljust(79) + "ABC12345678901234567890123".ljust(30)), lot=2)
    boleto = boleto_batch(j((18, " " * 44), lot=2), qr,
                          z(lot=2, authentication="B" * 64, protocol="Q" * 25), lot=2, form="47")
    result = pagfor.parse_sicredi_return(return_file(account, boleto), production=True)
    assert result.batches[1].payments[0].pix_j52.pix_location == location
    assert result.batches[1].payments[0].is_settled is False


def test_invalid_later_lot_rejects_entire_file():
    account, boleto, _, _ = mixed_lots()
    bad = list(boleto)
    bad[0] = bad[0][:9] + b"99" + bad[0][11:]
    with pytest.raises(ValueError, match="não suportado"):
        pagfor.parse_sicredi_return(return_file(account, bad), production=True)
