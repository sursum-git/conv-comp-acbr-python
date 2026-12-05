"""Registros de apuração mensal de ICMS próprio e IPI do leiaute 021."""

import re
from decimal import Decimal

from ..diagnostics import Diagnostic
from ..models import AdjustmentDocument, Assessment, DocumentDirection, DocumentStatus, EfdInput, FiscalDocument, IpiAssessment
from ..nfe import matches_nfe_key
from ..records import Record
from .base import build_block


_ZERO = Decimal("0")
IPI_WITHOUT_TAX = frozenset({"01", "02", "03", "04", "05", "51", "52", "53", "54", "55"})
_PROCESS_ORIGINS = {"0", "1", "2", "9"}
_IPI_DEBIT_ADJUSTMENTS = {"101", "102", "103", "199"}
_IPI_CREDIT_ADJUSTMENTS = {"001", "002", "010", "011", "012", "013", "019", "098", "099"}
# Modelos convencionais na tabela 4.1.1 da NT EFD 2026.001.
_CONVENTIONAL_E113_MODELS = {
    "01", "1B", "02", "2D", "2E", "04", "06", "07", "08", "8B", "09", "10",
    "11", "13", "14", "15", "16", "18", "21", "22", "26", "27", "28", "29",
}


class AssessmentError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def _error(code: str, record: str, field: str, message: str) -> AssessmentError:
    return AssessmentError(Diagnostic(code, message, record=record, field=field))


def _amount(value: Decimal | None, record: str, field: str) -> Decimal:
    if value is None:
        raise _error("MISSING_ASSESSMENT_VALUE", record, field, "Informe o valor da apuração.")
    if not isinstance(value, Decimal) or not value.is_finite() or value.is_signed():
        raise _error("INVALID_ASSESSMENT_VALUE", record, field, "Informe um Decimal finito sem sinal.")
    if value.as_tuple().exponent < -2:
        raise _error("INVALID_ASSESSMENT_VALUE", record, field, "Informe no máximo duas casas decimais.")
    return value


def _expect_amount(record: str, field: str, value: Decimal, expected: Decimal) -> None:
    if value != expected:
        raise _error(
            "ASSESSMENT_TOTAL_MISMATCH", record, field,
            f"O valor informado ({value}) diverge do total correspondente ({expected}).",
        )


def _process_fields(
    record: str, number: str | None, origin: str | None, description: str | None,
) -> tuple[str | None, str | None, str | None]:
    if number and (origin not in _PROCESS_ORIGINS or not description):
        raise _error("INVALID_ASSESSMENT_PROCESS", record, "NUM_PROC", "Informe a origem e a descrição do processo.")
    if not number and (origin is not None or description is not None):
        raise _error("INVALID_ASSESSMENT_PROCESS", record, "NUM_PROC", "Informe o número do processo.")
    return number, origin, description


def _adjustment_document(code: str, document: AdjustmentDocument) -> Record:
    valid_number = re.fullmatch(r"[0-9]{1,9}", document.number)
    if not valid_number or int(document.number) == 0:
        raise _error("INVALID_ASSESSMENT_DOCUMENT", code, "NUM_DOC", "Informe um número de documento fiscal válido.")
    series = document.series
    if document.model == "55":
        if code == "E113" and not document.participant_code:
            raise _error("INVALID_ASSESSMENT_DOCUMENT", code, "COD_PART", "Informe o participante da NF-e.")
        if series and not re.fullmatch(r"[0-9]{1,3}", series):
            raise _error("INVALID_ASSESSMENT_DOCUMENT", code, "SER", "Informe uma série de NF-e válida.")
        if code == "E531":
            series = (series or "0").zfill(3)
        if not matches_nfe_key(document.access_key, document.issue_date, document.model, document.number, series or None):
            field = "CHV_DOCe" if code == "E113" else "CHV_NFE"
            raise _error("INVALID_ASSESSMENT_DOCUMENT", code, field, "A chave da NF-e é inválida ou diverge dos dados do documento.")
    elif code == "E531" and document.model != "01":
        raise _error("INVALID_ASSESSMENT_DOCUMENT", code, "COD_MOD", "O E531 aceita documentos de modelo 01 ou 55.")
    elif code == "E113" and document.model not in _CONVENTIONAL_E113_MODELS:
        raise _error(
            "UNSUPPORTED_ASSESSMENT_DOCUMENT_MODEL", code, "COD_MOD",
            f"O modelo {document.model} não é suportado no E113. O modelo eletrônico suportado é o 55 (NF-e).",
        )
    return Record(code, (
        document.participant_code, document.model, series, document.subseries, document.number,
        document.issue_date, document.item_code, _amount(document.value, code, "VL_AJ_ITEM"), document.access_key,
    ))


