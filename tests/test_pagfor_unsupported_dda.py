"""Bancos sem J53 não podem omitir silenciosamente um vínculo solicitado."""

from dataclasses import replace

import pytest

import pagfor
import test_pagfor_banco_do_brasil as bb
import test_pagfor_banrisul as banrisul
import test_pagfor_banrisul_boleto_cancellation as banrisul_cancel
import test_pagfor_caixa as caixa
import test_pagfor_hsbc as hsbc
import test_pagfor_itau as itau
import test_pagfor_santander as santander


def cases():
    return (
        (pagfor.PagForGenerator(), bb.remittance.__wrapped__(), bb.boleto.__wrapped__()),
        (pagfor.BanrisulPagForGenerator(), banrisul.remittance.__wrapped__(), banrisul.boleto.__wrapped__()),
        (pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig(transmission_parameter="07", environment="T")),
         caixa.remittance.__wrapped__(), caixa.boleto.__wrapped__()),
        (pagfor.HsbcPagForGenerator(), hsbc.remittance(hsbc.BOLETO), hsbc.BOLETO),
        (pagfor.ItauPagForGenerator(), itau.remittance.__wrapped__(), itau.boleto.__wrapped__()),
        (pagfor.SantanderPagForGenerator(), santander.remittance.__wrapped__(), santander.boleto.__wrapped__()),
    )


@pytest.mark.parametrize("generator,remittance,payment", cases())
@pytest.mark.parametrize("value", [True, None, "sim", 0])
def test_rejects_unsupported_or_invalid_dda_atomically(generator, remittance, payment, value):
    valid = replace(remittance, payments=(payment,))
    assert not generator.generate(valid).errors
    invalid = replace(remittance, payments=(replace(payment, dda_linked=value),))
    results = [generator.generate(invalid)]
    if hasattr(generator, "generate_batches"):
        results.append(generator.generate_batches((valid, invalid)))
    for result in results:
        assert result.content is None
        assert len(result.errors) == 1
        assert result.errors[0].field == "dda_linked"


@pytest.mark.parametrize("value", [True, None, "sim", 0])
def test_santander_pix_rejects_unsupported_or_invalid_dda(value):
    payment = replace(santander.qr.__wrapped__(santander.boleto.__wrapped__()), dda_linked=value)
    remit = replace(santander.remittance.__wrapped__(), payments=(payment,))
    result = pagfor.SantanderPagForGenerator().generate(remit)
    assert result.content is None
    assert result.errors[0].field == "dda_linked"


def test_cancellation_paths_also_reject_unsupported_or_invalid_dda():
    b = replace(banrisul.boleto.__wrapped__(), barcode=banrisul_cancel.BARCODES["041"][0])
    c = caixa.boleto.__wrapped__()
    for function, original, payment in (
        (banrisul_cancel.cancel, banrisul.remittance.__wrapped__(), b),
        (caixa.cancel_boleto, caixa.remittance.__wrapped__(), c),
    ):
        assert not function(replace(original, payments=(payment,))).errors
        for flag in (True, None):
            result = function(replace(original, payments=(replace(payment, dda_linked=flag),)))
            assert result.content is None
            assert result.errors[0].field == "dda_linked"
