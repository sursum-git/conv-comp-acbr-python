from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from efd_fiscal.models import (
    Assessment, DocumentAdjustment, DocumentDirection, DocumentStatus, EfdInput,
    Establishment, FiscalDocument, FiscalItem, Product, Unit,
)


_NUMERIC_KEY = "23270112345678000195550010000000421123456786"
_ALPHANUMERIC_KEY = "232701AB123456000110550010000000421123456781"


def fiscal_document(direction, *, icms="0", ipi=None, adjustments=(), status=DocumentStatus.REGULAR):
    return FiscalDocument(
        _NUMERIC_KEY, "42", "001", date(2027, 1, 7), direction, status=status,
        items=(FiscalItem(
            Product("ITEM", "Item", Unit("UN", "Unidade"), "00"), Decimal("1"), Decimal("100"),
            "5101" if direction is DocumentDirection.EXIT else "1101", "000", icms_value=Decimal(icms),
            ipi_cst="50" if ipi is not None else None, ipi_base=Decimal("100") if ipi is not None else None,
            ipi_value=Decimal(ipi) if ipi is not None else None,
        ),),
        adjustments=adjustments,
    )


def input_for(assessment, *, industrial=False, documents=()):
    return EfdInput(
        Establishment("12345678000190", "Indústria", "CE", "060000015", "2304400", "A", industrial),
        date(2027, 1, 1),
        date(2027, 1, 31),
        documents,
        assessment,
    )


def test_no_movement_still_emits_zero_assessment():
    from efd_fiscal.blocks.assessment import build_block_e
    from efd_fiscal.records import serialize_bytes

    records = build_block_e(input_for(Assessment(no_movement=True)))

    assert serialize_bytes(records) == (
        b"|E001|0|\r\n"
        b"|E100|01012027|31012027|\r\n"
        b"|E110|0|0|0|0|0|0|0|0|0|0|0|0|0|0|\r\n"
        b"|E990|4|\r\n"
    )


@pytest.mark.parametrize("assessment", [None, Assessment()])
def test_absence_of_assessment_does_not_imply_no_movement(assessment):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

    assert failure.value.diagnostic.record == "E110"


def test_icms_preserves_adjustments_and_obligations_in_layout_order():
    from efd_fiscal.blocks.assessment import build_block_e
    from efd_fiscal.models import (
        AdjustmentDocument,
        IcmsAdditionalInfo,
        IcmsAdjustment,
        IcmsAdjustmentDetail,
        IcmsObligation,
    )
    from efd_fiscal.records import serialize_bytes

    adjustment = IcmsAdjustment(
        "CE000001", Decimal("5"), "Ajuste", benefit_indicator="1",
        details=(IcmsAdjustmentDetail("D123", "P234", "0", "Despacho"),),
        documents=(AdjustmentDocument("55", "42", date(2027, 1, 7), Decimal("5"),
                                      participant_code="P01", series="001", access_key=_ALPHANUMERIC_KEY),),
    )
    assessment = Assessment(
        icms_debits=Decimal("100"), icms_credits=Decimal("20"),
        icms_due=Decimal("78"), icms_carryforward=Decimal("0"),
        icms_previous_credit=Decimal("4"),
        icms_document_debits=Decimal("1"), icms_document_credits=Decimal("2"),
        icms_document_deductions=Decimal("2"), icms_document_special_debits=Decimal("3"),
        icms_adjustments=(adjustment,),
        icms_additional_info=(IcmsAdditionalInfo("CE000001", Decimal("8"), "Informação"),),
        icms_obligations=(IcmsObligation("000", Decimal("81"), date(2027, 2, 15), "1015", date(2027, 1, 1)),),
    )

    adjustments = tuple(
        DocumentAdjustment(code, "Ajuste do documento", icms_value=Decimal(value))
        for code, value in [("CE300001", "1"), ("CE000001", "2"), ("CE600001", "2"), ("CE700001", "3")]
    )
    records = build_block_e(input_for(assessment, documents=(
        fiscal_document(DocumentDirection.EXIT, icms="100", adjustments=adjustments),
        fiscal_document(DocumentDirection.ENTRY, icms="20"),
    )))

    assert [record.code for record in records] == [
        "E001", "E100", "E110", "E111", "E112", "E113", "E115", "E116", "E990",
    ]
    assert serialize_bytes(records[2:]) == (
        b"|E110|100|1|5|0|20|2|0|0|4|80|2|78|0|3|\r\n"
        b"|E111|CE000001|Ajuste|5|1|\r\n"
        b"|E112|D123|P234|0|Despacho||\r\n"
        b"|E113|P01|55|001||42|07012027||5|232701AB123456000110550010000000421123456781|\r\n"
        b"|E115|CE000001|8|Informa\xe7\xe3o|\r\n"
        b"|E116|000|81|15022027|1015|||||012027|\r\n"
        b"|E990|9|\r\n"
    )


