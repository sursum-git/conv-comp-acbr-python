"""Retorno Sicoob 087/012 de arrecadação com código de barras (O/W/Z)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._account_return import (
    AccountReturn,
    AccountReturnBatch,
    aligned_identifier,
    read_authentication,
    unique_account_identities,
)
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _read_amount, _read_date
from ._collection_barcode import FIRST_BRL_DAY, _has_collection_identity, _ordinary_collection_profile, _payment_value_matches
from .sicoob_account_return import SicoobReturnAuthentication, _read_sicoob_return


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturnComplement:
    sequence: int
    raw_fields: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturnPayment:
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
    tax_complements: tuple[SicoobConcessionReturnComplement, ...]
    authentication: SicoobReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturnBatch(AccountReturnBatch):
    payments: tuple[SicoobConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturn(AccountReturn):
    batches: tuple[SicoobConcessionReturnBatch, ...]


def _payment(group: list[str], production: bool, generated_on: date | None) -> SicoobConcessionReturnPayment:
    row, *complements = group
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = read_authentication(z, SicoobReturnAuthentication) if z is not None else None
    tax = tuple(SicoobConcessionReturnComplement(int(detail[8:13]), detail[14:], _occurrences(detail))
                for detail in complements if detail[13] == "W")
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    due, day = _read_date(row[91:99]), _read_date(row[99:107])
    amount = _read_amount(row[107:122])
    payer, ours = row[122:142].rstrip(" "), row[142:162].rstrip(" ")
    codes = _occurrences(row)
    settled = (production and row[14:17] == "000" and codes == ("00",) and not tax
               and aligned_identifier(payer) and aligned_identifier(ours) and row[162:230] == " " * 68
               and bool(name) and not name.startswith(" ") and name.isprintable()
               and due is not None and due >= FIRST_BRL_DAY and day is not None and generated_on is not None
               and FIRST_BRL_DAY <= day <= generated_on
               and amount is not None and amount > 0 and _ordinary_collection_profile(barcode)
               and _has_collection_identity(barcode) and _payment_value_matches(barcode, amount, exceptional_mod11_digit=0)
               and z is not None and auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and auth.occurrences in ((), ("00",)) and z[103:230] == " " * 127)
    return SicoobConcessionReturnPayment(int(row[8:13]), row[14:17], barcode, name, due, day, amount,
                                         payer, ours, row[162:230], codes, tax, auth, settled)


def _batch(number: int, rows: list[str], production: bool, *, origin: str,
           generated_on: date | None) -> SicoobConcessionReturnBatch:
    head, tail = rows[0], rows[-1]
    if len(rows) < 3 or head[7:16] != "1C2211012" or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}":
        raise ValueError(f"Lote {number}: esperado retorno Sicoob C/22/11 de arrecadação, versão 012.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (production and head[16] == " " and head[17:72] == origin[:55]
                 and head[222:224] in ("01", "  ") and head[224:230] == " " * 6
                 and tail[8:17] == " " * 9 and tail[41:230] == " " * 189 and set(head_codes + tail_codes) <= {"00"})
    payments = tuple(_payment(group, confirmed, generated_on)
                     for group in _physical_groups(number, rows[1:-1], "OWZ", repeatable=("W",)))
    total = _read_amount(tail[23:41])
    amounts = [payment.payment_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SicoobConcessionReturnBatch(number, "11", "012", head[18:32], head[32:52].rstrip(" "), head[52:72],
                                       head_codes, tail_codes, total, payments)


def parse_sicoob_concession_return(content: bytes, *, production: bool = False) -> SicoobConcessionReturn:
    """Lê O/W/Z Sicoob 087/012. A conciliação automática requer origem de produção e comprovante Z."""
    sequence, generated, batches = _read_sicoob_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Sicoob.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, lambda payment: payment.barcode)
    return SicoobConcessionReturn("087", sequence, generated, batches)
