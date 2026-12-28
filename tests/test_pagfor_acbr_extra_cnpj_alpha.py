"""CNPJ alfanumérico em N4–N8 dos perfis explícitos ACBr."""

from dataclasses import replace
from datetime import datetime

import pytest

import pagfor
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_gare_sp import generic_gare_sp_segment
from test_pagfor_bradesco_vehicle_taxes import _remittance as bradesco_remittance
from test_pagfor_caixa import generate as caixa_generate, vehicle_tax
from test_pagfor_acbr_darj import DARJ, _GENERATORS as DARJ_GENERATORS, _remittance as darj_remittance
from test_pagfor_acbr_gare_sp import PROFILES as GARE_PROFILES, gare, remittance as gare_remittance
from test_pagfor_extra_acbr_taxes import PROFILES as EXTRA_PROFILES, payments


CNPJ = "12ABC34501DE35"


def _return(result, parser):
    assert not result.errors, result.errors
    rows = result.content.splitlines()
    assert rows[2][116:132] == b"01" + CNPJ.encode("ascii")
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return parser(b"\r\n".join(rows) + b"\r\n").batches[0].payments[0]


@pytest.mark.parametrize("generator,parser,bank,_,__,___,____", GARE_PROFILES)
def test_gare_accepts_alpha_in_generic_acbr_profile(generator, parser, bank, _, __, ___, ____):
    payment = replace(gare(), taxpayer_tax_id=CNPJ)
    returned = _return(generator().generate(gare_remittance(bank, (payment,)), tax_profile="acbr_compatibility"), parser)
    assert returned.gare_sp.registration_number == CNPJ
    assert returned.is_settled is False


@pytest.mark.parametrize("generator,parser,bank,account,agreement,_,__", EXTRA_PROFILES)
@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_extra_tax_forms_preserve_alpha_for_manual_review(generator, parser, bank, account, agreement, _, __, index):
    payment = replace(payments()[index][0], taxpayer_tax_id=CNPJ)
    from pagfor import BankAccount, Company, PaymentRemittance
    company = Company("Empresa Exemplo", "12345678000195", BankAccount(bank, *account), agreement)
    remit = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10), (payment,))
    returned = _return(generator().generate(remit, tax_profile="acbr_compatibility"), parser)
    guide = returned.gare_sp if index == 0 else returned.guide
    assert guide.registration_number == CNPJ
    assert returned.is_settled is False


@pytest.mark.parametrize("generator,parser,bank", [
    (pagfor.CresolPagForGenerator, pagfor.parse_cresol_tax_return, "133"),
    (pagfor.SicoobPagForGenerator, pagfor.parse_sicoob_tax_return, "756"),
    (pagfor.InterPagForGenerator, pagfor.parse_inter_tax_return, "077"),
])
def test_darj_alpha_roundtrip_and_no_settlement(generator, parser, bank):
    payment = replace(DARJ, taxpayer_tax_id=CNPJ)
    returned = _return(generator().generate(darj_remittance(bank, payment), darj_profile="acbr_compatibility"), parser)
    assert returned.darj.registration_number == CNPJ
    assert returned.is_settled is False


@pytest.mark.parametrize("generator,bank,_,__,___,____", [
    entry for entry in DARJ_GENERATORS if entry[1] not in ("133", "756", "077")
])
def test_other_darj_acbr_profiles_accept_alpha(generator, bank, _, __, ___, ____):
    result = generator().generate(darj_remittance(bank, replace(DARJ, taxpayer_tax_id=CNPJ)),
                                  darj_profile="acbr_compatibility")
    assert not result.errors, result.errors
    assert result.content.splitlines()[2][116:132] == b"01" + CNPJ.encode("ascii")


def test_alpha_is_opt_in_and_invalid_documents_are_rejected():
    with pytest.raises(_InvalidField):
        generic_gare_sp_segment(replace(gare(), taxpayer_tax_id=CNPJ), 1, "104", "22", " " * 20, " " * 20)
    generator = pagfor.CresolPagForGenerator()
    for document in ("12abc34501DE35", "12ABC34501DE3X", "1234567890A"):
        payment = replace(gare(), taxpayer_tax_id=document)
        result = generator.generate(gare_remittance("133", (payment,)), tax_profile="acbr_compatibility")
        assert result.errors and result.content is None


def test_caixa_vehicle_profile_accepts_alpha_but_bradesco_febraban_does_not():
    from pagfor import BankAccount, Company, PaymentRemittance

    company = Company("Empresa", "01234567000189", BankAccount("104", "123", "4", "000300000133", "5"),
                      "001234010098")
    payment = replace(vehicle_tax("ipva"), taxpayer_tax_id=CNPJ)
    remit = PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,), True)
    result = caixa_generate(remit, tax_profile="acbr_compatibility")
    assert not result.errors, result.errors
    rows = result.content.splitlines()
    assert rows[2][116:132] == b"01" + CNPJ.encode("ascii")
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned = pagfor.parse_caixa_tax_return(b"\r\n".join(rows) + b"\r\n").batches[0].payments[0]
    assert returned.guide.registration_number == CNPJ and not returned.is_settled

    # O perfil FEBRABAN do Bradesco não herda automaticamente a opção ACBr.
    result = pagfor.BradescoPagForGenerator().generate(bradesco_remittance(payment),
                                                        tax_profile="febraban_compatibility")
    assert result.errors and result.content is None


def test_caixa_darj_acbr_profile_accepts_alpha():
    from pagfor import BankAccount, Company, PaymentRemittance

    company = Company("Empresa", "01234567000189", BankAccount("104", "123", "4", "000300000133", "5"),
                      "001234010098")
    payment = replace(DARJ, taxpayer_tax_id=CNPJ, payer_reference="28")
    remit = PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,), True)
    result = caixa_generate(remit, darj_profile="acbr_compatibility")
    assert not result.errors, result.errors
    assert result.content.splitlines()[2][116:132] == b"01" + CNPJ.encode("ascii")
