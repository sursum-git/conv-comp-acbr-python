from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_sicredi_account_return import return_file, z
from test_pagfor_sicredi_current_taxes import COMPANY
from test_pagfor_sicredi_tax_return import batch, n


def darf(form):
    if form == "16":
        return pagfor.DarfPayment(
            "0561", "", "Empresa", date(2026, 11, 30), "23", Decimal("120"),
            Decimal("2.34"), Decimal("1.11"), date(2026, 12, 18), date(2026, 12, 15), "darf-1", "",
        )
    return pagfor.DarfSimplesPayment(
        "", "Empresa", date(2026, 11, 30), Decimal("845.76"), Decimal("2.58"),
        Decimal("120"), Decimal("2.34"), Decimal("1.11"), date(2026, 12, 15), "simples-1", "",
    )


def generate(*payments, current=True):
    remittance = pagfor.PaymentRemittance(COMPANY, 78, datetime(2026, 12, 10, 9, 5, 3), payments)
    options = {"concession_layout": "current_089_012"} if current else {}
    return pagfor.SicrediPagForGenerator().generate(remittance, **options)


@pytest.mark.parametrize("form", ["16", "18"])
def test_alternative_contributor_writes_reissues_and_reads_current_darf(form):
    original = darf(form)
    entry = pagfor.DarfContributorPayment(original, "CEI", "123456789012")
    generated = generate(entry)
    assert not generated.errors
    rows = generated.content.decode("ascii").splitlines()
    assert rows[1][9:16] == f"22{form}012"
    assert rows[2][116:134] == "04" + "00123456789012" + form
    cancellation = pagfor.SicrediPagForGenerator().generate_cancellation(
        generated.content, payer_references=(original.payer_reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )
    assert not cancellation.errors
    cancelled = cancellation.content.decode("ascii").splitlines()[2]
    assert cancelled[:14] == rows[2][:14] and cancelled[14:17] == "999" and cancelled[17:] == rows[2][17:]
    returned = pagfor.parse_sicredi_tax_return(
        return_file(batch(n((117, "04"), (119, "00123456789012"), form=form), z(sequence=2), form=form)),
        production=True,
    )
    item, = returned.batches[0].payments
    assert (item.guide.registration_type, item.guide.registration_number) == ("04", "00123456789012")
    assert not item.is_settled


def test_alternative_and_regular_darf_share_a_lot_and_legacy_profile():
    first = darf("16")
    entry = pagfor.DarfContributorPayment(first, "NIT_PIS_PASEP", "12345678901")
    ordinary = replace(first, taxpayer_tax_id="12345678000195", payer_reference="darf-2")
    for current in (True, False):
        result = generate(entry, ordinary, current=current)
        assert not result.errors
        rows = result.content.decode("ascii").splitlines()
        assert rows[1][11:13] == "16"
        assert rows[2][116:132] == "03" + "00012345678901" and rows[3][116:132] == "01" + "12345678000195"
        reverse = generate(ordinary, entry, current=current)
        assert not reverse.errors
        assert reverse.content.decode("ascii").splitlines()[3][116:132] == "03" + "00012345678901"


def test_invalid_or_incompatible_contributor_is_rejected_without_content():
    first = darf("16")
    entries = (
        (pagfor.DarfContributorPayment(replace(first, taxpayer_tax_id="12345678000195"), "CEI", "123"), "taxpayer_tax_id"),
        (pagfor.DarfContributorPayment(first, "CPF", "123"), "contributor_type"),
        (pagfor.DarfContributorPayment(first, "CEI", "0"), "contributor_id"),
    )
    for entry, field in entries:
        result = generate(entry)
        assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (field, "darf-1")
    incompatible = generate(pagfor.CaixaDarfContributorPayment(first, "CEI", "123"))
    assert incompatible.content is None


def test_multilote_separates_alternative_darf_forms():
    normal = pagfor.DarfContributorPayment(darf("16"), "CEI", "123456789012")
    simples = pagfor.DarfContributorPayment(darf("18"), "NB", "987654321")
    moment = datetime(2026, 12, 10, 9, 5, 3)
    lots = (pagfor.PaymentRemittance(COMPANY, 78, moment, (normal,)),
            pagfor.PaymentRemittance(COMPANY, 78, moment, (simples,)))
    result = pagfor.SicrediPagForGenerator().generate_batches(lots, layout="current_089", channel="internet")
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert [row[9:16] for row in lines if row[7] == "1"] == ["2216012", "2218012"]
    assert [(row[3:7], row[116:118]) for row in lines if row[7] == "3"] == [("0001", "04"), ("0002", "06")]
