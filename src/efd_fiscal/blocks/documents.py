"""Registros de documentos NF-e do Bloco C."""

from decimal import Decimal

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
        body.append(_c100(document))
        if document.status is DocumentStatus.CANCELLED:
            continue
        c101 = _c101(document)
        if c101 is not None:
            body.append(c101)
        body.extend(_c170(index, item) for index, item in enumerate(document.items, start=1))
        for item in document.items:
            body.append(_c190(item))
            c191 = _c191(item)
            if c191 is not None:
                body.append(c191)
        body.extend(_c197(adjustment) for adjustment in document.adjustments)

    return [
        Record("C001", (0 if body else 1,)),
        *body,
        Record("C990", (len(body) + 2,)),
    ]


def _c100(document: FiscalDocument) -> Record:
    total = document.total
    if total is None:
        total = sum((item.total for item in document.items), Decimal())
    return Record(
        "C100",
        (
            "0" if document.direction is DocumentDirection.ENTRY else "1",
            "0",
            document.participant.code if document.participant else None,
            document.model,
            "02" if document.status is DocumentStatus.CANCELLED else "00",
            document.series,
            document.number,
            document.access_key,
            document.issue_date,
            document.issue_date,
            total,
            "0",
            None,
            None,
            total,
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
            None,
            item.ipi_cst,
            item.ipi_enq_code,
            item.ipi_base,
            item.ipi_rate,
            item.ipi_value,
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


def _c190(item: FiscalItem) -> Record:
    return Record(
        "C190",
        (
            item.icms_cst,
            item.cfop,
            item.icms_rate,
            item.total,
            item.icms_base,
            item.icms_value,
            item.icms_st_base,
            item.icms_st_value,
            None,
            item.ipi_value,
            None,
        ),
    )


def _c191(item: FiscalItem) -> Record | None:
    own = item.fcp_own_value if item.fcp_own_value is not None else item.fcp_value
    if own is None and item.fcp_st_value is None and item.fcp_retained_value is None:
        return None
    return Record("C191", (own, item.fcp_st_value, item.fcp_retained_value))


def _sum(items: tuple[FiscalItem, ...], attribute: str) -> Decimal | None:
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
        ),
    )
