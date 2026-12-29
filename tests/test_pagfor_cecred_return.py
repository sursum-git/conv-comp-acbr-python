"""Retorno misto CECRED/Ailos 088 para conferência."""

from dataclasses import replace

import pytest

from pagfor import CecredPagForGenerator, CecredSupplierSegmentB, CecredSupplierSegmentBPayment
from pagfor.cecred_return import parse_cecred_return
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_cecred import boleto, concession, remittance  # noqa: F401


def _return_data(remittance, boleto, concession):
    account = replace(remittance.payments[0], reference="REF-COMUM")
    account = CecredSupplierSegmentBPayment(account, (CecredSupplierSegmentB("01234567890", "LIVRE10"),))
    items = (account, replace(boleto, payer_reference="REF-COMUM", our_number="BANCO-1"),
             concession, replace(_gps(), our_number="BANCO-1"))
    batches = tuple(replace(remittance, payments=(item,)) for item in items)
    options = ({}, {}, {"concession_profile": "acbr_compatibility", "concession_service": "22",
                       "concession_form": "11"}, {"tax_profile": "acbr_compatibility"})
    generated = CecredPagForGenerator().generate_batches(batches, batch_options=options)
    assert not generated.errors
    rows = generated.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    return b"\r\n".join(rows) + b"\r\n"


@pytest.mark.parametrize("suffix", [b"", b"\x1a"])
def test_mixed_return_and_optional_information_layout(remittance, boleto, concession, suffix):
    data = _return_data(remittance, boleto, concession) + suffix
    result = parse_cecred_return(data, b_layout="acbr_information")
    assert result.file_version == "088"
    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert result.batch_total_matches == (True, True, True, True)
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)
    assert result.batches[0].payments[0].cecred_information_b[0].information_10 == "LIVRE10"
    assert {(item.field, item.value, item.locations) for item in result.duplicate_references} == {
        ("payer_reference", "REF-COMUM", ((1, 1), (2, 1))),
        ("our_number", "BANCO-1", ((2, 1), (4, 1))),
    }
    default = parse_cecred_return(data)
    assert default.batches[0].payments[0].beneficiaries[0].street == "LIVRE10"


def test_mixed_return_preserves_alphanumeric_company_across_all_088_profiles(remittance, boleto, concession):
    company_id = "12ABC34501DE35"
    remittance = replace(remittance, company=replace(remittance.company, tax_id=company_id))
    result = parse_cecred_return(_return_data(remittance, boleto, concession), b_layout="acbr_information")

    assert result.batch_types == ("account", "boleto", "concession", "tax")
    assert all(batch.company_tax_id == company_id for batch in result.batches)
    assert all(not payment.is_settled for batch in result.batches for payment in batch.payments)


@pytest.mark.parametrize("line,start,end,value", [
    (0, 0, 3, b"133"), (0, 142, 143, b"1"), (0, 163, 166, b"046"),
    (1, 13, 16, b"999"), (-1, 17, 23, b"000003"),
])
def test_invalid_envelope_rejected(remittance, boleto, concession, line, start, end, value):
    rows = _return_data(remittance, boleto, concession).splitlines()
    rows[line] = rows[line][:start] + value + rows[line][end:]
    with pytest.raises(ValueError):
        parse_cecred_return(b"\r\n".join(rows) + b"\r\n")


def test_unknown_b_layout_is_rejected(remittance, boleto, concession):
    with pytest.raises(ValueError, match="b_layout"):
        parse_cecred_return(_return_data(remittance, boleto, concession), b_layout="outro")
