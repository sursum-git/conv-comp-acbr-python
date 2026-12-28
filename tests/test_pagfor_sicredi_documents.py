from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import IdentifiedParty, PixTransferPayment, SicrediAccountDocument, SicrediPagForGenerator, parse_sicredi_account_return
from test_pagfor_sicredi_account_return import a, b, batch, return_file, z
from test_pagfor_sicredi_multilot import remittances


def test_sicredi_account_document_serialization_and_cancellation(remittances):
    original = remittances[0]
    payment = original.payments[0]
    remittance = replace(original, payments=(payment, replace(payment, reference="REF-2")))
    document = SicrediAccountDocument(date(2026, 12, 19), Decimal("25.60"))
    generator = SicrediPagForGenerator()
    result = generator.generate(remittance, account_layout="current_089_045", account_documents=(None, document))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[3][127:150] == "0" * 23
    assert rows[5][127:150] == "19122026" + "000000000002560"
    assert all(len(row) == 240 for row in rows)
    canceled = generator.generate_cancellation(result.content, payer_references=("REF-2",),
                                                 last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert not canceled.errors
    assert canceled.content.decode("ascii").splitlines()[3][127:150] == rows[5][127:150]


def test_sicredi_multilot_preserves_document_and_cancellation(remittances):
    document = SicrediAccountDocument(date(2026, 12, 19), Decimal("25.60"))
    generator = SicrediPagForGenerator()
    result = generator.generate_batches(remittances, layout="current_089", channel="internet",
                                         account_documents=((document,), None))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[3][127:150] == "19122026" + "000000000002560"
    canceled = generator.generate_cancellation_batches(result.content, selections=((1, "REF-1"),),
                                                        last_file_sequence=78, generated_at=datetime(2026, 12, 11))
    assert not canceled.errors
    assert canceled.content.decode("ascii").splitlines()[3][127:150] == "19122026" + "000000000002560"


@pytest.mark.parametrize("document", [
    SicrediAccountDocument("19122026", Decimal("1.00")),
    SicrediAccountDocument(None, Decimal("-1.00")),
    SicrediAccountDocument(None, Decimal("0.001")),
    SicrediAccountDocument(None, Decimal("10000000000000")),
    "not a document",
])
def test_invalid_document_returns_diagnostic(remittances, document):
    result = SicrediPagForGenerator().generate(remittances[0], account_layout="current_089_045",
                                                account_documents=(document,))
    assert result.content is None and result.errors
    assert result.errors[0].reference == remittances[0].payments[0].reference


def test_document_option_rejects_incompatible_or_misaligned_data(remittances):
    generator = SicrediPagForGenerator()
    account, gps = remittances
    document = SicrediAccountDocument()
    results = [
        generator.generate(account, account_documents=(document,)),
        generator.generate(account, account_layout="current_089_045", account_documents=()),
        generator.generate_batches((account, gps), layout="current_089", channel="internet", account_documents=((document,),)),
        generator.generate_batches((account, gps), layout="current_089", channel="internet", account_documents=(None, (document,))),
    ]
    pix = PixTransferPayment(IdentifiedParty("Jose", "01234567890"), date(2026, 12, 15), Decimal("19.95"),
                             "PIX-1", "contato@example.com")
    pix_remittance = replace(account, payments=(pix,))
    results.append(generator.generate(pix_remittance, account_layout="current_089_045", account_documents=(document,)))
    assert all(result.content is None and result.errors[0].field == "account_documents" for result in results)


@pytest.mark.parametrize(("document_cents", "settled"), [(12345, True), (2560, False)])
def test_return_with_different_document_amount_requires_manual_review(document_cents, settled):
    row = b(due="19122026")
    row = row[:135] + f"{document_cents:015d}".encode("ascii") + row[150:]
    result = parse_sicredi_account_return(return_file(batch(a(), row, z())), production=True)
    assert result.batches[0].payments[0].is_settled is settled
