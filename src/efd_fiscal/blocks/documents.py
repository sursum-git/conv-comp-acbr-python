"""Registros de documentos NF-e do Bloco C."""

from decimal import Decimal
from itertools import groupby

from ..models import (
    DocumentAdjustment,
    DocumentDirection,
    DocumentStatus,
    EfdInput,
    FiscalDocument,
    FiscalItem,
)
from ..records import Record


def build_block_c(data: EfdInput) -> list[Record]:
    """Construa C001/C100 e filhos, preservando a ordem cronológica de NF-e."""
    documents = sorted(data.documents, key=lambda document: document.issue_date)
    body: list[Record] = []
    for document in documents:
        own_issue = document.access_key[6:20] == data.establishment.cnpj
        body.append(_c100(document, own_issue))
        if document.status is DocumentStatus.CANCELLED:
            continue
        c101 = _c101(document)
        if c101 is not None:
            body.append(c101)
        if not own_issue:
            body.extend(_c170(index, item) for index, item in enumerate(document.items, start=1))
        groups = {}
        for item in document.items:
            key = (item.icms_cst, item.cfop, item.icms_rate or Decimal(0))
            groups.setdefault(key, []).append(item)
        for key, items in groups.items():
            body.append(_c190(key, items))
            c191 = _c191(items)
            if c191 is not None:
                body.append(c191)
        for code, adjustments in groupby(document.adjustments, key=lambda adj: adj.observation_code):
            body.append(Record("C195", (code, None)))
            body.extend(_c197(adjustment) for adjustment in adjustments)

    return [
        Record("C001", (0 if body else 1,)),
        *body,
        Record("C990", (len(body) + 2,)),
    ]


def operation_value(item: FiscalItem) -> Decimal:
    """Valor da operação no recorte sem descontos, frete e despesas acessórias."""
    return item.total + (item.ipi_value or Decimal(0)) + (item.icms_st_value or Decimal(0))


def invoice_value(document: FiscalDocument) -> Decimal:
    """Componha VL_DOC com as parcelas da reforma informadas pela origem."""
    operations = sum((operation_value(item) for item in document.items), Decimal(0))
    return operations + document.ibs_in_total + document.cbs_in_total + document.selective_tax_in_total


def _c100(document: FiscalDocument, own_issue: bool) -> Record:
    cancelled = document.status == DocumentStatus.CANCELLED
    identity = (
            "0" if document.direction is DocumentDirection.ENTRY else "1",
            "0" if own_issue else "1",
            document.participant.code if document.participant and not cancelled else None,
            document.model,
            "02" if document.status is DocumentStatus.CANCELLED else "00",
            document.series,
            document.number,
            document.access_key,
    )
    if cancelled:
        return Record("C100", (*identity, *((None,) * 20)))
    total = document.total
    if total is None:
        total = invoice_value(document)
    return Record(
        "C100",
        (
            *identity,
            document.issue_date,
            document.entry_exit_date or document.issue_date,
            total,
            document.payment_indicator,
            None,
            None,
            _sum(document.items, "total"),
            "9",
            None,
            None,
            None,
            _sum(document.items, "icms_base"),
            _sum(document.items, "icms_value"),
            _sum(document.items, "icms_st_base"),
            _sum(document.items, "icms_st_value"),
            _sum(document.items, "ipi_value"),
            _sum(document.items, "pis_value"),
            _sum(document.items, "cofins_value"),
            _sum(document.items, "pis_st_value"),
            _sum(document.items, "cofins_st_value"),
        ),
    )


def _c170(index: int, item: FiscalItem) -> Record:
    unit = item.unit or item.product.unit
    return Record(
        "C170",
        (
            str(index),
            item.product.code,
            None,  # DESCR_COMPL
            item.quantity,
            unit.code,
            item.total,
            None,
            "0",
            item.icms_cst,
            item.cfop,
            None,
            item.icms_base,
            item.icms_rate,
            item.icms_value,
            item.icms_st_base,
            item.icms_st_rate,
            item.icms_st_value,
            "0" if item.ipi_cst is not None else None,
            item.ipi_cst,
            item.ipi_enq_code,
            item.ipi_base,
            item.ipi_rate,
            item.ipi_value,
            item.pis_cst, item.pis_base, item.pis_rate, None, None, item.pis_value,
            item.cofins_cst, item.cofins_base, item.cofins_rate, None, None, item.cofins_value,
            None, None,  # COD_CTA, VL_ABAT_NT
        ),
    )


def _c101(document: FiscalDocument) -> Record | None:
    fcp_destination = _sum(document.items, "fcp_destination_value")
    difal_destination = _sum(document.items, "difal_destination_value")
    difal_origin = _sum(document.items, "difal_origin_value")
    if difal_destination is None:
        difal_destination = _sum(document.items, "difal_value")
    if fcp_destination is None and difal_destination is None and difal_origin is None:
        return None
    return Record("C101", (fcp_destination, difal_destination, difal_origin))


def _c190(key, items: list[FiscalItem]) -> Record:
    return Record(
        "C190",
        (
            *key,
            sum((operation_value(item) for item in items), Decimal(0)),
            *(_sum(items, field) or Decimal(0) for field in (
                "icms_base", "icms_value", "icms_st_base", "icms_st_value", "icms_base_reduction", "ipi_value",
            )),
            None,
        ),
    )


def _c191(items: list[FiscalItem]) -> Record | None:
    own_values = [item.fcp_own_value if item.fcp_own_value is not None else item.fcp_value for item in items]
    st, retained = _sum(items, "fcp_st_value"), _sum(items, "fcp_retained_value")
    if all(value is None for value in own_values) and st is None and retained is None:
        return None
    return Record("C191", (sum((value for value in own_values if value is not None), Decimal(0)), st, retained))


def _sum(items: tuple[FiscalItem, ...] | list[FiscalItem], attribute: str) -> Decimal | None:
    values = [getattr(item, attribute) for item in items if getattr(item, attribute) is not None]
    return sum(values, Decimal()) if values else None


def _c197(adjustment: DocumentAdjustment) -> Record:
    return Record(
        "C197",
        (
            adjustment.code,
            adjustment.description,
            adjustment.item_code,
            adjustment.icms_base,
            adjustment.icms_rate,
            adjustment.icms_value,
            adjustment.other_value,
            adjustment.benefit_indicator,
        ),
    )
