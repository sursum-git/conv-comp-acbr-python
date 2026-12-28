from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import IdentifiedParty, PixTransferPayment, PostalAddress, SicrediPagForGenerator
from test_pagfor_sicredi_multilot import remittances


ADDRESS = PostalAddress("Rua das Flores", "123", "Porto Alegre", "90010020", "RS", "Sala 4", "Centro")


def test_current_account_address_and_cancellation(remittances):
    original = remittances[0]
    payment = original.payments[0]
    remittance = replace(original, payments=(payment, replace(payment, reference="REF-2")))
    generator = SicrediPagForGenerator()
    generated = generator.generate(remittance, account_layout="current_089_045",
                                   beneficiary_addresses=(None, ADDRESS),
                                   payment_messages=("Primeiro", "Segundo"))
    assert not generated.errors
    lines = generated.content.decode("ascii").splitlines()
    assert lines[5][32:127] == ("RUA DAS FLORES".ljust(30) + "00123" + "SALA 4".ljust(15)
                                 + "CENTRO".ljust(15) + "PORTO ALEGRE".ljust(20) + "90010020" + "RS")
    assert lines[3][32:127] == " " * 30 + "00000" + " " * 50 + "00000000" + "  "
    assert lines[4][177:217] == "SEGUNDO".ljust(40)
    canceled = generator.generate_cancellation(generated.content, payer_references=("REF-2",),
                                                last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert not canceled.errors
    canceled_lines = canceled.content.decode("ascii").splitlines()
    assert canceled_lines[2][14:17] == "999"
    assert canceled_lines[3][32:127] == lines[5][32:127]


def test_current_multilot_address_and_cancellation(remittances):
    generator = SicrediPagForGenerator()
    generated = generator.generate_batches(remittances, layout="current_089", channel="internet",
                                           beneficiary_addresses=((ADDRESS,), None))
    assert not generated.errors
    lines = generated.content.decode("ascii").splitlines()
    assert lines[3][32:62] == "RUA DAS FLORES".ljust(30)
    canceled = generator.generate_cancellation_batches(generated.content, selections=((1, "REF-1"),),
                                                       last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert not canceled.errors
    assert canceled.content.decode("ascii").splitlines()[3][32:127] == lines[3][32:127]


def test_invalid_addresses_do_not_discard_input(remittances):
    generator = SicrediPagForGenerator()
    account, gps = remittances
    invalid = generator.generate(account, account_layout="current_089_045", beneficiary_addresses=())
    assert invalid.content is None and invalid.errors[0].field == "beneficiary_addresses"
    invalid = generator.generate(account, beneficiary_addresses=(ADDRESS,))
    assert invalid.content is None and invalid.errors[0].field == "beneficiary_addresses"
    invalid = generator.generate_batches((account, gps), layout="current_089", channel="internet",
                                         beneficiary_addresses=(None, (ADDRESS,)))
    assert invalid.content is None and invalid.errors[0].field == "beneficiary_addresses"


def test_address_option_is_rejected_for_pix(remittances):
    pix = PixTransferPayment(IdentifiedParty("Jose", "01234567890"), date(2026, 12, 15), Decimal("19.95"),
                             "PIX-1", "contato@example.com")
    remittance = replace(remittances[0], payments=(pix,))
    generator = SicrediPagForGenerator()
    single = generator.generate(remittance, account_layout="current_089_045", beneficiary_addresses=(ADDRESS,))
    multi = generator.generate_batches((remittance,), layout="current_089", channel="internet",
                                       beneficiary_addresses=((ADDRESS,),))
    assert single.content is None and single.errors[0].field == "beneficiary_addresses"
    assert multi.content is None and multi.errors[0].field == "beneficiary_addresses"
