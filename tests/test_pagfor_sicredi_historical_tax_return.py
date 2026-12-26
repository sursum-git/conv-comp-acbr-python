"""Retornos Sicredi 082/042 de compatibilidade ACBr, sem baixa automática."""

from decimal import Decimal

import pagfor
import pytest

from test_pagfor_acbr_darj_return import n8
from test_pagfor_acbr_federal_tax_return import batch, complement, content, n


def legacy_file(*rows, form="17", file_version="082", batch_version="042", ctrl_z=False):
    payload = content(
        batch(*rows, bank="748", form=form, version=batch_version),
        bank="748", version=file_version, terminal_ctrl_z=ctrl_z,
    )
    return payload[:102] + b"SICREDI".ljust(30) + payload[132:]


@pytest.mark.parametrize("form", ["17", "16", "18", "21"])
def test_reads_historical_forms_for_manual_review(form):
    row = n8("748") if form == "21" else n(form=form, bank="748")
    result = pagfor.parse_sicredi_historical_tax_return(legacy_file(row, form=form, ctrl_z=True))
    group, = result.batches
    item, = group.payments
    assert (result.bank_code, result.file_version, group.form, group.version) == ("748", "082", form, "042")
    assert item.raw_guide == row[110:230].decode("latin-1") and item.is_settled is False
    assert item.guide.tax_code == form
    if form == "17":
        assert (item.guide.period, item.guide.principal) == ("112026", Decimal("123.45"))
    elif form == "16":
        assert (item.guide.reference, item.guide.interest) == ("00000000000000001", Decimal("1.11"))
    elif form == "18":
        assert (item.guide.gross_revenue, item.guide.percentage) == (Decimal("9999.99"), Decimal("12345.67"))
    else:
        assert (item.darj.state_registration, item.darj.origin_document) == ("12345678", "DOC-ORIGEM-12345")
        assert item.darj.principal_amount == Decimal("100")


@pytest.mark.parametrize("with_auth", [False, True])
def test_legacy_preserves_complements_without_settlement(with_auth):
    details = (n8("748"), complement("W", bank="748", sequence=2))
    if with_auth:
        details += (complement("Z", bank="748", sequence=3),)
    item, = pagfor.parse_sicredi_historical_tax_return(legacy_file(*details, form="21")).batches[0].payments
    assert [part.segment for part in item.complements] == (["W", "Z"] if with_auth else ["W"])
    assert item.is_settled is False


@pytest.mark.parametrize("file_version,batch_version", [("089", "042"), ("082", "012"), ("082", "999")])
def test_legacy_rejects_incorrect_versions(file_version, batch_version):
    payload = legacy_file(n(bank="748"), file_version=file_version, batch_version=batch_version)
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_historical_tax_return(payload)


def test_current_sicredi_parser_continues_to_reject_legacy_profile():
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_tax_return(legacy_file(n(bank="748")))


def test_legacy_n8_preserves_invalid_values_for_review():
    row = n8("748", p157="X" * 15, p217="32132026")
    item, = pagfor.parse_sicredi_historical_tax_return(legacy_file(row, form="21")).batches[0].payments
    assert item.raw_guide == row[110:230].decode("latin-1")
    assert item.darj.principal_amount is None and item.darj.due_date is None
    assert item.is_settled is False


def test_legacy_rejects_unimplemented_vehicle_form():
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_historical_tax_return(legacy_file(n(form="25", bank="748"), form="25"))


def test_legacy_rejects_mismatched_federal_detail_form():
    with pytest.raises(ValueError):
        pagfor.parse_sicredi_historical_tax_return(legacy_file(n(form="16", bank="748"), form="17"))
