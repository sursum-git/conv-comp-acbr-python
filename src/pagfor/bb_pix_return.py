"""Retorno de transferências Pix BB, somente para conferência."""

from dataclasses import dataclass, fields, replace

from ._bb_return import _read_batches
from .bb_account_return import BBAccountReturnBatch, BBAccountReturnPayment, _parse_batch


@dataclass(frozen=True, slots=True)
class BBPixReturnPayment(BBAccountReturnPayment):
    """Pagamento A, com complementos brutos preservados para conferência."""

    raw_a: str = ""
    raw_b: str | None = None
    raw_c: tuple[str, ...] = ()
    raw_z: str | None = None


@dataclass(frozen=True, slots=True)
class BBPixReturnBatch(BBAccountReturnBatch):
    payments: tuple[BBPixReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BBPixReturn:
    kind: str
    batches: tuple[BBPixReturnBatch, ...]


def _pix_complement(payment, segment, row, *, sequence):
    # Preserva B/C em ordem, sem inferir sua semântica ou permitir baixa.
    if segment == "B":
        return replace(payment, raw_b_complements=(*payment.raw_b_complements, row))
    if segment == "C":
        return replace(payment, raw_c_complements=(*payment.raw_c_complements, row))
    return payment


def _pix_batch(number: int, records: list[str], processing: bool) -> BBPixReturnBatch:
    # Reaproveita a validação física e dos campos comuns, sem permitir baixa.
    batch = _parse_batch(number, records, False, forms=("45",), complement=_pix_complement)
    raw_groups: list[dict] = []
    for row in records[1:-1]:
        segment = row[13]
        if segment == "A":
            raw_groups.append({"raw_a": row, "raw_b": None, "raw_c": [], "raw_z": None})
        elif segment == "B":
            raw_groups[-1]["raw_b"] = row
        elif segment == "C":
            raw_groups[-1]["raw_c"].append(row)
        elif segment == "Z":
            raw_groups[-1]["raw_z"] = row
    payments = []
    for payment, raw in zip(batch.payments, raw_groups, strict=True):
        raw["raw_c"] = tuple(raw["raw_c"])
        common = {field.name: getattr(payment, field.name) for field in fields(BBAccountReturnPayment)}
        payments.append(BBPixReturnPayment(**common, **raw))
    return BBPixReturnBatch(batch.number, batch.form, batch.header_occurrences,
                            batch.trailer_occurrences, tuple(payments))


def parse_bb_pix_return(content: bytes) -> BBPixReturn:
    """Lê lotes Pix 45 para conferência; não presume liquidação."""
    kind, batches = _read_batches(content, _pix_batch, allow_j_marker=False,
                                  empty_message="Esperado ao menos um lote Pix BB.")
    return BBPixReturn(kind, batches)
