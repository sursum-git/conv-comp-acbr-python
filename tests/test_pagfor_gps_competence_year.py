from dataclasses import replace

from pagfor import BanrisulPagForGenerator, PagForGenerator
from test_pagfor_banco_do_brasil import gps as bb_gps, remittance as bb_remittance
from test_pagfor_banrisul import gps as banrisul_gps, remittance as banrisul_remittance


def test_bb_rejects_year_zero_without_partial_file(bb_gps, bb_remittance):
    invalid = replace(bb_gps, competence="110000", payer_reference="GPS-ANO")
    result = PagForGenerator().generate(replace(bb_remittance, payments=(bb_gps, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("competence", "GPS-ANO")


def test_banrisul_rejects_year_zero_and_keeps_month_13(banrisul_gps, banrisul_remittance):
    generator = BanrisulPagForGenerator()
    invalid = replace(banrisul_gps, competence="130000", payer_reference="GPS-ANO")
    rejected = generator.generate(replace(banrisul_remittance, payments=(invalid,)))
    assert rejected.content is None
    assert (rejected.errors[0].field, rejected.errors[0].reference) == ("competence", "GPS-ANO")
    accepted = generator.generate(replace(banrisul_remittance, payments=(replace(invalid, competence="132026"),)))
    assert accepted.errors == ()
