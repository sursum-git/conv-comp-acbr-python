from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import BanrisulPagForGenerator
from test_pagfor_banrisul import boleto, remittance

BARCODES = {
    "041": ("04191000000000000001234567890123456789012341", "04198000000000000001234567890123456789012342"),
    "341": ("34199000000000000001234567890123456789012341", "34197000000000000001234567890123456789012342"),
}


def cancel(remittance, agreement="0042", last_sequence=77):
    return BanrisulPagForGenerator().generate_boleto_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


@pytest.mark.parametrize("bank,form", [("041", "30"), ("341", "31")])
def test_cancellation_reuses_original_j_and_j52(bank, form, remittance, boleto):
    first = replace(boleto, barcode=BARCODES[bank][0])
    second = replace(first, barcode=BARCODES[bank][1], payer_reference="ref-6", our_number="nUm-8", payment_amount=Decimal("9.81"))
    batch = replace(remittance, payments=(first, second))
    original = BanrisulPagForGenerator().generate(batch)
    result = cancel(batch)
    assert result.errors == ()
    _, header, j1, j52_1, j2, j52_2, total, trailer = result.content.decode("ascii").splitlines()
    _, _, original_j1, original_j52_1, original_j2, original_j52_2, *_ = original.content.decode("ascii").splitlines()
    assert header[:17] == f"04100011C20{form}107 "
    assert j1[:17] == "0410001300001J999" and j2[:17] == "0410001300003J999"
    assert j1[17:] == original_j1[17:] and j2[17:] == original_j2[17:]
    assert j52_1 == original_j52_1 and j52_2 == original_j52_2
    assert total[17:41] == "000006000000000000002979" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("agreement,last_sequence,field", [("9999", 77, "original_agreement_code"), ("0042", 76, "sequence")])
def test_cancellation_requires_original_agreement_and_next_nsa(remittance, boleto, agreement, last_sequence, field):
    result = cancel(replace(remittance, payments=(boleto,)), agreement, last_sequence)
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("mixed", ["pix", "bank", "account", "dda"])
def test_cancellation_rejects_unsupported_or_mixed_items(remittance, boleto, mixed):
    boleto = replace(boleto, barcode=BARCODES["041"][0])
    second = {"pix": replace(boleto, pix_key="a@example.com", pix_txid="Tx1"),
              "bank": replace(boleto, barcode=BARCODES["341"][0]),
              "account": remittance.payments[0], "dda": replace(boleto, barcode=BARCODES["041"][1],
                                                                  payer_reference="other", our_number="other", dda_linked=True)}[mixed]
    result = cancel(replace(remittance, payments=(boleto, second)))
    assert result.content is None and result.errors


@pytest.mark.parametrize("duplicate", ["barcode", "reference", "our_number"])
def test_cancellation_rejects_ambiguous_duplicates(remittance, boleto, duplicate):
    boleto = replace(boleto, barcode=BARCODES["041"][0])
    second = replace(boleto, barcode=BARCODES["041"][1], payer_reference="ref-6", our_number="other")
    if duplicate == "barcode":
        second = replace(second, barcode=boleto.barcode)
    elif duplicate == "reference":
        second = replace(second, payer_reference=boleto.payer_reference)
    else:
        second = replace(second, our_number=boleto.our_number)
    result = cancel(replace(remittance, payments=(boleto, second)))
    assert result.content is None and result.errors


@pytest.mark.parametrize("change", [
    {"barcode": "04192000000000000001234567890123456789012341"},
    {"barcode": "00092000000000000001234567890123456789012341"},
    {"payer_reference": ""}, {"payer_reference": "0000"},
])
def test_cancellation_rejects_invalid_barcode_or_unidentifiable_reference(remittance, boleto, change):
    payment = replace(boleto, **{"barcode": BARCODES["041"][0], **change})
    result = cancel(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors


def test_cancellation_rejects_equivalent_zero_padded_references(remittance, boleto):
    first = replace(boleto, barcode=BARCODES["041"][0], payer_reference="1")
    second = replace(first, barcode=BARCODES["041"][1], payer_reference="01", our_number="other")
    result = cancel(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors[0].field == "payer_reference"
