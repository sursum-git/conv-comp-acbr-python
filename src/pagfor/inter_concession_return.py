"""Retorno Inter de contas e tributos com código de barras, segmento O."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount
from ._concession_return import read_concession_return_fields
from ._inter_return import read_inter_return


@dataclass(frozen=True, slots=True)
class InterConcessionReturnPayment:
    sequence: int
    movement: str
    barcode: str
    concessionaire_name: str
    due_date: date | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_occurrences: str
    is_settled: bool


@dataclass(frozen=True, slots=True)
class InterConcessionReturnBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[InterConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class InterConcessionReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[InterConcessionReturnBatch, ...]


def _payment(row: str) -> InterConcessionReturnPayment:
    fields = read_concession_return_fields(row)
    return InterConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, fields.raw_occurrences, False,
    )


def _batch(number: int, rows: list[str], _confirmed: bool, *, origin: str, generated: date | None):
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1C2011046" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Inter C/20/11, versão 046, com O e contagem válida.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    if "HA" in head_codes or "HA" in tail_codes:
        raise ValueError(f"Lote {number}: retorno Inter informa lote não aceito (HA).")
    payments = tuple(_payment(group[0]) for group in _physical_groups(number, rows[1:-1], "O"))
    total = _read_amount(trailer[23:41])
    if total is None:
        raise ValueError(f"Lote {number}: total financeiro inválido no trailer Inter.")
    amounts = [payment.payment_amount for payment in payments]
    if all(amount is not None for amount in amounts) and sum(amounts) != total:
        raise ValueError(f"Lote {number}: total financeiro divergente no trailer Inter.")
    return InterConcessionReturnBatch(
        number, "11", "046", header[18:32], header[52:72], head_codes, tail_codes, total, payments,
    )


def parse_inter_concession_return(content: bytes, *, production: bool = False) -> InterConcessionReturn:
    """Lê retorno Inter C/20/11/046 de concessionárias para conciliação manual."""
    sequence, generated, batches = read_inter_return(
        content, production=production, parse_batch=_batch,
        empty_message="Esperado ao menos um lote Inter de concessionárias.",
    )
    return InterConcessionReturn("107", sequence, generated, batches)
