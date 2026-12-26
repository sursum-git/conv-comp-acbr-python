from dataclasses import replace

import pytest

import pagfor
from pagfor import banrisul
from test_pagfor_acbr_darj import DARJ
from test_pagfor_banrisul import boleto, concession, gps, remittance
from test_pagfor_banrisul_boleto_cancellation import BARCODES


def test_inclusion_combines_modalities_preserving_each_physical_batch(remittance, concession, gps):
    generator = pagfor.BanrisulPagForGenerator()
    lots = (remittance, replace(remittance, payments=(concession,)), replace(remittance, payments=(gps,)))
    singles = [generator.generate(lot).content.decode("ascii").splitlines() for lot in lots]
    result = generator.generate_batches(lots)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    expected = [row[:3] + f"{number:04d}" + row[7:]
                for number, single in enumerate(singles, 1) for row in single[1:-1]]
    assert rows[1:-1] == expected
    assert rows[-1][17:35] == f"{3:06d}{len(rows):06d}000000"


def test_single_batch_is_identical_to_existing_api(remittance):
    generator = pagfor.BanrisulPagForGenerator()
    assert generator.generate_batches((remittance,)).content == generator.generate(remittance).content


def test_mixed_inclusion_and_cancellation_preserve_existing_bytes(remittance, concession):
    generator = pagfor.BanrisulPagForGenerator()
    lot = replace(remittance, payments=(concession,))
    options = dict(original_agreement_code="0042", last_file_sequence=77)
    single = generator.generate_concession_cancellation(lot, **options).content.decode("ascii").splitlines()
    result = generator.generate_batches((remittance, lot), operations=("include", "cancel_concession"), **options)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[5:-1] == [row[:3] + "0002" + row[7:] for row in single[1:-1]]
    assert rows[6][13:17] == "O999"


def test_mixed_cancellation_modes_preserve_unitary_rules(remittance, boleto):
    generator = pagfor.BanrisulPagForGenerator()
    item = replace(boleto, barcode=BARCODES["041"][0])
    lots = (remittance, replace(remittance, payments=(item,)))
    result = generator.generate_batches(lots, operations=("cancel_transfer", "cancel_boleto"),
                                        original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[13:17] for row in rows if row[7] == "3"] == ["A999", "B   ", "J999", "J 01"]


@pytest.mark.parametrize("duplicate,field", [("barcode", "barcode"), ("reference", "payer_reference"),
                                             ("bank_reference", "our_number")])
def test_boleto_cancellations_reject_cross_lot_duplicate_identities(remittance, boleto, duplicate, field):
    first = replace(boleto, barcode=BARCODES["041"][0], payer_reference="1", our_number="3")
    second = replace(boleto, barcode=BARCODES["041"][1], payer_reference="2", our_number="4")
    changes = {"barcode": {"barcode": first.barcode}, "reference": {"payer_reference": "01"},
               "bank_reference": {"our_number": "03"}}
    second = replace(second, **changes[duplicate])
    lots = (replace(remittance, payments=(first,)), replace(remittance, payments=(second,)))
    result = pagfor.BanrisulPagForGenerator().generate_batches(
        lots, operations=("cancel_boleto", "cancel_boleto"), original_agreement_code="0042", last_file_sequence=77,
    )
    assert result.content is None and result.errors[0].field == field
    assert result.errors[0].reference == second.payer_reference


def test_cancellation_requires_matching_agreement_and_next_sequence(remittance, concession):
    lots = (remittance, replace(remittance, payments=(concession,)))
    result = pagfor.BanrisulPagForGenerator().generate_batches(
        lots, operations=("include", "cancel_concession"), original_agreement_code="0042", last_file_sequence=76,
    )
    assert result.content is None and result.errors[0].field == "sequence"


def test_batches_require_shared_context_and_enforce_lot_limit(remittance):
    generator = pagfor.BanrisulPagForGenerator()
    assert generator.generate_batches(()).errors[0].field == "remittances"
    assert generator.generate_batches((remittance,) * 9999).errors[0].field == "remittances"
    result = generator.generate_batches((remittance, replace(remittance, sequence=79)))
    assert result.content is None and result.errors[0].field == "sequence"


def test_invalid_payment_container_returns_diagnostic(remittance):
    invalid = replace(remittance, payments=123)
    result = pagfor.BanrisulPagForGenerator().generate_batches((invalid,))
    assert result.content is None and result.errors[0].field == "payments"


def test_rejects_later_invalid_batch_atomically(remittance, concession):
    invalid = replace(concession, barcode="invalid", payer_reference="BAD")
    result = pagfor.BanrisulPagForGenerator().generate_batches((remittance, replace(remittance, payments=(invalid,))))
    assert result.content is None and result.errors[0].field == "barcode"
    assert result.errors[0].reference == "BAD"


@pytest.mark.parametrize("operations", [("include",), ("unknown", "include"), ["include", "include"]])
def test_rejects_invalid_operations_without_output(remittance, operations):
    result = pagfor.BanrisulPagForGenerator().generate_batches((remittance, remittance), operations=operations)
    assert result.content is None and result.errors[0].field == "operations"


def test_darj_explicit_profile_applies_only_to_its_lot(remittance):
    generator = pagfor.BanrisulPagForGenerator()
    lots = (remittance, replace(remittance, payments=(DARJ,)))
    result = generator.generate_batches(lots, darj_profile="acbr_compatibility")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[9:13] for row in rows if row[7] == "1"] == ["2001", "2221"]
    assert generator.generate_batches(lots).errors
    assert generator.generate_batches((remittance,), darj_profile="acbr_compatibility").errors


def test_file_physical_record_limit_is_atomic(remittance, monkeypatch):
    monkeypatch.setattr(banrisul, "_MAX_FILE_RECORDS", 9)
    result = pagfor.BanrisulPagForGenerator().generate_batches((remittance, remittance))
    assert result.content is None and result.errors[0].field == "remittances"
