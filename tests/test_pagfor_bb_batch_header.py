from dataclasses import replace
from datetime import date
from decimal import Decimal

from pagfor import (BBAccountScheduleCancellation, IdentifiedParty, PagForGenerator,
                    PixTransferPayment, PostalAddress)
from test_pagfor_banco_do_brasil import concession, fgts_bb, remittance
from test_pagfor_bb_payroll import employee


ADDRESS = PostalAddress("Rua São José", "12", "Brasília", "70000000", "DF", complement="Sala 3")


def test_batch_options_preserve_other_records_and_default_bytes(remittance):
    generator = PagForGenerator()
    default = generator.generate(remittance).content.decode("ascii").splitlines()
    assert generator.generate(remittance, batch_message=None, company_address=None).content == generator.generate(remittance).content
    result = generator.generate(remittance, batch_message="Pagamentos", company_address=ADDRESS,
                                batch_message_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][102:142] == "PAGAMENTOS".ljust(40)
    assert rows[1][142:222] == ("RUA SAO JOSE".ljust(30) + "00012" + "SALA 3".ljust(15)
                                 + "BRASILIA".ljust(20) + "70000000DF")
    assert rows[1][:102] == default[1][:102] and rows[1][222:] == default[1][222:]
    assert rows[:1] + rows[2:] == default[:1] + default[2:]
    rejected = generator.generate(remittance, batch_message="Pagamentos")
    assert rejected.content is None and rejected.errors[0].field == "batch_message_profile"


def test_batch_options_are_per_batch_and_invalid_options_are_atomic(remittance, concession):
    generator = PagForGenerator()
    other = replace(remittance, payments=(concession,))
    result = generator.generate_batches((remittance, other), batch_messages=("Primeiro", "Segundo"),
                                        company_addresses=(ADDRESS, None), batch_message_profile="acbr_compatibility")
    assert not result.errors
    headers = [row for row in result.content.decode("ascii").splitlines() if row[7] == "1"]
    assert [row[102:142].strip() for row in headers] == ["PRIMEIRO", "SEGUNDO"]
    assert headers[0][142:172].strip() == "RUA SAO JOSE"
    assert headers[1][142:172] == " " * 30
    invalid = generator.generate_batches((remittance, other), company_addresses=(None, replace(ADDRESS, neighborhood="Centro")))
    assert invalid.content is None and invalid.errors[0].field == "neighborhood"
    assert generator.generate_batches((remittance, other), batch_messages=("unico",)).errors[0].field == "batch_messages"
    rejected = generator.generate_batches((remittance, other), batch_messages=(None, "Segundo"))
    assert rejected.content is None and rejected.errors[0].field == "batch_message_profile"
    invalid = generator.generate_batches((remittance, other), batch_messages=("valido", "X" * 41),
                                         batch_message_profile="acbr_compatibility")
    assert invalid.content is None and invalid.errors[0].field == "batch_message"


def test_pix_header_options_preserve_default_and_other_records(remittance):
    pix = PixTransferPayment(IdentifiedParty("Comercio Sul", "12345678901"), date(2026, 12, 8),
                             Decimal("123.45"), "12345678901200001234", "pix@exemplo.com")
    lot = replace(remittance, payments=(pix,))
    generator = PagForGenerator()
    original = generator.generate(lot).content.decode("ascii").splitlines()
    changed = generator.generate(lot, company_address=ADDRESS).content.decode("ascii").splitlines()
    assert original[1][219:222] == "   "
    assert changed[1][219:222] == "0DF"
    assert changed[1][:142] == original[1][:142] and changed[1][222:] == original[1][222:]
    assert changed[:1] + changed[2:] == original[:1] + original[2:]
    assert generator.generate_batches((lot,), company_addresses=(ADDRESS,)).content == generator.generate(lot, company_address=ADDRESS).content


def test_payroll_and_fgts_cancellation_accept_batch_options(remittance, fgts_bb):
    generator = PagForGenerator()
    payment = employee(remittance)
    payroll = replace(remittance, payments=(payment,))
    cancellation = replace(remittance, payments=(BBAccountScheduleCancellation(payment),))
    fgts = replace(remittance, payments=(fgts_bb,))
    for method, lot in ((generator.generate_payroll, payroll),
                        (generator.generate_payroll_cancellation, cancellation),
                        (generator.generate_fgts_cancellation, fgts)):
        result = method(lot, batch_message="Referencia", company_address=ADDRESS,
                        batch_message_profile="acbr_compatibility")
        assert not result.errors
        header = result.content.decode("ascii").splitlines()[1]
        assert header[102:142].strip() == "REFERENCIA" and header[142:172].strip() == "RUA SAO JOSE"
