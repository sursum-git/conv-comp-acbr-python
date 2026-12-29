"""CNPJ alfanumérico em N1 a N3 no perfil de compatibilidade ACBr Banrisul."""

from dataclasses import replace

import pytest

import pagfor
from test_pagfor_banrisul import remittance, gps, darf, darf_simples  # noqa: F401
from test_pagfor_acbr_federal_taxes import _ipva


CNPJ = "12ABC34501DE35"


@pytest.mark.parametrize("name,field", [("gps", "contributor_id"), ("darf", "taxpayer_tax_id"),
                                        ("darf_simples", "taxpayer_tax_id")])
def test_cnpj_alpha_opt_in_and_numeric_compatibility(remittance, request, name, field):
    payment = request.getfixturevalue(name)
    if name == "gps":
        payment = replace(payment, contributor_type="CNPJ", contributor_id="12345678000195")
    numeric = replace(remittance, payments=(payment,))
    generator = pagfor.BanrisulPagForGenerator()
    default = generator.generate(numeric)
    compatibility = generator.generate(numeric, tax_profile="acbr_compatibility")
    assert not default.errors and compatibility.content == default.content

    alpha = replace(numeric, payments=(replace(payment, **{field: CNPJ}),))
    assert generator.generate(alpha).errors
    result = generator.generate(alpha, tax_profile="acbr_compatibility")
    assert not result.errors
    lines = result.content.splitlines()
    assert lines[2][116:132] == b"01" + CNPJ.encode("ascii")
    lines[0] = lines[0][:142] + b"2" + lines[0][143:]
    returned = pagfor.parse_banrisul_tax_return(b"\r\n".join(lines) + b"\r\n")
    item, = returned.batches[0].payments
    assert item.guide.registration_number == CNPJ and not item.is_settled
    multi = generator.generate_batches((alpha,), tax_profile="acbr_compatibility")
    assert not multi.errors and multi.content == result.content

    options = {"original_agreement_code": "0042", "last_file_sequence": 77}
    assert generator.generate_tax_cancellation(alpha, **options).errors
    cancellation = generator.generate_tax_cancellation(alpha, tax_profile="acbr_compatibility", **options)
    assert not cancellation.errors
    cancel_line = cancellation.content.splitlines()[2]
    assert cancel_line[13:17] == b"N999" and cancel_line[116:132] == b"01" + CNPJ.encode("ascii")
    multi_cancel = generator.generate_batches((alpha,), operations=("cancel_tax",),
                                              tax_profile="acbr_compatibility", **options)
    assert not multi_cancel.errors and multi_cancel.content == cancellation.content
    numeric_cancellation = generator.generate_tax_cancellation(numeric, **options)
    numeric_compat = generator.generate_tax_cancellation(numeric, tax_profile="acbr_compatibility", **options)
    assert not numeric_cancellation.errors and numeric_cancellation.content == numeric_compat.content


@pytest.mark.parametrize("bad", ["12ABC34501DE3X", "12abc34501DE35"])
def test_invalid_alpha_cnpj_rejected_without_output(remittance, darf, bad):
    payment = replace(darf, taxpayer_tax_id=bad)
    result = pagfor.BanrisulPagForGenerator().generate(
        replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility"
    )
    assert result.errors and result.content is None


def test_compatibility_profile_does_not_generate_vehicle_tax_cancellation(remittance):
    generator = pagfor.BanrisulPagForGenerator()
    remit = replace(remittance, payments=(_ipva(),))
    options = {"original_agreement_code": "0042", "last_file_sequence": 77,
               "tax_profile": "acbr_compatibility"}
    result = generator.generate_tax_cancellation(remit, **options)
    multi = generator.generate_batches((remit,), operations=("cancel_tax",), **options)
    assert result.errors and result.content is None
    assert multi.errors and multi.content is None
