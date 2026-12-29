import pytest

import pagfor
from pagfor import get_pagfor_generator


@pytest.mark.parametrize(("bank", "expected"), [
    ("001", pagfor.PagForGenerator),
    ("033", pagfor.SantanderPagForGenerator),
    ("041", pagfor.BanrisulPagForGenerator),
    ("077", pagfor.InterPagForGenerator),
    ("085", pagfor.CecredPagForGenerator),
    ("133", pagfor.CresolPagForGenerator),
    ("136", pagfor.UnicredCooperativaPagForGenerator),
    ("237", pagfor.BradescoPagForGenerator),
    ("269", pagfor.HsbcPagForGenerator),
    ("341", pagfor.ItauPagForGenerator),
    ("422", pagfor.SafraPagForGenerator),
    ("748", pagfor.SicrediPagForGenerator),
    ("756", pagfor.SicoobPagForGenerator),
])
def test_returns_native_generator_for_each_supported_bank(bank, expected):
    generator = get_pagfor_generator(bank)
    assert type(generator) is expected
    assert callable(generator.generate)


def test_caixa_requires_and_preserves_explicit_configuration():
    config = pagfor.CaixaPagForConfig("07", "T")
    generator = get_pagfor_generator("104", caixa_config=config)
    assert type(generator) is pagfor.CaixaPagForGenerator
    assert generator.config is config
    with pytest.raises(ValueError, match="caixa_config"):
        get_pagfor_generator("104")
    with pytest.raises(ValueError, match="caixa_config"):
        get_pagfor_generator("001", caixa_config=config)


@pytest.mark.parametrize("bank", [None, 1, "1", "0001", "１２３", "abc"])
def test_rejects_ambiguous_or_invalid_bank_code(bank):
    with pytest.raises(ValueError, match="três dígitos"):
        get_pagfor_generator(bank)


def test_reports_unsupported_bank():
    with pytest.raises(ValueError, match="999"):
        get_pagfor_generator("999")
