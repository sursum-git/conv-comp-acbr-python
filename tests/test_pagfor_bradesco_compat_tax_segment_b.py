from dataclasses import replace

import pagfor
import pytest

from test_pagfor_acbr_darj import DARJ, _remittance as darj_remittance
from test_pagfor_bradesco_tax_segment_b import tax_segment_b
from test_pagfor_bradesco_vehicle_taxes import _remittance, _vehicle_return_n, dpvat, ipva, licensing
from test_pagfor_bradesco_account_return import complement
from test_pagfor_bradesco_boleto_return import contents
from test_pagfor_bradesco_concession_return import batch
from test_pagfor_darj_tax_return import _b, _n8, _payment, _w


@pytest.mark.parametrize(("fixture", "profile", "form", "amount"), [
    ("ipva", {"tax_profile": "febraban_compatibility"}, "25", 12345),
    ("dpvat", {"tax_profile": "febraban_compatibility"}, "27", 12345),
    ("licensing", {"tax_profile": "febraban_compatibility"}, "26", 12345),
    ("darj", {"darj_profile": "acbr_compatibility"}, "21", 1234),
])
def test_compatibility_tax_segment_b_physical_sequence_and_total(request, fixture, profile, form, amount):
    payment = DARJ if fixture == "darj" else request.getfixturevalue(fixture)
    wrapped = pagfor.BradescoTaxSegmentBPayment(payment, (tax_segment_b(), tax_segment_b(document_code="DOC-43")))
    second = replace(payment, payer_reference="OUTRA-GUIA")
    remittance = darj_remittance("237", wrapped, second) if fixture == "darj" else replace(
        _remittance(wrapped), payments=(wrapped, second),
    )

    result = pagfor.BradescoPagForGenerator().generate(remittance, **profile)

    assert result.errors == ()
    header, batch, n1, b1, b2, n2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, n1, b1, b2, n2, subtotal, trailer))
    assert batch[8:16] == "C22" + form + ("040" if fixture == "darj" else "012")
    assert [row[8:14] for row in (n1, b1, b2, n2)] == ["00001N", "00002B", "00003B", "00004N"]
    assert b1[17:32] == "1" + "52998224725".zfill(14)
    assert b1[210:225] == "DOC-42".ljust(15)
    assert b2[210:225] == "DOC-43".ljust(15)
    assert n2[17:37] == "OUTRA-GUIA".ljust(20)
    assert subtotal[17:41] == f"000006{amount * 2:018d}"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("fixture,profile", [
    ("ipva", {"tax_profile": "febraban_compatibility"}),
    ("darj", {"darj_profile": "acbr_compatibility"}),
])
def test_compatibility_tax_b_requires_valid_complement_and_explicit_profile(request, fixture, profile):
    payment = DARJ if fixture == "darj" else request.getfixturevalue(fixture)
    make_remittance = (lambda p: darj_remittance("237", p)) if fixture == "darj" else _remittance
    generator = pagfor.BradescoPagForGenerator()
    invalid = generator.generate(make_remittance(pagfor.BradescoTaxSegmentBPayment(payment, ())), **profile)
    implicit = generator.generate(make_remittance(pagfor.BradescoTaxSegmentBPayment(payment, (tax_segment_b(),))))
    assert invalid.content is None and invalid.errors[0].field == "segments_b"
    assert implicit.content is None and implicit.errors


def test_compatibility_tax_b_refuses_more_than_99999_physical_details(ipva):
    wrapped = pagfor.BradescoTaxSegmentBPayment(ipva, (tax_segment_b(),) * 99999)
    result = pagfor.BradescoPagForGenerator().generate(
        _remittance(wrapped), tax_profile="febraban_compatibility",
    )
    assert result.content is None and result.errors[0].field == "payments"


def test_vehicle_return_preserves_repeated_b_for_manual_review():
    b1, b2 = complement("B", 2), complement("B", 3, (18, "SEGUNDO"))
    item = pagfor.parse_bradesco_tax_return(
        contents(batch(_vehicle_return_n("25"), b1, b2, form="25", total=12345)), production=True,
    ).batches[0].payments[0]
    assert item.raw_b_complement == b1.decode("latin-1")
    assert item.raw_b_complements == (b1.decode("latin-1"), b2.decode("latin-1"))
    assert item.is_settled is False


def test_darj_return_repeated_b_is_bradesco_only_and_ordered():
    b1, b2 = _b("237", 2), _b("237", 3)
    item = _payment("237", _n8("237"), b1, b2)
    assert item.raw_b_complement == b1.decode("latin-1")
    assert item.raw_b_complements == (b1.decode("latin-1"), b2.decode("latin-1"))
    assert item.is_settled is False
    with pytest.raises(ValueError):
        _payment("237", _n8("237"), _w("237", 2), _b("237", 3))
    with pytest.raises(ValueError):
        _payment("033", _n8("033"), _b("033", 2), _b("033", 3))
