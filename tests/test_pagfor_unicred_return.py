"""Retorno misto Unicred com leitores de conta e guias já existentes."""

import pytest

from pagfor.unicred_return import parse_unicred_return
from test_pagfor_unicred_account_return import a, b_pix, batch as account_batch, content
from test_pagfor_acbr_boleto_return import batch as boleto_batch, j, j52
from test_pagfor_acbr_concession_return import batch as concession_batch, o
from test_pagfor_acbr_federal_tax_return import batch as tax_batch, n


def mixed_content():
    account = account_batch(a(), b_pix(), form="45", lot=1)
    boleto = boleto_batch(j(bank="136", lot=2), j52(bank="136", lot=2), bank="136", lot=2, version="042")
    concession = concession_batch(o(bank="136", lot=3), bank="136", lot=3, service="20", version="042")
    tax = tax_batch(n(bank="136", lot=4), bank="136", lot=4, version="042")
    return content(account, boleto, concession, tax)


@pytest.mark.parametrize("suffix", [b"", b"\x1a"])
def test_mixed_return_uses_specialized_account_and_preserves_values(suffix):
    result = parse_unicred_return(mixed_content() + suffix)
    assert result.file_version == "103"
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert result.batch_total_matches == (True, True, True, True)
    assert result.batches[0].payments[0].pix_beneficiaries[0].ispb == "12345678"
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    assert any(item.field == "payer_reference" and item.value == "REF-0001"
               and item.locations == ((1, 1), (2, 1)) for item in result.duplicate_references)


@pytest.mark.parametrize("line,start,end,value", [
    (0, 0, 3, b"085"), (0, 142, 143, b"1"), (0, 163, 166, b"088"),
    (1, 13, 16, b"999"), (-1, 17, 23, b"000003"),
])
def test_invalid_envelope_rejected(line, start, end, value):
    rows = mixed_content().splitlines()
    rows[line] = rows[line][:start] + value + rows[line][end:]
    with pytest.raises(ValueError):
        parse_unicred_return(b"\r\n".join(rows) + b"\r\n")


def test_ctrl_z_inside_record_is_rejected():
    data = mixed_content()
    with pytest.raises(ValueError, match="Ctrl-Z"):
        parse_unicred_return(data[:100] + b"\x1a" + data[101:])
