"""Leitura de folha Inter 107/046 para conferência manual."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from ._inter_return import read_inter_return


@dataclass(frozen=True, slots=True)
class InterPayrollReturnPayment:
    sequence: int
    reference: str
    beneficiary_name: str
    account: str
    payment_date: date | None
    amount: Decimal | None
    effective_date: date | None
    effective_amount: Decimal | None
    occurrences: tuple[str, ...] | None
    raw_a: str
    is_settled: bool = False


@dataclass(frozen=True, slots=True)
class InterPayrollReturnBatch:
    number: int
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...] | None
    trailer_occurrences: tuple[str, ...] | None
    total_amount: Decimal | None
    payments: tuple[InterPayrollReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class InterPayrollReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[InterPayrollReturnBatch, ...]


def _batch(number, rows, _confirmed, *, origin, generated):
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1C3001046" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Inter de folha C/30/01/046.")
    payments = []
    for group in _physical_groups(number, rows[1:-1], "A"):
        a = group[0]
        payments.append(InterPayrollReturnPayment(
            int(a[8:13]), a[73:93].rstrip(), a[43:73].rstrip(), a[23:43], _read_date(a[93:101]),
            _read_amount(a[119:134]), _read_date(a[154:162]), _read_amount(a[162:177]), _occurrences(a), a,
        ))
    return InterPayrollReturnBatch(number, header[18:32], header[52:72], _occurrences(header),
                                   _occurrences(trailer), _read_amount(trailer[23:41]), tuple(payments))


def parse_inter_payroll_return(content: bytes, *, production: bool = False) -> InterPayrollReturn:
    sequence, generated, batches = read_inter_return(
        content, production=production, parse_batch=_batch, empty_message="Esperado lote de folha Inter.",
    )
    return InterPayrollReturn("107", sequence, generated, batches)