def _check_document_icms(assessment: Assessment, documents: tuple[FiscalDocument, ...], debits: Decimal, credits: Decimal) -> None:
    item_debits = item_credits = _ZERO
    adjustment_debits = adjustment_credits = adjustment_deductions = adjustment_special_debits = _ZERO
    for document in documents:
        for item in document.items:
            value = _ZERO if item.icms_value is None else _amount(item.icms_value, "C190", "VL_ICMS")
            if item.cfop == "1605" or (document.direction == DocumentDirection.EXIT and item.cfop != "5605"):
                item_debits += value
            else:
                item_credits += value
        for adjustment in document.adjustments:
            if adjustment.icms_value is None:
                continue
            kind = adjustment.code[2:3]
            calculation = adjustment.code[3:4]
            value = _amount(adjustment.icms_value, "C197", "VL_ICMS")
            if calculation in {"0", "3", "4", "5", "6", "7", "8"} and kind in {"3", "4", "5"}:
                adjustment_debits += value
            elif calculation in {"0", "3", "4", "5", "6", "7", "8"} and kind in {"0", "1", "2"}:
                adjustment_credits += value
            elif calculation == "0" and kind == "6":
                adjustment_deductions += value
            elif calculation == "0" and kind == "7":
                adjustment_special_debits += value

    _expect_amount("E110", "VL_TOT_DEBITOS", debits, item_debits)
    _expect_amount("E110", "VL_TOT_CREDITOS", credits, item_credits)
    _expect_amount("E110", "VL_AJ_DEBITOS", assessment.icms_document_debits, adjustment_debits)
    _expect_amount("E110", "VL_AJ_CREDITOS", assessment.icms_document_credits, adjustment_credits)
    _expect_amount("E110", "VL_TOT_DED", assessment.icms_document_deductions, adjustment_deductions)
    _expect_amount("E110", "DEB_ESP", assessment.icms_document_special_debits, adjustment_special_debits)


def _icms_records(data: EfdInput, assessment: Assessment, documents: tuple[FiscalDocument, ...]) -> list[Record]:
    def core_amount(value: Decimal | None, field: str) -> Decimal:
        if value is None and assessment.no_movement:
            return _ZERO
        return _amount(value, "E110", field)

    debits = core_amount(assessment.icms_debits, "VL_TOT_DEBITOS")
    credits = core_amount(assessment.icms_credits, "VL_TOT_CREDITOS")
    due = core_amount(assessment.icms_due, "VL_ICMS_RECOLHER")
    carryforward = core_amount(assessment.icms_carryforward, "VL_SLD_CREDOR_TRANSPORTAR")

    totals = [_ZERO] * 6
    children: list[Record] = []
    for adjustment in assessment.icms_adjustments:
        match = re.fullmatch(r"[A-Z]{2}0([0-5])[0-9]{4}", adjustment.code)
        if not match or not adjustment.code.startswith(data.establishment.state):
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E111", "COD_AJ_APUR", "Informe um código de ajuste de ICMS próprio da UF.")
        if adjustment.benefit_indicator not in {None, "0", "1", "2", "3", "9"}:
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E111", "IND_BENEFICIO", "Informe um indicador de benefício válido.")
        value = _amount(adjustment.value, "E111", "VL_AJ_APUR")
        totals[int(match[1])] += value
        children.append(Record("E111", (adjustment.code, adjustment.description, value, adjustment.benefit_indicator)))
        for detail in adjustment.details:
            process = _process_fields("E112", detail.process_number, detail.process_origin, detail.process_description)
            children.append(Record("E112", (detail.collection_document, *process, detail.description)))
        children.extend(_adjustment_document("E113", document) for document in adjustment.documents)

    for info in assessment.icms_additional_info:
        if not re.fullmatch(r"[A-Z0-9]{8}", info.code):
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E115", "COD_INF_ADIC", "Informe um código declaratório de oito caracteres.")
        children.append(Record("E115", (info.code, _amount(info.value, "E115", "VL_INF_ADIC"), info.description)))

    doc_debits = _amount(assessment.icms_document_debits, "E110", "VL_AJ_DEBITOS")
    doc_credits = _amount(assessment.icms_document_credits, "E110", "VL_AJ_CREDITOS")
    prior_credit = _amount(assessment.icms_previous_credit, "E110", "VL_SLD_CREDOR_ANT")
    deductions = _amount(assessment.icms_document_deductions, "E110", "VL_TOT_DED") + totals[4]
    special_debits = _amount(assessment.icms_document_special_debits, "E110", "DEB_ESP") + totals[5]
    _check_document_icms(assessment, documents, debits, credits)
    balance = debits + doc_debits + totals[0] + totals[1] - credits - doc_credits - totals[2] - totals[3] - prior_credit
    _expect_amount("E110", "VL_ICMS_RECOLHER", due, max(_ZERO, balance - deductions))
    _expect_amount("E110", "VL_SLD_CREDOR_TRANSPORTAR", carryforward, max(_ZERO, deductions - balance))

    obligation_total = _ZERO
    for obligation in assessment.icms_obligations:
        if obligation.code not in {"000", "003", "004", "005", "006", "090"}:
            raise _error("INVALID_ASSESSMENT_OBLIGATION", "E116", "COD_OR", "Informe um código de obrigação válido.")
        if not obligation.revenue_code:
            raise _error("INVALID_ASSESSMENT_OBLIGATION", "E116", "COD_REC", "Informe o código da receita.")
        month = obligation.reference_month
        if (month.year, month.month) > (data.period_start.year, data.period_start.month):
            raise _error("INVALID_ASSESSMENT_OBLIGATION", "E116", "MES_REF", "A referência da obrigação é posterior ao período.")
        process = _process_fields("E116", obligation.process_number, obligation.process_origin, obligation.process_description)
        value = _amount(obligation.value, "E116", "VL_OR")
        obligation_total += value
        children.append(Record("E116", (
            obligation.code, value, obligation.due_date, obligation.revenue_code,
            *process, obligation.description, f"{month.month:02d}{month.year:04d}",
        )))

    _expect_amount("E116", "VL_OR", obligation_total, due + special_debits)
    return [
        Record("E100", (data.period_start, data.period_end)),
        Record("E110", (
            debits, doc_debits, totals[0], totals[1], credits, doc_credits, totals[2], totals[3],
            prior_credit, max(_ZERO, balance), deductions, due, carryforward, special_debits,
        )),
        *children,
    ]