def test_icms_owed_requires_matching_obligations():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal("20"), icms_credits=Decimal("0"),
                            icms_due=Decimal("20"), icms_carryforward=Decimal("0"))
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, documents=(fiscal_document(DocumentDirection.EXIT, icms="20"),)))

    assert failure.value.diagnostic.record == "E116"


def test_icms_credit_balance_must_match_totals():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal("0"), icms_credits=Decimal("20"),
                            icms_due=Decimal("0"), icms_carryforward=Decimal("10"))
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, documents=(fiscal_document(DocumentDirection.ENTRY, icms="20"),)))

    assert failure.value.diagnostic.field == "VL_SLD_CREDOR_TRANSPORTAR"


def test_industrial_period_requires_ipi_assessment_or_explicit_no_movement():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal("0"), icms_credits=Decimal("0"),
                            icms_due=Decimal("0"), icms_carryforward=Decimal("0"))
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, industrial=True))

    assert failure.value.diagnostic.record == "E500"
    records = build_block_e(input_for(replace(assessment, no_movement=True), industrial=True))
    assert [record.code for record in records] == ["E001", "E100", "E110", "E500", "E520", "E990"]
    assert records[-2].fields == (Decimal("0"),) * 7


def test_ipi_preserves_consolidation_and_adjustment_document():
    from efd_fiscal.blocks.assessment import build_block_e
    from efd_fiscal.models import AdjustmentDocument, IpiAdjustment, IpiAssessment, IpiConsolidation
    from efd_fiscal.records import serialize_bytes

    zero = Decimal("0")
    assessment = Assessment(icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=zero)
    ipi = IpiAssessment(
        previous_credit=Decimal("2"), debits=Decimal("10"), credits=zero,
        carryforward=zero, due=Decimal("9"),
        consolidations=(IpiConsolidation("5101", "50", Decimal("110"), Decimal("100"), Decimal("10")),),
        adjustments=(IpiAdjustment("0", Decimal("1"), "101", "3", "Complemento",
                                   documents=(AdjustmentDocument("55", "42", date(2027, 1, 7), Decimal("1"),
                                              series="001", access_key=_NUMERIC_KEY),)),),
    )
    records = build_block_e(input_for(replace(assessment, ipi=ipi), industrial=True,
                                     documents=(fiscal_document(DocumentDirection.EXIT, ipi="10"),)))

    assert serialize_bytes(records[3:]) == (
        b"|E500|0|01012027|31012027|\r\n"
        b"|E510|5101|50|110|100|10|\r\n"
        b"|E520|2|10|0|1|0|0|9|\r\n"
        b"|E530|0|1|101|3||Complemento|\r\n"
        b"|E531||55|001||42|07012027||1|23270112345678000195550010000000421123456786|\r\n"
        b"|E990|9|\r\n"
    )


@pytest.mark.parametrize(
    "field, record",
    [("requires_icms_st_assessment", "E200"), ("requires_interstate_difal_assessment", "E300")],
)
def test_unsupported_assessment_cannot_be_dropped(field, record):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = replace(Assessment(no_movement=True), **{field: True})
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

    assert failure.value.diagnostic.code == "UNSUPPORTED_ASSESSMENT"
    assert failure.value.diagnostic.record == record


@pytest.mark.parametrize("direction, field", [
    (DocumentDirection.EXIT, "VL_TOT_DEBITOS"), (DocumentDirection.ENTRY, "VL_TOT_CREDITOS"),
])
def test_icms_disagrees_with_documents(direction, field):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal(0), icms_credits=Decimal(0),
                            icms_due=Decimal(0), icms_carryforward=Decimal(0))
    documents = (fiscal_document(direction, icms="10"),)
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, documents=documents))

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("E110", field)


