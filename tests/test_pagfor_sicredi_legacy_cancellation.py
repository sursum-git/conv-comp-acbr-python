"""Exclusão estrutural a partir de remessas legadas Sicredi fictícias."""

from dataclasses import replace
from datetime import datetime

import pytest

import pagfor
from pagfor import SicrediPagForGenerator
from test_pagfor_acbr_supplier_segment_c import retention
from test_pagfor_sicredi import boleto, concession, generate, pix_transfer, remittance, _non_concession_current_profile_payment


def _cancel(content, *references, **options):
    values = {"payer_references": references, "last_file_sequence": 78,
              "generated_at": datetime(2026, 12, 11, 9, 5, 3)}
    return SicrediPagForGenerator().generate_legacy_cancellation(content, **(values | options))


@pytest.mark.parametrize("kind", ("account", "pix", "boleto", "qr", "concession", "gps", "darf", "simples", "darj"))
def test_cancels_generated_legacy_payment_and_preserves_original_complements(remittance, boleto, concession, kind):
    if kind == "concession":
        item = concession
    elif kind == "qr":
        item = replace(boleto, barcode="", pix_key="pix.exemplo.com.br/qr/Ref123", pix_txid="A" * 26)
    else:
        item = _non_concession_current_profile_payment(kind, remittance, boleto)
    options = {"historical_taxes": True} if kind == "darj" else {}
    original = generate(replace(remittance, payments=(item,)), **options)
    assert not original.errors
    reference = getattr(item, "payer_reference", getattr(item, "reference", None))
    if kind in ("boleto", "qr"):
        reference = reference.upper()
    result = _cancel(original.content, reference)
    assert not result.errors, result.errors
    old, new = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert new[0][143:163] == "11122026090503000079"
    assert new[1] == old[1]
    assert new[2] == old[2][:14] + "999" + old[2][17:]
    assert new[3:-2] == old[3:-2]
    assert new[-2:] == old[-2:]


def test_selects_and_renumbers_all_physical_complements(remittance, boleto):
    first = replace(boleto, payer_reference="primeiro", dda_linked=True)
    second = replace(boleto, payer_reference="segundo", dda_linked=True)
    original = generate(replace(remittance, payments=(first, second)))
    assert not original.errors
    result = _cancel(original.content, "SEGUNDO")
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001J", "00002J", "00003J"]
    assert rows[2][14:17] == "999" and rows[3][14:19] == " 0152" and rows[4][17:19] == "53"
    assert rows[-2][17:41] == "000005" + f"{1225:018d}"
    assert rows[-1][17:29] == "000001000007"


def test_preserves_retention_c_and_arrecadation_w(remittance, concession):
    account = remittance.payments[0]
    first = pagfor.AcbrSupplierSegmentCPayment(account, (retention(),))
    original = generate(replace(remittance, payments=(first,)))
    assert not original.errors
    result = _cancel(original.content, account.reference)
    assert not result.errors, result.errors
    old, new = original.content.splitlines(), result.content.splitlines()
    assert [row[13:14] for row in new[2:-2]] == [b"A", b"B", b"C"]
    assert new[3:-2] == old[3:-2]

    rem = replace(remittance, payments=(concession,))
    writer = pagfor.AcbrInformativeWGenerator(SicrediPagForGenerator())
    original = writer.generate(rem, information=((pagfor.AcbrInformativeW(1, "1", "Detalhe"),),))
    assert not original.errors, original.errors
    result = _cancel(original.content, concession.payer_reference)
    assert not result.errors, result.errors
    old, new = original.content.splitlines(), result.content.splitlines()
    assert [row[13:14] for row in new[2:-2]] == [b"O", b"W"]
    assert new[3] == old[3]


def test_rejects_invalid_origin_or_selection_atomically(remittance):
    first = remittance.payments[0]
    original = generate(replace(remittance, payments=(first, replace(first, reference="OUTRO"))))
    assert not original.errors
    rows = original.content.splitlines()
    bad_total = list(rows)
    bad_total[-2] = bad_total[-2][:23] + b"0" * 18 + bad_total[-2][41:]
    corrupt = b"\r\n".join(bad_total) + b"\r\n"
    for content, references, options in (
        (original.content, ("inexistente",), {}),
        (original.content, (first.reference, first.reference), {}),
        (original.content, (first.reference,), {"last_file_sequence": 77}),
        (corrupt, (first.reference,), {}),
    ):
        result = _cancel(content, *references, **options)
        assert result.content is None and result.errors
