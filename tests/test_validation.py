from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from efd_fiscal import Diagnostic, GenerationResult


def generate(data):
    from efd_fiscal import EfdFiscalGenerator
    return EfdFiscalGenerator().generate(data)


def test_aggregate_block_errors_leaves_no_artifact(full_input):
    data = replace(full_input, accountant=None, assessment=None,
                   inventory=replace(full_input.inventory, total=Decimal("1")),
                   accounts=(replace(full_input.accounts[0], nature_code="XX"),))
    result = generate(data)
    assert {e.record for e in result.errors} >= {"0100", "0500", "E110", "H005"}
    assert result.content is None and result.sha256 is None and not result.record_counts


def test_unknown_tax_combination_blocks_export(full_input):
    doc = full_input.documents[0]
    invalid = replace(doc, items=(replace(doc.items[0], icms_cst="999"),))
    result = generate(replace(full_input, documents=(invalid, *full_input.documents[1:])))
    assert result.errors[0].code == "UNSUPPORTED_TAX_COMBINATION"
    assert result.errors[0].reference == doc.access_key
    assert result.content is None


@pytest.mark.parametrize("change, code", [
    (dict(total=Decimal("1")), "DOCUMENT_TOTAL_MISMATCH"),
    (dict(issue_date=date(2027, 2, 1)), "DOCUMENT_OUTSIDE_PERIOD"),
    (dict(access_key="A" * 44), "INVALID_ACCESS_KEY"),
    (dict(participant=None), "MISSING_PARTICIPANT"),
])
def test_invalid_document_blocks_export(full_input, change, code):
    result = generate(replace(full_input, documents=(replace(full_input.documents[0], **change),)))
    assert code in {d.code for d in result.errors}
    assert result.content is None and result.sha256 is None


def test_unsupported_period_blocks_export(full_input):
    result = generate(replace(full_input, period_start=date(2026, 1, 1), period_end=date(2026, 1, 31)))
    assert any(e.code == "UNSUPPORTED_PERIOD" for e in result.errors)
    assert result.content is None


def test_no_artifact_hash_on_failure_and_counts_are_defensive_copy():
    with pytest.raises(ValueError):
        GenerationResult(sha256="123", errors=(Diagnostic("ERR", "erro"),))
    counts = {"0000": 1}
    result = GenerationResult(record_counts=counts)
    counts["0000"] = 5
    assert result.record_counts["0000"] == 1


def test_nonfinite_and_mistyped_fiscal_values_are_diagnostics(full_input):
    doc = full_input.documents[0]
    item = replace(doc.items[0], total=Decimal("NaN"), quantity=1.25)
    result = generate(replace(full_input, documents=(replace(doc, items=(item,)),)))
    assert {error.code for error in result.errors} == {"INVALID_INPUT_TYPE", "INVALID_NUMBER"}
    assert result.content is None


def test_unknown_product_in_adjustment_returns_reference(full_input):
    from efd_fiscal import DocumentAdjustment
    adjustment = DocumentAdjustment("CE90000001", "Observação", item_code="X",
                                    observation_code="O1", observation_text="Observação")
    incoming, outgoing = full_input.documents
    result = generate(replace(full_input, documents=(replace(incoming, adjustments=(adjustment,)), outgoing)))
    assert any(e.record == "C197" and e.reference == "X" for e in result.errors)
    assert result.content is None


def test_invalid_ipi_or_missing_icms_tax_details_block_integration(full_input):
    doc = full_input.documents[0]
    bad = replace(doc.items[0], icms_base=None, ipi_cst="99")
    result = generate(replace(full_input, documents=(replace(doc, items=(bad,)), *full_input.documents[1:])))
    assert {e.field for e in result.errors} >= {"VL_BC_ICMS", "CST_IPI"}
    assert result.content is None
