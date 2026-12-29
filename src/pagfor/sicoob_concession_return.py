"""Retorno Sicoob 087/012 de arrecadação com código de barras (O/W/Z)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from ._account_return import (
    AccountReturn,
    AccountReturnBatch,
    aligned_identifier,
    read_authentication,
    unique_account_identities,
)
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _read_amount
from ._cnab240_fgts import FGTSW1ReturnComplement, _read_fgts_w1_complements
from ._collection_barcode import FIRST_BRL_DAY, _has_collection_identity, _ordinary_collection_profile, _payment_value_matches
from ._concession_return import read_concession_return_fields
from .sicoob_account_return import SicoobReturnAuthentication, _read_sicoob_return


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturnComplement:
    sequence: int
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str = field(default="", kw_only=True)
    occurrences_valid: bool = field(default=True, kw_only=True)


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
    fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturnBatch(AccountReturnBatch):
    payments: tuple[SicoobConcessionReturnPayment, ...]
    payment_indicator: str = field(default="", kw_only=True)


@dataclass(frozen=True, slots=True)
class SicoobConcessionReturn(AccountReturn):
    batches: tuple[SicoobConcessionReturnBatch, ...]


def _read_tax_complement(detail: str) -> SicoobConcessionReturnComplement:
    """Preserva um W de arrecadação mesmo quando suas ocorrências são inválidas."""
    sequence = int(detail[8:13])
    raw_occurrences = detail[230:240]
    try:
        occurrences = _occurrences(detail)
    except ValueError:
        return SicoobConcessionReturnComplement(
            sequence, detail[14:], (), raw_occurrences=raw_occurrences, occurrences_valid=False,
        )
    return SicoobConcessionReturnComplement(
        sequence, detail[14:], occurrences, raw_occurrences=raw_occurrences,
    )


def _payment(group: list[str], production: bool, generated_on: date | None) -> SicoobConcessionReturnPayment:
    row, *complements = group
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = read_authentication(z, SicoobReturnAuthentication) if z is not None else None
    w_complements = tuple(detail for detail in complements if detail[13] == "W")
    tax = tuple(_read_tax_complement(detail) for detail in w_complements)
    fgts_w1 = _read_fgts_w1_complements(w_complements)
    fields = read_concession_return_fields(row)
    settled = (production and fields.movement == "000" and fields.occurrences == ("00",) and not tax
               and aligned_identifier(fields.payer_reference) and aligned_identifier(fields.our_number)
               and fields.raw_reserved == " " * 68 and bool(fields.concessionaire_name)
               and not fields.concessionaire_name.startswith(" ") and fields.concessionaire_name.isprintable()
               and fields.due_date is not None and fields.due_date >= FIRST_BRL_DAY
               and fields.payment_date is not None and generated_on is not None
               and FIRST_BRL_DAY <= fields.payment_date <= generated_on
               and fields.payment_amount is not None and fields.payment_amount > 0
               and _ordinary_collection_profile(fields.barcode) and _has_collection_identity(fields.barcode)
               and _payment_value_matches(fields.barcode, fields.payment_amount, exceptional_mod11_digit=0)
               and z is not None and auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and auth.occurrences in ((), ("00",)) and z[103:230] == " " * 127)
    return SicoobConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, tax, auth, settled, fgts_w1,
    )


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
                                       head_codes, tail_codes, total, payments, payment_indicator=head[222:224])


def parse_sicoob_concession_return(content: bytes, *, production: bool = False) -> SicoobConcessionReturn:
    """Lê O/W/Z Sicoob 087/012. A conciliação automática requer origem de produção e comprovante Z."""
    sequence, generated, batches = _read_sicoob_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Sicoob.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, lambda payment: payment.barcode)
    return SicoobConcessionReturn("087", sequence, generated, batches)
