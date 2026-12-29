"""CNPJ alfanumérico BB nas guias federais do perfil ACBr."""
from dataclasses import replace

import pytest

from pagfor import PagForGenerator, parse_bb_tax_return
from test_pagfor_banco_do_brasil import remittance, gps, darf, darf_simples
from test_pagfor_bb_boleto_tax_return import contents, lot, tax
from test_pagfor_bb_tax_segment_b import segment

CNPJ = "12ABC34501DE35"


@pytest.mark.parametrize("name,form", [("gps", "17"), ("darf", "16"), ("darf_simples", "18")])
def test_alpha_tax_inclusion_cancellation_and_return(remittance, request, name, form):
    original = request.getfixturevalue(name)
    field = "contributor_id" if name == "gps" else "taxpayer_tax_id"
    changes = {field: CNPJ, "our_number": "BB-123"}
    if name == "gps":
        changes["contributor_type"] = "CNPJ"
    payment = replace(original, **changes)
    batch = replace(remittance, payments=(payment,))
    generator = PagForGenerator()
    assert generator.generate(batch).errors
    included = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not included.errors
    detail = included.content.splitlines()[2]
    assert detail[116:134] == ("01" + CNPJ + form).encode("ascii")
    cancelled = generator.generate(batch, tax_profile="acbr_compatibility", cancel_scheduled=True)
    assert not cancelled.errors
    assert cancelled.content.splitlines()[2][14:17] == b"999"
    assert cancelled.content.splitlines()[2][110:230] == detail[110:230]
    raw_return = tax(form=form)
    raw_return = raw_return[:118] + CNPJ.encode("ascii") + raw_return[132:]
    returned = parse_bb_tax_return(contents(lot(raw_return, form=form), stage="PROCESSAMEN")).batches[0].payments[0]
    assert returned.registration_number == CNPJ
    assert returned.is_settled is False


def test_alpha_tax_multilot_and_invalid_values(remittance, darf, gps):
    generator = PagForGenerator()
    payment = replace(darf, taxpayer_tax_id=CNPJ)
    batch = replace(remittance, payments=(payment,))
    result = generator.generate_batches((batch, batch), tax_profile="acbr_compatibility")
    assert not result.errors
    assert [row[118:132] for row in result.content.splitlines() if row[7:8] == b"3"] == [CNPJ.encode()] * 2
    assert generator.generate(batch, tax_profile="invalido").errors[0].field == "tax_profile"
    for invalid in ("12abc34501DE35", "12ABC34501DE3X"):
        result = generator.generate(replace(batch, payments=(replace(payment, taxpayer_tax_id=invalid),)),
                                    tax_profile="acbr_compatibility")
        assert result.content is None and result.errors[0].field == "taxpayer_tax_id"
    result = generator.generate(replace(batch, payments=(replace(gps, contributor_type="CPF", contributor_id=CNPJ),)),
                                tax_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "contributor_id"


def test_alpha_tax_with_b_and_w(remittance, darf, segment):
    from pagfor import BBComplementaryInformation, BBPaymentWithComplementaryInformation, BBTaxSegmentBPayment
    payment = BBTaxSegmentBPayment(replace(darf, taxpayer_tax_id=CNPJ), (segment,))
    payment = BBPaymentWithComplementaryInformation(payment, (BBComplementaryInformation("1", "Info"),))
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility")
    assert not result.errors
    assert [row[13:14] for row in result.content.splitlines()[2:-2]] == [b"N", b"B", b"W"]
    assert result.content.splitlines()[2][118:132] == CNPJ.encode()


@pytest.mark.parametrize("name", ["gps", "darf", "darf_simples"])
def test_numeric_tax_is_identical_with_compatibility_profile(remittance, request, name):
    batch = replace(remittance, payments=(request.getfixturevalue(name),))
    generator = PagForGenerator()
    standard = generator.generate(batch)
    compatibility = generator.generate(batch, tax_profile="acbr_compatibility")
    assert not standard.errors and not compatibility.errors
    assert standard.content == compatibility.content