def _ipi_document_groups(documents: tuple[FiscalDocument, ...]) -> dict[tuple[str, str], tuple[Decimal, Decimal]]:
    groups: dict[tuple[str, str], tuple[Decimal, Decimal]] = {}
    for document in documents:
        for item in document.items:
            if item.ipi_cst is None and not item.ipi_base and not item.ipi_value:
                continue
            if item.ipi_cst is None:
                raise _error("MISSING_IPI_CONSOLIDATION", "E510", "CST_IPI", "Informe o CST da operação de IPI.")
            key = (item.cfop, item.ipi_cst)
            base, value = groups.get(key, (_ZERO, _ZERO))
            if item.ipi_base is not None:
                base += _amount(item.ipi_base, "C170", "VL_BC_IPI")
            if item.ipi_value is not None:
                value += _amount(item.ipi_value, "C190", "VL_IPI")
            groups[key] = (base, value)
    return groups


def _ipi_records(data: EfdInput, ipi: IpiAssessment, documents: tuple[FiscalDocument, ...]) -> list[Record]:
    consolidations: list[Record] = []
    groups: set[tuple[str, str]] = set()
    document_groups = _ipi_document_groups(documents)
    consolidated_debits = consolidated_credits = _ZERO
    for row in sorted(ipi.consolidations, key=lambda item: (item.cfop, item.cst)):
        group = (row.cfop, row.cst)
        if not re.fullmatch(r"[123567][0-9]{3}", row.cfop) or not re.fullmatch(r"[0-9]{2}", row.cst):
            raise _error("INVALID_IPI_CONSOLIDATION", "E510", "CFOP/CST_IPI", "Informe CFOP e CST de IPI válidos.")
        if group in groups:
            raise _error("DUPLICATE_IPI_CONSOLIDATION", "E510", "CFOP/CST_IPI", "Informe uma consolidação por CFOP e CST de IPI.")
        groups.add(group)
        if group not in document_groups:
            raise _error("INVALID_IPI_CONSOLIDATION", "E510", "CFOP/CST_IPI", "A consolidação de IPI não tem operações correspondentes.")
        document_base, document_value = document_groups[group]
        value = _amount(row.value, "E510", "VL_IPI")
        if value and row.cst in IPI_WITHOUT_TAX:
            raise _error("UNSUPPORTED_TAX_COMBINATION", "E510", "CST_IPI", "O CST não admite valor de IPI destacado.")
        base = _amount(row.base, "E510", "VL_BC_IPI")
        _expect_amount("E510", "VL_IPI", value, document_value)
        _expect_amount("E510", "VL_BC_IPI", base, document_base)
        if row.cfop[0] in "123":
            consolidated_credits += value
        else:
            consolidated_debits += value
        consolidations.append(Record("E510", (*group, _amount(row.accounting_value, "E510", "VL_CONT_IPI"), base, value)))

    if document_groups.keys() - groups:
        raise _error("MISSING_IPI_CONSOLIDATION", "E510", "CFOP/CST_IPI", "Informe a consolidação da operação de IPI.")

    adjustments: list[Record] = []
    other_debits = other_credits = _ZERO
    for adjustment in ipi.adjustments:
        if adjustment.indicator not in {"0", "1"}:
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E530", "IND_AJ", "Informe um indicador de ajuste de IPI válido.")
        allowed_codes = _IPI_DEBIT_ADJUSTMENTS if adjustment.indicator == "0" else _IPI_CREDIT_ADJUSTMENTS
        if adjustment.code not in allowed_codes:
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E530", "COD_AJ", "O código de ajuste de IPI deve corresponder à natureza do indicador.")
        if not adjustment.description:
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E530", "DESCR_AJ", "Informe a descrição do ajuste de IPI.")
        origin = adjustment.document_origin
        if origin not in {"0", "1", "2", "3", "9"} or (origin == "3") != bool(adjustment.documents):
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E530", "IND_DOC", "Indique origem fiscal (3) quando houver documentos E531.")
        if origin == "3" and adjustment.document_number:
            raise _error("INVALID_ASSESSMENT_ADJUSTMENT", "E530", "NUM_DOC", "Identifique os documentos fiscais somente no E531.")
        value = _amount(adjustment.value, "E530", "VL_AJ")
        if adjustment.indicator == "0":
            other_debits += value
        else:
            other_credits += value
        adjustments.append(Record("E530", (adjustment.indicator, value, adjustment.code, origin,
                                            adjustment.document_number, adjustment.description)))
        adjustments.extend(_adjustment_document("E531", document) for document in adjustment.documents)

    previous_credit = _amount(ipi.previous_credit, "E520", "VL_SD_ANT_IPI")
    debits = _amount(ipi.debits, "E520", "VL_DEB_IPI")
    credits = _amount(ipi.credits, "E520", "VL_CRED_IPI")
    carryforward = _amount(ipi.carryforward, "E520", "VL_SC_IPI")
    due = _amount(ipi.due, "E520", "VL_SD_IPI")
    _expect_amount("E520", "VL_DEB_IPI", debits, consolidated_debits)
    _expect_amount("E520", "VL_CRED_IPI", credits, consolidated_credits)
    balance = debits + other_debits - credits - other_credits - previous_credit
    _expect_amount("E520", "VL_SC_IPI", carryforward, max(_ZERO, -balance))
    _expect_amount("E520", "VL_SD_IPI", due, max(_ZERO, balance))

    return [
        Record("E500", ("0", data.period_start, data.period_end)),
        *consolidations,
        Record("E520", (previous_credit, debits, credits, other_debits, other_credits, carryforward, due)),
        *adjustments,
    ]


