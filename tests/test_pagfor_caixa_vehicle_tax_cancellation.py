"""Exclusão estrutural de N5--N7 Caixa no perfil explícito ACBr."""

from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_caixa import generate, remittance, vehicle_tax


def _cancel(remittance, *, agreement="001234010098", sequence=6):
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_acbr_vehicle_tax_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=sequence,
    )


@pytest.mark.parametrize(("kind", "form"), [("ipva", "25"), ("dpvat", "27"), ("licensing", "26")])
def test_cancellation_keeps_guide_and_zeros_financial_total(remittance, kind, form):
    remittance = replace(remittance, payments=(vehicle_tax(kind),))
    inclusion = generate(remittance, tax_profile="acbr_compatibility")
    result = _cancel(remittance)
    assert not inclusion.errors and not result.errors
    old = inclusion.content.decode("ascii").splitlines()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[157:166] == "000007080" and batch[9:16] == f"22{form}041"
    assert detail[:17] == "1040001300001N900" and detail[17:] == old[2][17:]
    assert subtotal[17:41] == "000003" + "0" * 18
    assert trailer[17:29] == "000001000005"


def test_selects_nonconsecutive_guides_and_rejects_duplicate_or_mixed(remittance):
    first = vehicle_tax("ipva")
    second = replace(first, payer_reference="42", amount=Decimal("1.01"))
    result = _cancel(replace(remittance, payments=(second, first)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:17] for row in rows[2:4]] == ["00001N900", "00002N900"]
    assert rows[-2][17:41] == "000004" + "0" * 18
    duplicate = _cancel(replace(remittance, payments=(first, first)))
    assert duplicate.content is None and duplicate.errors[0].field == "payer_reference"
    mixed = _cancel(replace(remittance, payments=(first, vehicle_tax("dpvat"))))
    assert mixed.content is None and mixed.errors[0].field == "payments"


def test_requires_original_agreement_and_next_nsa(remittance):
    remittance = replace(remittance, payments=(vehicle_tax("ipva"),))
    for result, field in ((_cancel(remittance, agreement="001234010099"), "original_agreement_code"),
                          (_cancel(remittance, sequence=5), "sequence")):
        assert result.content is None and result.errors[0].field == field


def test_multilot_cancellation_composes_n5_and_n6_atomically(remittance):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    batches = (replace(remittance, payments=(vehicle_tax("ipva"),)),
               replace(remittance, payments=(replace(vehicle_tax("dpvat"), payer_reference="29"),)))
    result = generator.generate_cancellation_batches(
        batches, operations=("vehicle_tax_acbr", "vehicle_tax_acbr"),
        original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "2225041" and rows[4][9:16] == "2227041"
    assert rows[5][3:17] == "0002300001N900"
    assert rows[-1][17:29] == f"000002{len(rows):06d}"
    duplicate = replace(batches[1], payments=(replace(vehicle_tax("dpvat"), payer_reference="28", amount=vehicle_tax("ipva").amount),))
    result = generator.generate_cancellation_batches(
        (batches[0], duplicate), operations=("vehicle_tax_acbr", "vehicle_tax_acbr"),
        original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None and result.errors[0].field == "payer_reference"
