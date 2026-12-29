"""Dados opcionais da empresa no cabeçalho de lote Sicoob."""

from dataclasses import replace

import pagfor
import pytest

from test_pagfor_sicoob import boleto, darf, gps, remittance  # noqa: F401
from test_pagfor_sicoob_account_return import a, b, batch, contents


ADDRESS = pagfor.PostalAddress("Rua das Flores", "123", "Belo Horizonte", "30101000", "MG", "Sala 9")
ADDRESS_FIELDS = "RUA DAS FLORES".ljust(30) + "00123" + "SALA 9".ljust(15) + "BELO HORIZONTE".ljust(20) + "30101000MG"


@pytest.mark.parametrize("fixture", [None, "boleto", "gps", "darf"])
def test_single_lot_options_preserve_every_other_byte(remittance, request, fixture):
    item = remittance.payments[0] if fixture is None else request.getfixturevalue(fixture)
    source = replace(remittance, payments=(item,))
    generator = pagfor.SicoobPagForGenerator()
    original = generator.generate(source)
    changed = generator.generate(source, batch_message="Pagamentos", company_address=ADDRESS)
    assert not original.errors and not changed.errors
    before = original.content.decode("ascii").splitlines()
    after = changed.content.decode("ascii").splitlines()
    assert after[0] == before[0] and after[2:] == before[2:]
    assert after[1] == before[1][:102] + "PAGAMENTOS".ljust(40) + ADDRESS_FIELDS + before[1][222:]
    assert generator.generate(source, batch_message=None, company_address=None).content == original.content


def test_payroll_keeps_required_name_and_includes_address(remittance):
    generator = pagfor.SicoobPagForGenerator()
    original = generator.generate_payroll(remittance, payroll_name="Folha dezembro")
    changed = generator.generate_payroll(remittance, payroll_name="Folha dezembro", company_address=ADDRESS)
    assert not original.errors and not changed.errors
    before = original.content.decode("ascii").splitlines()
    after = changed.content.decode("ascii").splitlines()
    assert after[1] == before[1][:142] + ADDRESS_FIELDS + before[1][222:]
    assert after[1][102:142] == "FOLHA DEZEMBRO".ljust(40)
    assert after[0] == before[0] and after[2:] == before[2:]


def test_multiple_lots_allow_individual_options_and_never_replace_payroll_name(remittance):
    generator = pagfor.SicoobPagForGenerator()
    result = generator.generate_batches(
        (remittance, remittance), payroll_names={2: "Folha dezembro"},
        batch_messages=("fornecedores", None), company_addresses=(None, ADDRESS),
    )
    assert not result.errors
    lots = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    assert lots[0][102:142] == "FORNECEDORES".ljust(40)
    assert lots[1][102:142] == "FOLHA DEZEMBRO".ljust(40)
    assert lots[1][142:222] == ADDRESS_FIELDS
    assert generator.generate_batches((remittance,), payroll_names={1: "Folha"}, batch_messages=("ignorar",)).errors[0].field == "batch_message"


@pytest.mark.parametrize(("options", "field"), [
    ({"company_address": replace(ADDRESS, neighborhood="Centro")}, "neighborhood"),
    ({"company_address": replace(ADDRESS, number="S/N")}, "number"),
    ({"company_address": replace(ADDRESS, postal_code="00000000")}, "postal_code"),
    ({"batch_message": "A" * 41}, "batch_message"),
])
def test_invalid_options_reject_output_atomically(remittance, options, field):
    result = pagfor.SicoobPagForGenerator().generate(remittance, **options)
    assert result.content is None and result.errors[0].field == field


def test_batch_options_are_aligned_and_invalid_later_lot_is_atomic(remittance):
    generator = pagfor.SicoobPagForGenerator()
    assert generator.generate_batches((remittance, remittance), batch_messages=("um",)).errors[0].field == "batch_messages"
    result = generator.generate_batches((remittance, remittance), company_addresses=(None, replace(ADDRESS, neighborhood="Centro")))
    assert result.content is None and result.errors[0].field == "neighborhood"


def test_payroll_return_with_address_stays_for_review():
    file = contents(batch(a(), b(), service="30", header=((103, "FOLHA".ljust(40)), (143, ADDRESS_FIELDS))))
    for parse in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
        result = parse(file, production=True)
        assert result.batches[0].payroll_name == "FOLHA"
        assert not result.batches[0].payments[0].is_settled
