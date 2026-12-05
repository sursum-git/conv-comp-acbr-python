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


@pytest.mark.parametrize("cpf", ["52998224724", "11111111111"])
def test_invalid_accountant_cpf_blocks_file(full_input, cpf):
    result = generate(replace(full_input, accountant=replace(full_input.accountant, cpf=cpf)))
    assert any((d.record, d.field) == ("0100", "CPF") for d in result.errors)
    assert result.sha256 is None and result.content is None


@pytest.mark.parametrize("cst", ["030", "040", "041", "050", "060"])
def test_no_own_icms_credit_for_exempt_or_previously_withheld_item(full_input, cst):
    incoming, outgoing = full_input.documents
    invalid = replace(incoming.items[0], icms_cst=cst)
    result = generate(replace(full_input, documents=(replace(incoming, items=(invalid,)), outgoing)))
    assert any((d.code, d.field) == ("UNSUPPORTED_TAX_COMBINATION", "CST_ICMS") for d in result.errors)
    assert result.content is None


def test_trading_unit_without_conversion_is_diagnostic(full_input):
    from efd_fiscal import Unit
    incoming, outgoing = full_input.documents
    item = replace(incoming.items[0], unit=Unit("CX", "Caixa"))
    result = generate(replace(full_input, documents=(replace(incoming, items=(item,)), outgoing)))
    assert any((d.record, d.field) == ("0220", "FAT_CONV") for d in result.errors)
    assert result.content is None


def test_use_and_consumption_item_can_use_a_different_commercial_unit(full_input):
    from efd_fiscal import Unit
    incoming, outgoing = full_input.documents
    product = replace(incoming.items[0].product, code="INS", item_type="07")
    item = replace(incoming.items[0], product=product, unit=Unit("CX", "Caixa"))
    result = generate(replace(full_input, documents=(replace(incoming, items=(item,)), outgoing)))
    assert result.errors == ()
    assert b"|C170|1|INS||1|CX|" in result.content
    assert b"|0190|CX|Caixa|" in result.content
    assert b"|0200|INS|Mercadoria|||UN|07|" in result.content
    assert "0220" not in result.record_counts


@pytest.mark.parametrize("quantity, allowed", [("1.12345", True), ("1.123456", False)])
def test_c170_quantity_decimal_places(full_input, quantity, allowed):
    incoming, outgoing = full_input.documents
    item = replace(incoming.items[0], quantity=Decimal(quantity))
    result = generate(replace(full_input, documents=(replace(incoming, items=(item,)), outgoing)))
    if allowed:
        assert result.errors == ()
        assert b"|1,12345|UN|" in result.content
    else:
        assert any((d.record, d.field) == ("C170", "QTD") for d in result.errors)
        assert result.content is None


@pytest.mark.parametrize("doc_index, cst", [(0, "02"), (0, "05"), (1, "52"), (1, "55")])
def test_exempt_ipi_cannot_reach_assessment_even_when_reported_totals_match(full_input, doc_index, cst):
    docs = list(full_input.documents)
    doc = docs[doc_index]
    docs[doc_index] = replace(doc, items=(replace(doc.items[0], ipi_cst=cst),))
    ipi = full_input.assessment.ipi
    groups = list(ipi.consolidations)
    groups[doc_index] = replace(groups[doc_index], cst=cst)
    assessment = replace(full_input.assessment, ipi=replace(ipi, consolidations=tuple(groups)))
    data = replace(full_input, documents=tuple(docs), assessment=assessment)
    result = generate(data)
    assert any(d.code == "UNSUPPORTED_TAX_COMBINATION" and d.field == "CST_IPI" for d in result.errors)
    assert result.content is None
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e
    with pytest.raises(AssessmentError) as failure:
        build_block_e(data)
    assert failure.value.diagnostic.record == "E510"


@pytest.mark.parametrize("name", ["total", "icms_base", "pis_value", "fcp_own_value"])
def test_item_monetary_fields_require_cent_precision(full_input, name):
    doc, other = full_input.documents
    item = replace(doc.items[0], **{name: Decimal("0.001")})
    result = generate(replace(full_input, documents=(replace(doc, items=(item,), total=None), other)))
    assert any(d.code == "INVALID_MONETARY_PRECISION" for d in result.errors)
    assert result.content is None


def test_explicit_invoice_total_must_serialize_in_cents(full_input):
    doc, other = full_input.documents
    result = generate(replace(full_input, documents=(replace(doc, total=Decimal("55.000")), other)))
    assert any((d.record, d.field) == ("C100", "VL_DOC") for d in result.errors)
    assert result.content is None


@pytest.mark.parametrize("total, ok", [("1.01", True), ("1.00", False)])
def test_inventory_rounds_quantity_times_unit_value_to_cents(full_input, total, ok):
    inv = full_input.inventory
    item = replace(inv.items[0], quantity=Decimal("0.500"), unit_value=Decimal("2.010"), total=Decimal(total))
    result = generate(replace(full_input, inventory=replace(inv, items=(item,), total=item.total)))
    if ok:
        assert result.errors == ()
    else:
        assert any((d.record, d.field) == ("H010", "VL_ITEM") for d in result.errors)
        assert result.content is None


def test_invalid_0200_type_referenced_only_by_inventory_is_rejected(full_input):
    product = replace(full_input.products[0], code="H_ONLY", item_type="98")
    snapshot = full_input.inventory
    stock = replace(snapshot.items[0], product_code=product.code)
    result = generate(replace(full_input, inventory=replace(snapshot, items=(stock,)),
                              products=(*full_input.products, product)))
    assert any((d.record, d.field, d.reference) == ("0200", "TIPO_ITEM", "H_ONLY") for d in result.errors)
    assert result.content is None
