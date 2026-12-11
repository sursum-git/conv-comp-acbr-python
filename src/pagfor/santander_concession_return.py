"""Retorno Santander de tributos e concessionárias com código de barras (O/Z)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, read_authentication, unique_account_identities
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date
from ._collection_barcode import _payment_value_matches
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
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    due, paid = _read_date(row[91:99]), _read_date(row[99:107])
    amount = _read_amount(row[107:122])
    reference, ours = row[122:142].rstrip(" "), row[142:162].rstrip(" ")
    codes = _occurrences(row)
    settled = (confirmed and not supplements and row[14:17] == "000" and codes == ("00",)
               and aligned_identifier(reference) and aligned_identifier(ours) and aligned_identifier(name)
               and row[162:230] == " " * 68 and due is not None and due >= _REAL_INTRODUCTION_DATE
               and generated is not None and paid is not None
               and _REAL_INTRODUCTION_DATE <= paid <= generated and amount is not None and amount > 0
               and barcode[1] in "234" and _positive_digits(barcode[15:19]) and _positive_digits(barcode[19:])
               and _payment_value_matches(barcode, amount, exceptional_mod11_digit=0) and valid_receipt(auth, z))
    return SantanderConcessionReturnPayment(int(row[8:13]), row[14:17], barcode, name, due, paid, amount,
                                           reference, ours, row[162:230], codes, supplements, auth, settled)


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
