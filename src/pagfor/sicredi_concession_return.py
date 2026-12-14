"""Retorno Sicredi 089/012 de arrecadação com código de barras (O/Z)."""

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
from ._cnab240_return import (
    _RAW_OCCURRENCES_BLANK,
    _check_duplicate_keys,
    _occurrences,
    _physical_groups,
    _raw_occurrences_are_blank_or_confirmed,
    _raw_occurrences_are_confirmed,
    _read_amount,
)
from ._collection_barcode import (
    FIRST_BRL_DAY,
    _has_collection_identity,
    _ordinary_collection_profile,
    _payment_value_matches,
)
from ._concession_return import read_concession_return_fields
from .sicredi_account_return import SicrediReturnAuthentication, _read_sicredi_return


_NO_OCCURRENCES = _RAW_OCCURRENCES_BLANK


@dataclass(frozen=True, slots=True)
class SicrediConcessionReturnPayment:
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
    authentication: SicrediReturnAuthentication | None
    is_settled: bool
    raw_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    raw_z_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)


@dataclass(frozen=True, slots=True)
class SicrediConcessionReturnBatch(AccountReturnBatch):
    payments: tuple[SicrediConcessionReturnPayment, ...]
    raw_header_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    raw_trailer_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)


@dataclass(frozen=True, slots=True)
class SicrediConcessionReturn(AccountReturn):
    batches: tuple[SicrediConcessionReturnBatch, ...]


def _payment(group: list[str], candidate: bool, generated_on: date | None) -> SicrediConcessionReturnPayment:
    row, *complements = group
    z = complements[0] if complements else None
    authentication = read_authentication(z, SicrediReturnAuthentication) if z else None
    fields = read_concession_return_fields(row)
    raw_z_occurrences = z[230:] if z else _NO_OCCURRENCES
    settled = (
        candidate
        and fields.movement == "000"
        and _raw_occurrences_are_confirmed(fields.raw_occurrences)
        and aligned_identifier(fields.concessionaire_name)
        and aligned_identifier(fields.payer_reference)
        and row[142:162] == " " * 20
        and fields.raw_reserved == " " * 68
        and fields.due_date is not None
        and fields.due_date >= FIRST_BRL_DAY
        and fields.payment_date is not None
        and generated_on is not None
        and FIRST_BRL_DAY <= fields.payment_date <= generated_on
        and fields.payment_amount is not None
        and fields.payment_amount > 0
        and _ordinary_collection_profile(fields.barcode)
        and _has_collection_identity(fields.barcode)
        and _payment_value_matches(fields.barcode, fields.payment_amount, exceptional_mod11_digit=0)
        and z is not None
        and authentication is not None
        and aligned_identifier(authentication.code)
        and aligned_identifier(authentication.protocol)
        and _raw_occurrences_are_blank_or_confirmed(raw_z_occurrences)
        and authentication.occurrences in ((), ("00",))
        and z[103:230] == " " * 127
    )
    return SicrediConcessionReturnPayment(
        fields.sequence,
        fields.movement,
        fields.barcode,
        fields.concessionaire_name,
        fields.due_date,
        fields.payment_date,
        fields.payment_amount,
        fields.payer_reference,
        fields.our_number,
        fields.raw_reserved,
        fields.occurrences,
        authentication,
        settled,
        raw_occurrences=fields.raw_occurrences,
        raw_z_occurrences=raw_z_occurrences,
    )


def _batch(number: int, rows: list[str], candidate: bool, *, identity: str,
           generated_on: date | None) -> SicrediConcessionReturnBatch:
    head, tail = rows[0], rows[-1]
    if (len(rows) < 3 or head[7:16] != "1C2211012" or tail[7] != "5"
            or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicredi C/22/11 de arrecadação, versão 012.")
    header_occurrences, trailer_occurrences = _occurrences(head), _occurrences(tail)
    raw_header_occurrences, raw_trailer_occurrences = head[230:], tail[230:]
    candidate = (
        candidate
        and head[16] == " "
        and head[17:102] == identity
        and head[222:224] in ("01", "  ")
        and head[224:230] == " " * 6
        and _raw_occurrences_are_blank_or_confirmed(raw_header_occurrences)
        and _raw_occurrences_are_blank_or_confirmed(raw_trailer_occurrences)
        and header_occurrences in ((), ("00",))
        and trailer_occurrences in ((), ("00",))
        and tail[8:17] == " " * 9
        and tail[41:230] == "0" * 18 + " " * 171
    )
    payments = tuple(
        _payment(group, candidate, generated_on)
        for group in _physical_groups(number, rows[1:-1], "OZ")
    )
    total = _read_amount(tail[23:41])
    amounts = [payment.payment_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SicrediConcessionReturnBatch(
        number,
        "11",
        "012",
        head[18:32],
        head[32:36],
        head[52:72],
        header_occurrences,
        trailer_occurrences,
        total,
        payments,
        raw_header_occurrences=raw_header_occurrences,
        raw_trailer_occurrences=raw_trailer_occurrences,
    )


def parse_sicredi_concession_return(content: bytes, *, production: bool = False) -> SicrediConcessionReturn:
    """Lê O/Z Sicredi 089/012; ``production=True`` só baixa confirmações completas."""
    version, sequence, generated_on, candidate, batches = _read_sicredi_return(
        content,
        production,
        _batch,
        "Esperado ao menos um lote Sicredi de arrecadação.",
    )
    if candidate:
        batches = unique_account_identities(batches, normalize=lambda value: value.lstrip(" ") or None)
        batches = _check_duplicate_keys(batches, lambda payment: payment.barcode)
        batches = _check_duplicate_keys(batches, lambda payment: payment.payer_reference.lstrip(" ") or None)
    return SicrediConcessionReturn(version, sequence, generated_on, batches)
