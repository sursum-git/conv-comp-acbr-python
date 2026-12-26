from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from pagfor import SicrediPagForGenerator
from test_pagfor_sicredi import boleto, remittance


def source(remittance, boleto):
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123",
                 pix_txid="abc123ABC12345678901234567")
    result = SicrediPagForGenerator().generate_batches(
        (remittance, replace(remittance, payments=(boleto,)), replace(remittance, payments=(qr,))),
        layout="current_089", channel="internet",
    )
    assert not result.errors
    return result.content


def cancel(data, selections):
    return SicrediPagForGenerator().generate_cancellation_batches(
        data, selections=selections, last_file_sequence=78, generated_at=datetime(2026, 12, 11),
    )


def test_multilot_selection_preserves_qr_and_recalculates_lots(remittance, boleto):
    original = source(remittance, boleto).decode("ascii").splitlines()
    result = cancel(source(remittance, boleto), ((3, "REF-A"), (1, "ref-123456789012")))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:16] for row in rows if row[7] == "1"] == ["2001045", "0347040"]
    assert [row[13:17] for row in rows if row[7] == "3"] == ["A999", "B   ", "J999", "J 00"]
    assert rows[7][13:] == original[11][13:]
    assert rows[0][143:163] == "11122026000000000079"
    assert rows[-1][17:29] == f"000002{len(rows):06d}"
    assert rows[4][17:41] == "000004" + f"{1995:018d}"
    assert rows[8][17:41] == "000004" + f"{1225:018d}"


def test_one_lot_qr_cancellation_keeps_original_j52(remittance, boleto):
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123",
                 pix_txid="abc123ABC12345678901234567")
    generator = SicrediPagForGenerator()
    original = generator.generate(replace(remittance, payments=(qr,)), boleto_layout="current_089_040")
    result = generator.generate_cancellation(original.content, payer_references=("REF-A",), last_file_sequence=78,
                                             generated_at=datetime(2026, 12, 11))
    assert not result.errors
    before, after = original.content.splitlines(), result.content.splitlines()
    assert after[2][13:17] == b"J999" and before[3] == after[3]


@pytest.mark.parametrize("selections", [(), ((4, "REF-A"),), ((2, "MISSING"),),
                                        ((2, "REF-A"), (2, "REF-A")), ((True, "REF-A"),)])
def test_invalid_selection_is_rejected_atomically(remittance, boleto, selections):
    result = cancel(source(remittance, boleto), selections)
    assert result.errors and result.content is None


def test_duplicate_reference_in_original_lot_is_rejected(remittance, boleto):
    duplicated = replace(remittance, payments=(boleto, boleto))
    generator = SicrediPagForGenerator()
    original = generator.generate_batches((remittance, duplicated), layout="current_089", channel="internet")
    result = cancel(original.content, ((2, "REF-A"),))
    assert result.errors and result.content is None


def test_unselected_lot_is_still_validated(remittance, boleto):
    rows = source(remittance, boleto).splitlines()
    rows[8] = rows[8][:23] + b"9" * 18 + rows[8][41:]
    result = cancel(b"\r\n".join(rows) + b"\r\n", ((1, "ref-123456789012"),))
    assert result.errors and result.content is None


@pytest.mark.parametrize("start,value", [
    (61, b" " * 30), (91, b"00000000"), (99, b"0" * 15),
    (114, b"X" * 15), (129, b"X" * 15), (167, b"1" * 15), (224, b"X" * 6),
])
@pytest.mark.parametrize("selected", [False, True])
def test_rejects_corrupted_qr_fields_even_in_unselected_lots(remittance, boleto, start, value, selected):
    rows = source(remittance, boleto).splitlines()
    rows[10] = rows[10][:start] + value + rows[10][start + len(value):]
    selection = ((3, "REF-A"),) if selected else ((1, "ref-123456789012"),)
    result = cancel(b"\r\n".join(rows) + b"\r\n", selection)
    assert result.errors and result.content is None


def test_qr_cancellation_preserves_adjusted_amounts(remittance, boleto):
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123", payment_amount=Decimal("12.30"))
    original = SicrediPagForGenerator().generate(replace(remittance, payments=(qr,)),
                                                boleto_layout="current_089_040")
    result = cancel(original.content, ((1, "REF-A"),))
    assert not result.errors
    assert result.content.splitlines()[2][91:182] == original.content.splitlines()[2][91:182]
