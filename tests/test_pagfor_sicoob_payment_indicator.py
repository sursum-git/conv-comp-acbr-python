"""Forma de pagamento P014 por lote e retorno conservador do Sicoob."""

from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicoob import boleto, concession, gps, pix, remittance  # noqa: F401
from test_pagfor_sicoob_account_return import a, b, batch, contents
from test_pagfor_sicoob_tax_return import batch as tax_batch, contents as tax_contents, n, z
from test_pagfor_darj_tax_return import _content as darj_content, _n8
from test_pagfor_sicoob_concession_return import batch as concession_batch, o, z as concession_z
from test_pagfor_mixed_acbr_tax_returns import gare


@pytest.mark.parametrize("name", [None, "pix", "concession", "gps"])
@pytest.mark.parametrize("indicator", ["01", "02", "03"])
def test_payment_indicator_preserves_every_other_byte(remittance, request, name, indicator):
    generator = pagfor.SicoobPagForGenerator()
    item = remittance.payments[0] if name is None else request.getfixturevalue(name)
    source = replace(remittance, payments=(item,))
    original = generator.generate(source)
    result = generator.generate(source, payment_indicator=indicator)
    assert not original.errors and not result.errors
    before = original.content.splitlines()
    after = result.content.splitlines()
    assert after[1] == before[1][:222] + indicator.encode("ascii") + before[1][224:]
    assert after[0] == before[0] and after[2:] == before[2:]
    assert generator.generate(source, payment_indicator=None).content == original.content


def test_payroll_and_individual_multilot_indicators(remittance, gps):
    generator = pagfor.SicoobPagForGenerator()
    payroll = generator.generate_payroll(remittance, payroll_name="FOLHA", payment_indicator="02")
    assert not payroll.errors
    assert payroll.content.splitlines()[1][102:142] == b"FOLHA".ljust(40)
    assert payroll.content.splitlines()[1][222:224] == b"02"
    result = generator.generate_batches(
        (remittance, remittance, replace(remittance, payments=(gps,))),
        payroll_names={2: "FOLHA"}, payment_indicators=("02", "03", None),
    )
    assert not result.errors
    headers = [line for line in result.content.splitlines() if line[7:8] == b"1"]
    assert [line[222:224] for line in headers] == [b"02", b"03", b"01"]


def test_invalid_indicator_or_boleto_rejects_entire_file(remittance, boleto):
    generator = pagfor.SicoobPagForGenerator()
    assert generator.generate(remittance, payment_indicator="04").errors[0].field == "payment_indicator"
    assert generator.generate(replace(remittance, payments=(boleto,)), payment_indicator="02").errors[0].field == "payment_indicator"
    result = generator.generate_batches((remittance, replace(remittance, payments=(boleto,))),
                                        payment_indicators=("02", "03"))
    assert result.content is None and result.errors[0].field == "payment_indicator"
    assert generator.generate_batches((remittance, remittance), payment_indicators=("02",)).errors[0].field == "payment_indicators"


@pytest.mark.parametrize("indicator", ["02", "03"])
def test_nonstandard_indicator_returns_are_read_without_automatic_settlement(indicator):
    for service, header in (("20", ()), ("30", ((103, "FOLHA".ljust(40)),))):
        file = contents(batch(a(), b(), service=service, header=(*header, (223, indicator))))
        for reader in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
            lot = reader(file, production=True).batches[0]
            assert lot.payment_indicator == indicator and not lot.payments[0].is_settled
    file = tax_contents(tax_batch(n(), z(), head=((223, indicator),)))
    for reader in (pagfor.parse_sicoob_tax_return, pagfor.parse_sicoob_return):
        lot = reader(file, production=True).batches[0]
        assert lot.payment_indicator == indicator and not lot.payments[0].is_settled
    file = darj_content("756", _n8("756"), debit=indicator)
    lot = pagfor.parse_sicoob_tax_return(file, production=True).batches[0]
    assert lot.payment_indicator == indicator and not lot.payments[0].is_settled
    file = contents(concession_batch(o(), concession_z(seq=2), header=((223, indicator),)))
    for reader in (pagfor.parse_sicoob_concession_return, pagfor.parse_sicoob_return):
        lot = reader(file, production=True).batches[0]
        assert lot.payment_indicator == indicator and not lot.payments[0].is_settled
    file = tax_contents(tax_batch(gare("756", 1), form="22", total=10350, head=((223, indicator),)))
    for result in (pagfor.parse_sicoob_acbr_tax_return(file), pagfor.parse_sicoob_return(file, production=True)):
        lot = result.batches[0]
        assert lot.raw_header[222:224] == indicator and not lot.payments[0].is_settled
