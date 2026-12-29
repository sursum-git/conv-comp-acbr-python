"""Composição CECRED de lotes independentes em arquivo CNAB 240."""

from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import CecredPagForGenerator
from test_pagfor_acbr_darj import DARJ
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_cecred import boleto, concession, remittance  # noqa: F401
from test_pagfor_cecred_pix import payment as pix_payment


def test_mixed_batches_preserve_records_and_options(remittance, boleto, concession):
    generator = CecredPagForGenerator()
    batches = (remittance, replace(remittance, payments=(boleto,)), replace(remittance, payments=(concession,)))
    options = ({}, {"dda": True}, {"concession_profile": "acbr_compatibility",
                                   "concession_service": "22", "concession_form": "11"})
    originals = [generator.generate(batch, **opts) for batch, opts in zip(batches, options)]
    result = generator.generate_batches(batches, batch_options=options)
    assert all(not original.errors for original in originals) and not result.errors
    rows = result.content.decode("ascii").splitlines()
    expected = []
    for number, original in enumerate(originals, 1):
        expected.extend(row[:3] + f"{number:04d}" + row[7:]
                        for row in original.content.decode("ascii").splitlines()[1:-1])
    assert rows[1:-1] == expected
    assert rows[-1][17:29] == f"000003{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)
    assert generator.generate_batches((remittance,)).content == generator.generate(remittance).content


def test_pix_profiles_remain_separate_from_legacy_batches(remittance):
    generator = CecredPagForGenerator()
    pix = replace(remittance, payments=(pix_payment(),))
    pix2 = replace(pix, payments=(replace(pix.payments[0], reference="REF-PIX-2"),))
    options = ({"pix_profile": "ailos_103"}, {"pix_profile": "ailos_103"})
    assert generator.generate_batches((pix, pix2), batch_options=options).content == generator.generate_pix_batches((pix, pix2)).content
    mixed = generator.generate_batches((remittance, pix), batch_options=({}, options[0]))
    assert mixed.content is None and mixed.errors[0].field == "remittances"


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "02"}, "account_type"),
    ({"account_type": "03"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_rejects_unrepresented_origin_in_all_legacy_profiles(remittance, boleto, concession, changes, field):
    generator = CecredPagForGenerator()
    scenarios = (
        (remittance.payments[0], {}),
        (boleto, {}),
        (concession, {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
        (_gps(), {"tax_profile": "acbr_compatibility"}),
        (DARJ, {"darj_profile": "acbr_compatibility"}),
    )
    for payment, options in scenarios:
        batch = replace(remittance, payments=(payment,))
        assert not generator.generate(batch, **options).errors
        origin = replace(batch.company.bank_account, **changes)
        invalid = replace(batch, company=replace(batch.company, bank_account=origin))
        results = (generator.generate(invalid, **options),
                   generator.generate_batches((invalid,), batch_options=(options,)))
        assert all(result.content is None and result.errors[0].field == field for result in results)
    boleto_batch = replace(invalid, payments=(boleto,))
    assert generator.generate_boleto_cancellation(boleto_batch).errors[0].field == field


def test_checking_origin_and_pix_origin_validation_are_preserved(remittance):
    generator = CecredPagForGenerator()
    origin = replace(remittance.company.bank_account, account_type="01")
    batch = replace(remittance, company=replace(remittance.company, bank_account=origin))
    assert not generator.generate(batch).errors
    pix = replace(batch, payments=(pix_payment(),))
    assert not generator.generate(pix, pix_profile="ailos_103").errors
    for changes in ({"account_type": "03"}, {"payment_account_number": "12345678901234567890"}):
        bad_origin = replace(origin, **changes)
        invalid = replace(pix, company=replace(pix.company, bank_account=bad_origin))
        for result in (generator.generate(invalid, pix_profile="ailos_103"),
                       generator.generate_pix_batches((invalid,)),
                       generator.generate_batches((invalid,), batch_options=({"pix_profile": "ailos_103"},))):
            assert result.content is None and result.errors[0].field == "account_type"


def test_cancellation_and_validation_are_atomic(remittance, boleto):
    generator = CecredPagForGenerator()
    first = replace(remittance, payments=(boleto,))
    second = replace(first, payments=(replace(boleto, our_number="outro"),))
    opts = ({"operation": "cancel_boleto"}, {"operation": "cancel_boleto"})
    result = generator.generate_batches((first, second), batch_options=opts)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[14:17] for row in rows if row[13] == "J" and row[14] != " "] == ["999", "999"]
    duplicate = generator.generate_batches((first, first), batch_options=opts)
    assert duplicate.content is None and duplicate.errors[0].field == "our_number"
    invalid = replace(remittance, payments=(replace(remittance.payments[0], amount=Decimal("0")),))
    assert generator.generate_batches((remittance, invalid)).content is None
    incompatible = generator.generate_batches((remittance, replace(remittance, sequence=remittance.sequence + 1)))
    assert incompatible.content is None and incompatible.errors[0].field == "sequence"
    assert generator.generate_batches((first,), batch_options=({"operation": "cancel_boleto", "dda": True},)).errors
