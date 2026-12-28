from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import IdentifiedParty, PixTransferPayment, SicrediPagForGenerator, parse_sicredi_account_return
from test_pagfor_sicredi_account_return import batch, pix_a, pix_b, return_file, z
from test_pagfor_sicredi_multilot import remittances


def test_sicredi_messages_survive_cancellation_and_keep_totals(remittances):
    account, _ = remittances
    first = account.payments[0]
    account = replace(account, payments=(first, replace(first, reference="REF-2")))
    generator = SicrediPagForGenerator()
    result = generator.generate(account, account_layout="current_089_045", batch_message="Lote mensal",
                                payment_messages=("Nota fiscal 1", "Nota fiscal 2"))
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in rows)
    assert rows[1][102:142] == "LOTE MENSAL".ljust(40)
    assert rows[2][177:217] == "NOTA FISCAL 1".ljust(40)
    assert rows[4][177:217] == "NOTA FISCAL 2".ljust(40)
    assert rows[-2][23:41] == f"{3990:018d}"
    canceled = generator.generate_cancellation(result.content, payer_references=("REF-2",),
                                               last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert canceled.errors == ()
    rows = canceled.content.decode("ascii").splitlines()
    assert rows[1][102:142] == "LOTE MENSAL".ljust(40)
    assert rows[2][14:17] == "999"
    assert rows[2][177:217] == "NOTA FISCAL 2".ljust(40)
    assert rows[-2][23:41] == f"{1995:018d}"


def test_sicredi_messages_apply_only_to_selected_batch(remittances):
    result = SicrediPagForGenerator().generate_batches(
        remittances, layout="current_089", channel="internet", batch_messages=("Mensal", None),
        payment_messages=(("NF 42",), None),
    )
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][102:142] == "MENSAL".ljust(40)
    assert rows[2][177:217] == "NF 42".ljust(40)
    assert rows[5][102:142] == " " * 40


def test_sicredi_pix_messages_preserve_key_and_survive_cancellation(remittances):
    pix = PixTransferPayment(IdentifiedParty("Jose", "01234567890"), date(2026, 12, 15), Decimal("19.95"),
                             "PIX-1", "contato@example.com")
    remittance = replace(remittances[0], payments=(pix,))
    generator = SicrediPagForGenerator()
    original = generator.generate(remittance, account_layout="current_089_045")
    result = generator.generate(remittance, account_layout="current_089_045", batch_message="Pix do lote",
                                payment_messages=("Compra 42",))
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    original_rows = original.content.decode("ascii").splitlines()
    assert rows[1][102:142] == "PIX DO LOTE".ljust(40)
    assert rows[2][177:217] == "COMPRA 42".ljust(40)
    assert rows[3] == original_rows[3]
    canceled = generator.generate_cancellation(result.content, payer_references=("PIX-1",),
                                               last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert canceled.errors == ()
    canceled_rows = canceled.content.decode("ascii").splitlines()
    assert canceled_rows[2][14:17] == "999"
    assert canceled_rows[2][177:217] == rows[2][177:217]
    assert canceled_rows[3] == rows[3]


def test_sicredi_pix_return_allows_information_2_in_segment_a():
    detail = pix_a()
    detail = detail[:177] + b"COMPRA 42".ljust(40) + detail[217:]
    content = return_file(batch(detail, pix_b("02"), z(), form="45"))
    payment, = parse_sicredi_account_return(content, production=True).batches[0].payments
    assert payment.pix.key == "contato@exemplo.com.br"
    assert payment.is_settled


@pytest.mark.parametrize(("options", "field"), [
    ({"batch_message": "x" * 41}, "batch_message"),
    ({"batch_message": 0}, "batch_message"),
    ({"payment_messages": ("one", "two")}, "payment_messages"),
    ({"payment_messages": ("x" * 41,)}, "payment_messages"),
    ({"payment_messages": (None,)}, "payment_messages"),
])
def test_sicredi_rejects_invalid_messages_without_partial_file(remittances, options, field):
    result = SicrediPagForGenerator().generate(remittances[0], account_layout="current_089_045", **options)
    assert result.content is None
    assert result.errors[0].field == field


def test_sicredi_rejects_messages_for_unsupported_profiles(remittances):
    generator = SicrediPagForGenerator()
    assert generator.generate(remittances[0], batch_message="LOTE").errors[0].field == "account_layout"
    result = generator.generate_batches(remittances, layout="current_089", channel="internet",
                                        batch_messages=(None, "NAO SUPORTADO"))
    assert result.content is None and result.errors[0].field == "payments"
