from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from efd_fiscal.models import Assessment, EfdInput, Establishment


def input_for(assessment, *, industrial=False):
    return EfdInput(
        Establishment("12345678000190", "Indústria", "CE", "060000015", "2304400", "A", industrial),
        date(2027, 1, 1),
        date(2027, 1, 31),
        (),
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
                                      participant_code="P01", series="001", access_key="A" * 44),),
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

    records = build_block_e(input_for(assessment))

    assert [record.code for record in records] == [
        "E001", "E100", "E110", "E111", "E112", "E113", "E115", "E116", "E990",
    ]
    assert serialize_bytes(records[2:]) == (
        b"|E110|100|1|5|0|20|2|0|0|4|80|2|78|0|3|\r\n"
        b"|E111|CE000001|Ajuste|5|1|\r\n"
        b"|E112|D123|P234|0|Despacho||\r\n"
        b"|E113|P01|55|001||42|07012027||5|" + b"A" * 44 + b"|\r\n"
        b"|E115|CE000001|8|Informa\xe7\xe3o|\r\n"
        b"|E116|000|81|15022027|1015|||||012027|\r\n"
        b"|E990|9|\r\n"
    )


def test_icms_owed_requires_matching_obligations():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal("20"), icms_credits=Decimal("0"),
                            icms_due=Decimal("20"), icms_carryforward=Decimal("0"))
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

    assert failure.value.diagnostic.record == "E116"


def test_icms_credit_balance_must_match_totals():
    from efd_fiscal.blocks.assessment import AssessmentError, build_block_e

    assessment = Assessment(icms_debits=Decimal("0"), icms_credits=Decimal("20"),
                            icms_due=Decimal("0"), icms_carryforward=Decimal("10"))
    with pytest.raises(AssessmentError) as failure:
        build_block_e(input_for(assessment))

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
        adjustments=(IpiAdjustment("0", Decimal("1"), "019", "3", "Complemento",
                                   documents=(AdjustmentDocument("55", "42", date(2027, 1, 7), Decimal("1"),
                                              series="001", access_key="K" * 44),)),),
    )
    records = build_block_e(input_for(replace(assessment, ipi=ipi), industrial=True))

    assert serialize_bytes(records[3:]) == (
        b"|E500|0|01012027|31012027|\r\n"
        b"|E510|5101|50|110|100|10|\r\n"
        b"|E520|2|10|0|1|0|0|9|\r\n"
        b"|E530|0|1|019|3||Complemento|\r\n"
        b"|E531||55|001||42|07012027||1|" + b"K" * 44 + b"|\r\n"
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
