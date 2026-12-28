"""Retorno de folha BB, disponível para conferência sem baixa automática."""

from dataclasses import dataclass

from ._bb_return import _read_batches
from .bb_account_return import BBAccountReturnBatch, _parse_batch


@dataclass(frozen=True, slots=True)
class BBPayrollReturnBatch(BBAccountReturnBatch):
    """Lote de folha salarial BB, preservado separadamente dos fornecedores."""


@dataclass(frozen=True, slots=True)
class BBPayrollReturn:
    kind: str
    batches: tuple[BBPayrollReturnBatch, ...]


def _payroll_batch(number, records, processing):
    batch = _parse_batch(number, records, False, service="30", forms=("01", "05"))
    return BBPayrollReturnBatch(batch.number, batch.form, batch.header_occurrences,
                                batch.trailer_occurrences, batch.payments)


def parse_bb_payroll_return(content: bytes) -> BBPayrollReturn:
    """Lê A/B/C/Z de folha para conferência até homologação bancária."""
    kind, batches = _read_batches(content, _payroll_batch, allow_j_marker=False,
                                  empty_message="Esperado ao menos um lote de folha BB.")
    return BBPayrollReturn(kind, batches)
