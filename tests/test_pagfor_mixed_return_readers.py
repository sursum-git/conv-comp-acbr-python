import pytest

import pagfor
from pagfor import get_pagfor_mixed_return_reader
from pagfor_bb_return_fixtures import contents
from test_pagfor_bb_return import lots


@pytest.mark.parametrize(("bank", "reader"), [
    ("001", pagfor.parse_bb_return),
    ("033", pagfor.parse_santander_return),
    ("041", pagfor.parse_banrisul_return),
    ("085", pagfor.parse_cecred_return),
    ("104", pagfor.parse_caixa_return),
    ("133", pagfor.parse_cresol_return),
    ("136", pagfor.parse_unicred_return),
    ("237", pagfor.parse_bradesco_return),
    ("341", pagfor.parse_itau_return),
    ("422", pagfor.parse_safra_return),
    ("756", pagfor.parse_sicoob_return),
])
def test_returns_existing_native_reader(bank, reader):
    assert get_pagfor_mixed_return_reader(bank) is reader


@pytest.mark.parametrize(("bank", "profile", "reader"), [
    ("077", "current", pagfor.parse_inter_return),
    ("077", "legacy", pagfor.parse_inter_legacy_return),
    ("748", "current", pagfor.parse_sicredi_return),
    ("748", "legacy", pagfor.parse_sicredi_legacy_return),
    ("269", "legacy", pagfor.parse_hsbc_return),
])
def test_profile_selects_explicit_native_reader(bank, profile, reader):
    assert get_pagfor_mixed_return_reader(bank, profile=profile) is reader


@pytest.mark.parametrize("bank", ["077", "748"])
@pytest.mark.parametrize("profile", [None, "wrong"])
def test_ambiguous_bank_requires_valid_profile(bank, profile):
    with pytest.raises(ValueError, match="profile"):
        get_pagfor_mixed_return_reader(bank, profile=profile)


def test_rejects_unsupported_or_inapplicable_selections():
    with pytest.raises(ValueError, match="profile"):
        get_pagfor_mixed_return_reader("001", profile="legacy")
    with pytest.raises(ValueError, match="HSBC"):
        get_pagfor_mixed_return_reader("269")
    with pytest.raises(ValueError, match="legacy"):
        get_pagfor_mixed_return_reader("269", profile="current")
    with pytest.raises(ValueError, match="999"):
        get_pagfor_mixed_return_reader("999")
    with pytest.raises(ValueError, match="três dígitos"):
        get_pagfor_mixed_return_reader(1)


def test_selected_bb_reader_receives_original_content_and_options():
    content = contents(*lots(), stage="PROCESSAMEN")
    selected = get_pagfor_mixed_return_reader("001")
    assert selected(content, require_identification=True) == pagfor.parse_bb_return(
        content, require_identification=True,
    )
