"""Retorno Cresol com lotes mistos construídos a partir de remessas fictícias."""

from dataclasses import replace

import pytest

import pagfor
from pagfor.cresol_return import parse_cresol_return
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_cresol import boleto, concession, remittance  # noqa: F401


def _return_data(remittance, boleto, concession):
    account = replace(remittance.payments[0], reference="DUP-100")
    boleto = replace(boleto, payer_reference="DUP-100", our_number="BANK-1")
    gps = replace(_gps(), our_number="BANK-1")
    batches = tuple(replace(remittance, payments=(payment,)) for payment in (account, boleto, concession, gps))
    options = ({}, {}, {"concession_profile": "acbr_compatibility", "concession_service": "22",
                       "concession_form": "11"}, {"tax_profile": "acbr_compatibility"})
    generated = pagfor.CresolPagForGenerator().generate_batches(batches, batch_options=options)
    assert not generated.errors
    rows = generated.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return b"\r\n".join(rows) + b"\r\n"


def test_mixed_return_keeps_modalities_and_duplicate_references(remittance, boleto, concession):
    data = _return_data(remittance, boleto, concession)
    returned = parse_cresol_return(data + b"\x1a")
    assert returned.batch_types == ("account", "boleto", "concession", "tax")
    assert returned.file_version == "087"
    assert returned.batch_total_matches == (True, True, True, True)
    assert all(not payment.is_settled for batch in returned.batches for payment in batch.payments)
    assert {(item.field, item.value, item.locations) for item in returned.duplicate_references} == {
        ("payer_reference", "DUP-100", ((1, 1), (2, 1))),
        ("our_number", "BANK-1", ((2, 1), (4, 1))),
    }


@pytest.mark.parametrize("line, start, end, value", [
    (0, 142, 143, b"1"),  # remessa não é retorno
    (0, 163, 166, b"084"),
    (1, 13, 16, b"999"),
    (-1, 17, 23, b"000003"),
])
def test_invalid_envelope_rejected(remittance, boleto, concession, line, start, end, value):
    rows = _return_data(remittance, boleto, concession).splitlines()
    rows[line] = rows[line][:start] + value + rows[line][end:]
    with pytest.raises(ValueError):
        parse_cresol_return(b"\r\n".join(rows) + b"\r\n")
