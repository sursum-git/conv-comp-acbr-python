from dataclasses import fields

import pagfor
import pytest

from pagfor_bb_return_fixtures import contents as bb_contents
from test_pagfor_bb_return import lots as bb_lots
from test_pagfor_banrisul_return import a as banrisul_a, account_batch as banrisul_batch, content as banrisul_contents
from test_pagfor_bradesco_return import contents as bradesco_contents, mixed_lots as bradesco_lots
from test_pagfor_caixa_return import a as caixa_a, account_batch as caixa_batch, b as caixa_b, content as caixa_contents
from test_pagfor_itau_return import file as itau_contents, mixed_lots as itau_lots
from test_pagfor_inter_account_return import a as inter_a, b as inter_b, batch as inter_batch, content as inter_contents
from test_pagfor_santander_return import content as santander_contents, payment_batches as santander_lots
from test_pagfor_sicoob_return import contents as sicoob_contents, mixed_lots as sicoob_lots
from test_pagfor_sicredi_return import mixed_lots as sicredi_lots, return_file as sicredi_contents


@pytest.mark.parametrize("parser,content,options", [
    (pagfor.parse_bb_return, lambda: bb_contents(*bb_lots(), stage="PROCESSAMEN"), {}),
    (pagfor.parse_banrisul_return, lambda: banrisul_contents(banrisul_batch(banrisul_a())),
     {"production": True, "payment_file": True}),
    (pagfor.parse_bradesco_return, lambda: bradesco_contents(*bradesco_lots()), {"production": True}),
    (pagfor.parse_caixa_return, lambda: caixa_contents(caixa_batch(caixa_a(), caixa_b())), {"production": True}),
    (pagfor.parse_itau_return, lambda: itau_contents(*itau_lots()), {"production": True}),
    (pagfor.parse_inter_return, lambda: inter_contents(inter_batch(inter_a(), inter_b())), {"production": True}),
    (pagfor.parse_santander_return, lambda: santander_contents(*santander_lots()), {"production": True}),
    (pagfor.parse_sicoob_return, lambda: sicoob_contents(*sicoob_lots()), {"production": True}),
    (pagfor.parse_sicredi_return, lambda: sicredi_contents(*sicredi_lots()), {"production": True}),
])
def test_mixed_return_exposes_header_without_changing_positional_api(parser, content, options):
    payload = content()
    result = parser(payload, **options)

    assert result.raw_header.encode("latin-1") == payload[:240]
    assert len(result.raw_header) == 240
    assert result.batches
    positional = [getattr(result, item.name) for item in fields(result) if item.init and not item.kw_only]
    reconstructed = type(result)(*positional)
    assert reconstructed.raw_header == ""
    assert reconstructed == result


def test_bb_preserves_distinct_company_headers_without_losing_non_ascii_bytes():
    payload = bb_contents(bb_lots()[0], stage="PROCESSAMEN")
    first = payload[:18] + b"12345678000195" + payload[32:72] + b"\xe9" + payload[73:]
    second = payload[:18] + b"98765432000198" + payload[32:]
    result_one = pagfor.parse_bb_return(first)
    result_two = pagfor.parse_bb_return(second)

    assert result_one.raw_header.encode("latin-1") == first[:240]
    assert result_two.raw_header.encode("latin-1") == second[:240]
    assert result_one.raw_header[18:32] != result_two.raw_header[18:32]
    assert result_one.batches[0].payments[0].is_settled
    assert not result_two.batches[0].payments[0].is_settled
