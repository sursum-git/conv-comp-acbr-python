"""Retorno BB de depósito judicial, disponível para conferência."""

from dataclasses import dataclass, fields

from ._bb_return import _read_batches
from .bb_account_return import BBAccountReturnBatch, BBAccountReturnPayment, _parse_batch


@dataclass(frozen=True, slots=True)
class BBJudicialReturnPayment(BBAccountReturnPayment):
    judicial_identifier: str = ""
    raw_information: str = ""


@dataclass(frozen=True, slots=True)
class BBJudicialReturnBatch(BBAccountReturnBatch):
    payments: tuple[BBJudicialReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BBJudicialReturn:
    kind: str
    batches: tuple[BBJudicialReturnBatch, ...]


def _judicial_batch(number, records, processing):
    batch = _parse_batch(number, records, False, service="30", forms=("71",))
    a_rows = (row for row in records[1:-1] if row[13] == "A")
    payments = tuple(
        BBJudicialReturnPayment(
            **{field.name: getattr(payment, field.name) for field in fields(BBAccountReturnPayment)},
            judicial_identifier=row[177:217].rstrip(" "), raw_information=row[177:217],
        )
        for payment, row in zip(batch.payments, a_rows, strict=True)
    )
    return BBJudicialReturnBatch(batch.number, batch.form, batch.header_occurrences,
                                 batch.trailer_occurrences, payments)


def parse_bb_judicial_return(content: bytes) -> BBJudicialReturn:
    """Lê lotes judiciais BB para conferência, sem baixa automática."""
    kind, batches = _read_batches(content, _judicial_batch, allow_j_marker=False,
                                  empty_message="Esperado ao menos um lote judicial BB.")
    return BBJudicialReturn(kind, batches)