def build_block_e(data: EfdInput) -> list[Record]:
    """Monte o bloco E ou lance um erro com o diagnóstico da apuração."""
    assessment = data.assessment
    if assessment is None:
        raise _error("MISSING_ASSESSMENT", "E110", "assessment", "Informe a apuração ou declare o período sem movimento.")

    regular = tuple(document for document in data.documents if document.status is not DocumentStatus.CANCELLED)
    if assessment.requires_icms_st_assessment or any(
        any(item.icms_st_value or item.fcp_st_value for item in document.items)
        or any(adjustment.code[3:4] == "1" for adjustment in document.adjustments)
        for document in regular
    ):
        raise _error("UNSUPPORTED_ASSESSMENT", "E200", "UF", "A apuração de ICMS-ST (E200 e filhos) não é suportada.")
    if assessment.requires_interstate_difal_assessment or any(
        item.fcp_destination_value or item.difal_origin_value or item.difal_destination_value or item.difal_value
        for document in regular for item in document.items
    ):
        raise _error("UNSUPPORTED_ASSESSMENT", "E300", "UF", "A apuração interestadual de DIFAL/FCP (E300 e filhos) não é suportada.")
    if regular and assessment.no_movement:
        raise _error("INCONSISTENT_MOVEMENT", "E110", "no_movement", "Há documentos fiscais regulares no período declarado sem movimento.")

    period_documents = tuple(
        document for document in regular
        if data.period_start <= (document.entry_exit_date or document.issue_date) <= data.period_end
    )
    records = _icms_records(data, assessment, period_documents)
    ipi = assessment.ipi
    if ipi is None and data.establishment.is_industrial:
        if not assessment.no_movement:
            raise _error("MISSING_IPI_ASSESSMENT", "E500", "ipi", "Informe a apuração de IPI do estabelecimento industrial ou equiparado.")
        ipi = IpiAssessment(_ZERO, _ZERO, _ZERO, _ZERO, _ZERO)
    if ipi is not None:
        records.extend(_ipi_records(data, ipi, period_documents))
    return build_block("E", records)
