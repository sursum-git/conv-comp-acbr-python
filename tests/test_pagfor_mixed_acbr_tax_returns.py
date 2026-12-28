"""Guias N4–N7 em retornos financeiros mistos, sempre para conferência."""

import pagfor

from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul_account_return import a as banrisul_account, batch as banrisul_account_batch, z as banrisul_z
from test_pagfor_banrisul_tax_return import batch as banrisul_tax_batch, content as banrisul_content
from test_pagfor_banrisul_tax_return import n as banrisul_tax
from test_pagfor_sicoob_tax_return import batch as sicoob_tax_batch, contents as sicoob_content
from test_pagfor_sicoob_tax_return import n as sicoob_tax, z as sicoob_z


def gare(bank, lot, reference="GARE-1"):
    fields = ("1234  01" + "12345678000195" + "22" + "12122026" + "123456789012"
              + "1234567890123" + "112026" + "0000000000123" + "000000000010000"
              + "00000000000230" + "00000000000120" + " ")
    return record((1, f"{bank}{lot:04d}300001N000"), (18, reference), (38, "BANCO-GARE"),
                  (58, "CONTRIBUINTE"), (88, "10122026"), (96, "000000000010350"),
                  (111, fields), (231, "00"))


def test_sicoob_mixed_tax_keeps_native_settlement_and_reads_gare():
    native = sicoob_tax_batch(sicoob_tax(), sicoob_z())
    extra = sicoob_tax_batch(gare("756", 2), sicoob_z((15, "C" * 64), (79, "R" * 25), lot=2),
                             lot=2, form="22", total=10350)
    result = pagfor.parse_sicoob_return(sicoob_content(native, extra), production=True)
    assert result.batch_types == ("tax", "tax_acbr")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False]
    assert result.batches[1].payments[0].gare_sp.tax_code == "22"


def test_sicoob_mixed_tax_reference_or_receipt_collision_prevents_settlement():
    native = sicoob_tax_batch(sicoob_tax(), sicoob_z())
    for reference, code in (("GPS-0001", "C"), ("GARE-1", "A")):
        extra = sicoob_tax_batch(gare("756", 2, reference),
                                 sicoob_z((15, code * 64), (79, "R" * 25), lot=2),
                                 lot=2, form="22", total=10350)
        result = pagfor.parse_sicoob_return(sicoob_content(native, extra), production=True)
        assert not any(batch.payments[0].is_settled for batch in result.batches)


def test_banrisul_mixed_account_native_tax_and_gare():
    account = banrisul_account_batch(banrisul_account(p135="CONTA-01"), lot=1)
    native = banrisul_tax_batch(banrisul_tax(lot=2), lot=2)
    extra = banrisul_tax_batch(gare("041", 3), lot=3, form="22", version="107", total=10350)
    result = pagfor.parse_banrisul_return(banrisul_content(account, native, extra),
                                         production=True, payment_file=True)
    assert result.batch_types == ("account", "tax", "tax_acbr")
    assert [batch.payments[0].is_settled for batch in result.batches] == [True, False, False]
    assert result.batches[2].payments[0].gare_sp.tax_code == "22"


def test_banrisul_duplicate_receipt_in_gare_prevents_account_settlement():
    account = banrisul_account_batch(banrisul_account(), banrisul_z(2))
    # Mesmo índice de rastreabilidade do comprovante de conta.
    duplicate = record((1, "0410002300002Z"), (15, "INDICE"),
                       (56, "998877665544332211"), (79, "202600000099999"))
    extra = banrisul_tax_batch(gare("041", 2), duplicate, lot=2, form="22", version="107", total=10350)
    result = pagfor.parse_banrisul_return(banrisul_content(account, extra),
                                         production=True, payment_file=True)
    assert [batch.payments[0].is_settled for batch in result.batches] == [False, False]
