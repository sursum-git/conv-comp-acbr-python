from dataclasses import replace
from datetime import date
from decimal import Decimal

from pagfor import IdentifiedParty, PagForGenerator, PixTransferPayment, banco_do_brasil
from test_pagfor_banco_do_brasil import concession, remittance


def test_multilot_combines_account_and_concession_without_changing_details(remittance, concession):
    generator = PagForGenerator()
    second = replace(remittance, payments=(concession,))
    first_rows = generator.generate(remittance).content.decode("ascii").splitlines()
    second_rows = generator.generate(second).content.decode("ascii").splitlines()
    result = generator.generate_batches((remittance, second))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[0] == first_rows[0] == second_rows[0]
    assert rows[1:-1] == first_rows[1:-1] + [row[:3] + "0002" + row[7:] for row in second_rows[1:-1]]
    assert rows[-1][17:35] == f"{2:06d}{len(rows):06d}000000"


def test_multilot_one_batch_preserves_bytes(remittance):
    generator = PagForGenerator()
    assert generator.generate_batches((remittance,)).content == generator.generate(remittance).content


def test_multilot_rejects_later_invalid_batch_atomically(remittance, concession):
    invalid = replace(concession, barcode="bad", payer_reference="INVALID")
    result = PagForGenerator().generate_batches((remittance, replace(remittance, payments=(invalid,))))
    assert result.content is None
    assert result.errors[0].field == "barcode"
    assert result.errors[0].reference == "INVALID"


def test_multilot_rejects_mismatching_context(remittance):
    result = PagForGenerator().generate_batches((remittance, replace(remittance, sequence=8)))
    assert result.content is None and result.errors[0].field == "sequence"


def test_multilot_pix_header_must_match_and_pix_batches_work(remittance):
    pix = PixTransferPayment(IdentifiedParty("Comercio Sul", "12345678901"), date(2026, 12, 8),
                             Decimal("123.45"), "12345678901200001234", "pix@exemplo.com")
    pix_remittance = replace(remittance, payments=(pix,))
    generator = PagForGenerator()
    result = generator.generate_batches((pix_remittance, pix_remittance))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][3:7] == "0001" and rows[5][3:7] == "0002"
    mixed = generator.generate_batches((remittance, pix_remittance))
    assert mixed.content is None and mixed.errors[0].field == "remittances"


def test_multilot_rejects_empty_and_over_limit(remittance):
    generator = PagForGenerator()
    assert generator.generate_batches(()).errors[0].field == "remittances"
    assert generator.generate_batches((remittance,) * 9999).errors[0].field == "remittances"


def test_multilot_rejects_file_record_overflow_atomically(remittance, monkeypatch):
    monkeypatch.setattr(banco_do_brasil, "_MAX_FILE_RECORDS", 8)
    assert not PagForGenerator().generate_batches((remittance, remittance)).errors
    monkeypatch.setattr(banco_do_brasil, "_MAX_FILE_RECORDS", 7)
    result = PagForGenerator().generate_batches((remittance, remittance))
    assert result.content is None and result.errors[0].field == "remittances"


def test_multilot_supports_concession_cancellation(remittance, concession):
    lot = replace(remittance, payments=(concession,))
    result = PagForGenerator().generate_batches((lot, lot), cancel_concessions=True)
    assert not result.errors
    details = [row for row in result.content.decode("ascii").splitlines() if row[7:8] == "3"]
    assert [row[14:17] for row in details] == ["999", "999"]
