"""Retornos N8 dos seis perfis genéricos ACBr, para conferência."""

from datetime import date
from decimal import Decimal

import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_acbr_federal_tax_return import PROFILES, batch, complement, content


def n8(bank, *, sequence=1, reference="DARJ-1", **changes):
    fields = {
        1: f"{bank}00013{sequence:05d}N000", 18: reference, 38: "BANCO-1", 58: "CONTRIBUINTE",
        88: "10122026", 96: "000000000012345", 111: "000059", 117: "01",
        119: "12345678000195", 133: "12345678", 141: "DOC-ORIGEM-12345",
        157: "000000000010000", 172: "000000000001000", 187: "000000000001000",
        202: "000000000000345", 217: "18122026", 225: "122026", 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), PROFILES)
def test_acbr_darj_return_decodes_n8_and_never_settles(parser, bank, file_version, batch_version):
    row = n8(bank)
    payload = content(batch(row, bank=bank, form="21", version=batch_version), bank=bank, version=file_version)
    result = parser(payload)
    group, = result.batches
    item, = group.payments
    assert (result.bank_code, result.file_version, group.form, group.version) == (bank, file_version, "21", batch_version)
    assert item.is_settled is False and item.raw_guide == row[110:230].decode("latin-1")
    guide = item.darj
    assert (guide.revenue_code, guide.registration_type, guide.registration_number) == (
        "000059", "01", "12345678000195",
    )
    # N8 não tem código de forma nas posições 133-134; são a inscrição estadual.
    assert (guide.state_registration, guide.origin_document) == ("12345678", "DOC-ORIGEM-12345")
    assert (guide.principal_amount, guide.monetary_update_amount, guide.mora_amount, guide.penalty_amount) == (
        Decimal("100"), Decimal("10"), Decimal("10"), Decimal("3.45"),
    )
    assert (guide.due_date, guide.period_or_installment) == (date(2026, 12, 18), "122026")
    assert (item.guide.tax_code, item.guide.revenue_code, item.guide.principal, item.guide.period) == (
        "21", "000059", Decimal("100"), "122026",
    )
    assert (item.guide.monetary_update, item.guide.interest, item.guide.penalty, item.guide.due_date) == (
        Decimal("10"), Decimal("10"), Decimal("3.45"), date(2026, 12, 18),
    )


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), PROFILES)
def test_acbr_darj_preserves_malformed_values_and_original_guide(parser, bank, file_version, batch_version):
    row = n8(bank, p157="X" * 15, p217="32132026", p119="00000000000000")
    payload = content(batch(row, bank=bank, form="21", version=batch_version), bank=bank, version=file_version)
    item, = parser(payload).batches[0].payments
    assert item.raw_guide == row[110:230].decode("latin-1")
    assert (item.darj.principal_amount, item.darj.due_date) == (None, None)
    assert item.darj.registration_number == "00000000000000" and not item.is_settled


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), PROFILES)
def test_acbr_darj_keeps_complements_and_multiple_payments(parser, bank, file_version, batch_version):
    rows = [n8(bank), complement("B", bank=bank, sequence=2), complement("W", bank=bank, sequence=3),
            complement("Z", bank=bank, sequence=4), n8(bank, sequence=5, reference="DARJ-2")]
    payload = content(batch(*rows, bank=bank, form="21", version=batch_version, total=24690),
                      bank=bank, version=file_version)
    result = parser(payload)
    first, second = result.batches[0].payments
    assert [part.segment for part in first.complements] == ["B", "W", "Z"]
    assert second.payer_reference == "DARJ-2" and second.complements == ()
    assert first.raw_guide == rows[0][110:230].decode("latin-1")
    assert second.raw_guide == rows[-1][110:230].decode("latin-1")
    assert not first.is_settled and not second.is_settled


@pytest.mark.parametrize(("parser", "bank", "file_version", "batch_version"), PROFILES)
def test_acbr_darj_rejects_wrong_batch_envelope(parser, bank, file_version, batch_version):
    wrong_version = "999" if batch_version != "999" else "998"
    payload = content(batch(n8(bank), bank=bank, form="21", version=wrong_version), bank=bank, version=file_version)
    with pytest.raises(ValueError):
        parser(payload)
