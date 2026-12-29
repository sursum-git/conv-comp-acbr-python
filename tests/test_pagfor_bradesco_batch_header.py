"""Mensagem e endereço opcionais no cabeçalho de lote Multipag."""

from dataclasses import replace

import pytest

from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction, PostalAddress
from test_pagfor_bradesco import boleto, concession, gps, pix, remittance  # noqa: F401
from test_pagfor_acbr_darj import DARJ


ADDRESS = PostalAddress("Rua das Flores", "123", "Belo Horizonte", "30101000", "MG", "Sala 9")


def assert_header_changed_only(before: bytes, after: bytes, message: str):
    old, new = before.decode("ascii").splitlines(), after.decode("ascii").splitlines()
    assert new[0] == old[0] and new[2:] == old[2:]
    assert new[1][:102] == old[1][:102] and new[1][222:] == old[1][222:]
    assert new[1][102:142] == message.ljust(40)
    assert new[1][142:222] == ("RUA DAS FLORES".ljust(30) + "00123" + "SALA 9".ljust(15)
                               + "BELO HORIZONTE".ljust(20) + "30101000MG")


@pytest.mark.parametrize("kind", ["account", "boleto", "concession", "gps", "pix", "darj"])
def test_mensagem_endereco_preservam_resto_do_arquivo(remittance, request, kind):
    generator = BradescoPagForGenerator()
    opts = {}
    if kind == "darj":
        current = replace(remittance, payments=(DARJ,))
        opts["darj_profile"] = "acbr_compatibility"
    elif kind == "account":
        current = remittance
    else:
        current = replace(remittance, payments=(request.getfixturevalue(kind),))
    before = generator.generate(current, **opts)
    after = generator.generate(current, batch_message="PAGAMENTOS", company_address=ADDRESS, **opts)
    assert not before.errors and not after.errors
    assert_header_changed_only(before.content, after.content, "PAGAMENTOS")


def test_folha_e_manutencao_aceitam_opcoes_no_cabecalho(remittance):
    generator = BradescoPagForGenerator()
    payment, = remittance.payments
    employee = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="52998224725"))
    payroll = replace(remittance, payments=(employee,))
    command = replace(payroll, payments=(BradescoScheduleInstruction(employee, "BANCO-01", "cancel"),))
    for method, current in ((generator.generate_payroll, payroll), (generator.generate_payroll_maintenance, command)):
        before = method(current)
        after = method(current, batch_message="FOLHA", company_address=ADDRESS)
        assert not before.errors and not after.errors
        assert_header_changed_only(before.content, after.content, "FOLHA")


def test_multilote_aceita_opcoes_individuais_e_preserva_totais(remittance, boleto):
    generator = BradescoPagForGenerator()
    second = replace(remittance, payments=(boleto,))
    before = generator.generate_batches((remittance, second))
    after = generator.generate_batches((remittance, second), batch_messages=("PRIMEIRO", "SEGUNDO"),
                                       company_addresses=(ADDRESS, None))
    assert not before.errors and not after.errors
    old, new = before.content.decode("ascii").splitlines(), after.content.decode("ascii").splitlines()
    assert len(old) == len(new) and old[0] == new[0] and old[-1] == new[-1]
    for earlier, later in zip(old[1:-1], new[1:-1]):
        if later[7] == "1":
            assert earlier[:102] == later[:102] and earlier[222:] == later[222:]
        else:
            assert earlier == later
    headers = [row for row in new if row[7] == "1"]
    assert headers[0][102:142] == "PRIMEIRO".ljust(40)
    assert headers[1][102:142] == "SEGUNDO".ljust(40)
    assert headers[0][142:222] != old[1][142:222]


def test_multilote_folha_recebe_opcoes_do_lote_correspondente(remittance):
    payment, = remittance.payments
    employee = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="52998224725"))
    payroll = replace(remittance, payments=(employee,))
    result = BradescoPagForGenerator().generate_batches(
        (remittance, payroll), payroll_batches=(2,), batch_messages=(None, "FOLHA"),
        company_addresses=(None, ADDRESS),
    )
    assert not result.errors
    headers = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    assert headers[0][9:11] == "20" and headers[1][9:11] == "30"
    assert headers[1][102:142] == "FOLHA".ljust(40)
    assert headers[1][142:172] == "RUA DAS FLORES".ljust(30)


def test_invalid_options_fail_without_partial_output(remittance):
    generator = BradescoPagForGenerator()
    invalid = replace(ADDRESS, neighborhood="CENTRO")
    result = generator.generate(remittance, company_address=invalid)
    assert result.content is None and result.errors[0].field == "neighborhood"
    result = generator.generate_batches((remittance, remittance), company_addresses=(ADDRESS,))
    assert result.content is None and result.errors[0].field == "company_addresses"
    result = generator.generate_batches((remittance, remittance), batch_messages=(None, "X" * 41))
    assert result.content is None and result.errors[0].field == "batch_message"
