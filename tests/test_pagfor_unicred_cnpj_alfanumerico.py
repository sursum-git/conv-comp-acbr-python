from dataclasses import replace

import pytest

from pagfor import IdentifiedParty, UnicredCooperativaPagForGenerator, parse_unicred_account_return, parse_unicred_return
from test_pagfor_unicred_cooperativa import boleto, concession, darj, pix, remittance
from test_pagfor_unicred_account_return import a, b, batch, content

EMPRESA = "12ABC34501DE35"
FAVORECIDO = "12DEF34501AB35"


def company_with_alpha(remittance):
    return replace(remittance.company, tax_id=EMPRESA)


def test_account_writes_company_and_beneficiary_cnpj(remittance):
    payment, = remittance.payments
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=FAVORECIDO))
    result = UnicredCooperativaPagForGenerator().generate(
        replace(remittance, company=company_with_alpha(remittance), payments=(payment,)),
    )
    assert result.errors == ()
    header, lot, _, segment_b, *_ = result.content.decode("ascii").splitlines()
    assert header[18:32] == lot[18:32] == EMPRESA
    assert segment_b[17:32] == "2" + FAVORECIDO


@pytest.mark.parametrize("key", ["pix@example.com", None])
def test_pix_compatibility_writes_company_and_beneficiary_cnpj(remittance, pix, key):
    original, = remittance.payments
    if key:
        beneficiary = IdentifiedParty("Recebedor", FAVORECIDO)
    else:
        beneficiary = replace(original.beneficiary, tax_id=FAVORECIDO)
    payment = replace(pix, beneficiary=beneficiary, pix_key=key)
    result = UnicredCooperativaPagForGenerator().generate(
        replace(remittance, company=company_with_alpha(remittance), payments=(payment,)),
        pix_profile="acbr_compatibility",
    )
    assert result.errors == ()
    header, lot, _, segment_b, *_ = result.content.decode("ascii").splitlines()
    assert header[18:32] == lot[18:32] == EMPRESA
    assert segment_b[17:32] == "2" + FAVORECIDO


def test_boleto_preserves_company_and_parties_cnpj(remittance, boleto):
    payment = replace(boleto, payer=IdentifiedParty("Empresa", EMPRESA),
                      beneficiary=IdentifiedParty("Recebedor", FAVORECIDO))
    result = UnicredCooperativaPagForGenerator().generate(
        replace(remittance, company=company_with_alpha(remittance), payments=(payment,)),
    )
    assert result.errors == ()
    header, lot, _, j52, *_ = result.content.decode("ascii").splitlines()
    assert header[18:32] == lot[18:32] == EMPRESA
    assert j52[19:35] == "20" + EMPRESA
    assert j52[75:91] == "20" + FAVORECIDO


def test_darj_header_supports_alpha_but_contract_046_stays_numeric(remittance, darj, concession):
    generator = UnicredCooperativaPagForGenerator()
    scheduled = replace(remittance, company=company_with_alpha(remittance), payments=(darj,))
    result = generator.generate(scheduled, darj_profile="acbr_compatibility")
    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[0][18:32] == EMPRESA
    restricted = generator.generate(replace(scheduled, payments=(concession,)),
                                    concession_profile="unimed_lavras_2023", concession_service="20")
    assert restricted.content is None
    assert restricted.errors[0].field == "tax_id"


def test_return_alpha_origin_and_beneficiary_is_only_for_review():
    envelope = content(batch(a(), b((19, FAVORECIDO))))
    rows = envelope.splitlines()
    for pos in (0, 1):
        rows[pos] = rows[pos][:18] + EMPRESA.encode("ascii") + rows[pos][32:]
    data = b"\r\n".join(rows) + b"\r\n"
    for parser in (parse_unicred_account_return, parse_unicred_return):
        returned = parser(data)
        payment, = returned.batches[0].payments
        assert payment.beneficiaries[0].registration_number == FAVORECIDO
        assert not payment.is_settled
