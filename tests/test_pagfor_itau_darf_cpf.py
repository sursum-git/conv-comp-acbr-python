from dataclasses import replace

import pytest

from pagfor import parse_itau_tax_return
from test_pagfor_itau_account_return import change, file
from test_pagfor_itau_boleto_tax_return import batch
from test_pagfor_itau_tributos import CNPJ, CPF, DARF, DUE, SIMPLES, generate


@pytest.mark.parametrize("guide,form", [(DARF, "16"), (replace(SIMPLES, due_date=DUE), "18")])
@pytest.mark.parametrize("tax_id", [CPF, "01234567890", CNPJ])
def test_darf_registration_matches_sispag_and_can_be_read_back(guide, form, tax_id):
    result = generate(replace(guide, taxpayer_tax_id=tax_id))
    assert result.errors == ()
    line = result.content.splitlines()[2]
    expected = b"1" + tax_id.encode() + b"   " if len(tax_id) == 11 else b"2" + tax_id.encode()
    assert line[23:38] == expected

    returned = change(change(line, 216, "000BancoNumero1"), 231, "00")
    content = file(batch(returned, form=form, totals=(1000, 0, 243, 1243)))
    payment = parse_itau_tax_return(content, production=True).batches[0].payments[0]
    assert payment.taxpayer_document == tax_id
    assert payment.is_settled