def test_ipi_consolidation_cannot_disagree_with_the_reported_operation():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e
    from efd_fiscal.models import IpiAssessment, IpiConsolidation

    zero = Decimal(0)
    ipi = IpiAssessment(zero, Decimal(11), zero, zero, Decimal(11), consolidations=(
        IpiConsolidation("5101", "50", Decimal(110), Decimal(100), Decimal(11)),
    ))
    assessment = Assessment(icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=zero, ipi=ipi)

    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, industrial=True,
                                 documents=(fiscal_document(DocumentDirection.EXIT, ipi="10"),)))

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("E510", "VL_IPI")


@pytest.mark.parametrize("code, number, field", [("019", None, "COD_AJ"), ("101", "42", "NUM_DOC")])
def test_ipi_document_adjustment_rejects_invalid_code_or_number(code, number, field):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e
    from efd_fiscal.models import AdjustmentDocument, IpiAdjustment, IpiAssessment

    zero = Decimal(0)
    reference = AdjustmentDocument("55", "42", date(2027, 1, 7), Decimal(1), series="001", access_key=_NUMERIC_KEY)
    adjustment = IpiAdjustment("0", Decimal(1), code, "3", "Estorno", number, (reference,))
    ipi = IpiAssessment(zero, zero, zero, zero, Decimal(1), adjustments=(adjustment,))
    assessment = Assessment(icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=zero, ipi=ipi)

    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment, industrial=True))

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("E530", field)


@pytest.mark.parametrize("key", ["A" * 44, _NUMERIC_KEY[:-1] + "7", "23270212345678000195550010000000421123456780"])
@pytest.mark.parametrize("record", ["E113", "E531"])
def test_adjustment_document_key_matches_nfe_format_dv_and_issue_month(key, record):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e
    from efd_fiscal.models import AdjustmentDocument, IcmsAdjustment, IpiAdjustment, IpiAssessment

    zero = Decimal(0)
    reference = AdjustmentDocument("55", "42", date(2027, 1, 7), Decimal(1),
                                   series="001", participant_code="P01", access_key=key)
    assessment = Assessment(icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=zero)
    if record == "E113":
        assessment = replace(assessment, icms_adjustments=(IcmsAdjustment("CE000001", Decimal(1), documents=(reference,)),))
    else:
        adjustment = IpiAdjustment("0", Decimal(1), "101", "3", "Estorno", documents=(reference,))
        assessment = replace(assessment, ipi=IpiAssessment(zero, zero, zero, zero, Decimal(1), adjustments=(adjustment,)))

    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

    assert failure.value.diagnostic.code == "INVALID_ASSESSMENT_DOCUMENT"
    assert failure.value.diagnostic.record == record


@pytest.mark.parametrize("model, key", [("65", None), ("57", _NUMERIC_KEY), ("76", None)])
def test_e113_rejects_other_electronic_document_models(model, key):
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e
    from efd_fiscal.models import AdjustmentDocument, IcmsAdjustment

    zero = Decimal(0)
    reference = AdjustmentDocument(model, "42", date(2027, 1, 7), Decimal(1), access_key=key)
    assessment = Assessment(
        icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=Decimal(1),
        icms_adjustments=(IcmsAdjustment("CE020001", Decimal(1), documents=(reference,)),),
    )

    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

    diagnostic = failure.value.diagnostic
    assert (diagnostic.code, diagnostic.record, diagnostic.field) == (
        "UNSUPPORTED_ASSESSMENT_DOCUMENT_MODEL", "E113", "COD_MOD",
    )


def test_e113_keeps_conventional_reference_without_electronic_key():
    from efd_fiscal.blocks.assessment import build_block_e
    from efd_fiscal.models import AdjustmentDocument, IcmsAdjustment

    zero = Decimal(0)
    reference = AdjustmentDocument("04", "42", date(2027, 1, 7), Decimal(1), participant_code="P01")
    assessment = Assessment(
        icms_debits=zero, icms_credits=zero, icms_due=zero, icms_carryforward=Decimal(1),
        icms_adjustments=(IcmsAdjustment("CE020001", Decimal(1), documents=(reference,)),),
    )

    record = next(record for record in build_block_e(input_for(assessment)) if record.code == "E113")

    assert record.fields == ("P01", "04", None, None, "42", date(2027, 1, 7), None, Decimal(1), None)
