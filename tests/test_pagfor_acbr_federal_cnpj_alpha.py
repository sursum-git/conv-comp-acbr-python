"""CNPJ alfanumérico no N federal genérico dos perfis ACBr."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_acbr_federal_taxes import _darf, _darf_simples, _gps, _remittance
from test_pagfor_inter import remittance as inter_remittance


CNPJ = "12ABC34501DE35"
PROFILES = (
    (pagfor.CecredPagForGenerator, pagfor.parse_cecred_tax_return, "085"),
    (pagfor.CresolPagForGenerator, pagfor.parse_cresol_tax_return, "133"),
    (pagfor.SafraPagForGenerator, pagfor.parse_safra_tax_return, "422"),
    (pagfor.UnicredCooperativaPagForGenerator, pagfor.parse_unicred_tax_return, "136"),
    (pagfor.HsbcPagForGenerator, pagfor.parse_hsbc_tax_return, "269"),
    (pagfor.InterPagForGenerator, pagfor.parse_inter_tax_return, "077"),
)


@pytest.mark.parametrize(("generator", "parser", "bank"), PROFILES)
@pytest.mark.parametrize("kind", ("gps", "darf", "darf_simples"))
def test_acbr_tax_cnpj_alphanumeric_roundtrip_for_manual_review(generator, parser, bank, kind):
    if kind == "gps":
        payment = replace(_gps(), contributor_type="CNPJ", contributor_id=CNPJ)
    else:
        payment = replace((_darf if kind == "darf" else _darf_simples)(), taxpayer_tax_id=CNPJ)
    remit = inter_remittance(payment) if bank == "077" else replace(_remittance(bank), payments=(payment,))
    result = generator().generate(remit, tax_profile="acbr_compatibility")
    assert not result.errors, result.errors
    rows = result.content.splitlines()
    assert rows[2][116:132] == b"01" + CNPJ.encode("ascii")
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned, = parser(b"\r\n".join(rows) + b"\r\n").batches[0].payments
    assert returned.guide.registration_number == CNPJ
    assert not returned.is_settled


def test_alpha_is_restricted_to_cnpj_and_invalid_values_have_no_partial_output():
    generator = pagfor.CresolPagForGenerator()
    remit = _remittance("133")
    for kind, document in (("CPF", CNPJ), ("NIT_PIS_PASEP", CNPJ), ("CNPJ", "12ABC34501DE3X"),
                           ("CNPJ", "12abc34501DE35")):
        payment = replace(_gps(), contributor_type=kind, contributor_id=document)
        result = generator.generate(replace(remit, payments=(payment,)), tax_profile="acbr_compatibility")
        assert result.errors and result.content is None

    # O caminho bancário nativo do Sicoob conserva sua validação numérica.
    payment = replace(_darf(), taxpayer_tax_id=CNPJ)
    company = replace(remit.company, bank_account=replace(remit.company.bank_account, bank_code="756"), agreement_code="3984")
    result = pagfor.SicoobPagForGenerator().generate(replace(remit, company=company, payments=(payment,)))
    assert result.errors and result.content is None
