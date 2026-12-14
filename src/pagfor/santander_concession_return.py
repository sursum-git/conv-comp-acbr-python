"""Retorno Santander de tributos e concessionárias com código de barras (O/Z)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, read_authentication, unique_account_identities
from ._cnab240_fgts import FGTSW1ReturnComplement, _read_fgts_w1_return
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount
from ._collection_barcode import _payment_value_matches
from ._concession_return import read_concession_return_fields
from ._santander_financial_return import batch_controls, check_total, read_financial_return, valid_receipt
from .santander_account_return import SantanderReturnAuthentication


_REAL_INTRODUCTION_DATE = date(1994, 7, 1)


@dataclass(frozen=True, slots=True)
class SantanderConcessionReturnPayment:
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
    raw_w_complements: tuple[str, ...]
    authentication: SantanderReturnAuthentication | None
    is_settled: bool
    fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()


@dataclass(frozen=True, slots=True)
class SantanderConcessionReturnBatch(AccountReturnBatch):
    debit_notice: str
    payments: tuple[SantanderConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SantanderConcessionReturn(AccountReturn):
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderConcessionReturnBatch, ...]


def _payment(group: list[str], confirmed: bool, generated: date | None) -> SantanderConcessionReturnPayment:
    row, *complements = group
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = read_authentication(z, SantanderReturnAuthentication) if z else None
    supplements = tuple(detail for detail in complements if detail[13] == "W")
    fgts_w1 = tuple(item for supplement in supplements if (item := _read_fgts_w1_return(supplement)) is not None)
    fields = read_concession_return_fields(row)
    settled = (confirmed and not supplements and fields.movement == "000" and fields.occurrences == ("00",)
               and aligned_identifier(fields.payer_reference) and aligned_identifier(fields.our_number)
               and aligned_identifier(fields.concessionaire_name) and fields.raw_reserved == " " * 68
               and fields.due_date is not None and fields.due_date >= _REAL_INTRODUCTION_DATE
               and generated is not None and fields.payment_date is not None
               and _REAL_INTRODUCTION_DATE <= fields.payment_date <= generated
               and fields.payment_amount is not None and fields.payment_amount > 0
               and fields.barcode[1] in "234" and _positive_digits(fields.barcode[15:19])
               and _positive_digits(fields.barcode[19:])
               and _payment_value_matches(fields.barcode, fields.payment_amount, exceptional_mod11_digit=0)
               and valid_receipt(auth, z))
    return SantanderConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, supplements, auth, settled, fgts_w1,
    )


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None):
    head, tail = rows[0], rows[-1]
    version = head[13:16]
    if (len(rows) < 3 or head[7:13] != "1C2211" or version not in ("010", "030")
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander C/22/11 com contagem válida.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    # A seção 3.6 traz 010. G031 indica 030 especificamente para o retorno de movimento de O.
    confirmed = confirmed and version == "030" and batch_controls(head, tail, origin, head_codes, tail_codes)
    groups = _physical_groups(number, rows[1:-1], "OWZ", repeatable=("W",))
    items = tuple(_payment(group, confirmed, generated) for group in groups)
    total = _read_amount(tail[23:41])
    return SantanderConcessionReturnBatch(number, "11", version, head[18:32], head[32:52], head[52:72],
                                          head_codes, tail_codes, total, tail[59:65], check_total(items, total))


def parse_santander_concession_return(content: bytes, *, production: bool = False) -> SantanderConcessionReturn:
    """Lê os lotes de arrecadação C/22/11. A conciliação automática exige retorno de movimento com O/Z."""
    version, sequence, generated, codes, batches = read_financial_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Santander.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, attrgetter("barcode"))
    batches = _check_duplicate_keys(batches, lambda item: item.payer_reference.lstrip(" "))
    return SantanderConcessionReturn(version, sequence, generated, codes, batches)
