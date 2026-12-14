"""Retorno BanriPag de arrecadação O/W/Z para conferência manual."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._account_return import AccountReturnBatch
from ._cnab240_return import _occurrences, _physical_groups, _read_amount
from ._concession_return import read_concession_return_fields
from .banrisul_account_return import BanrisulReturnAuthentication, _read_authentication, _read_banripag_return


@dataclass(frozen=True, slots=True)
class BanrisulConcessionReturnComplement:
    sequence: int
    raw_fields: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BanrisulConcessionReturnPayment:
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
    concession_complements: tuple[BanrisulConcessionReturnComplement, ...]
    authentication: BanrisulReturnAuthentication | None
    raw_z_occurrences: str | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class BanrisulConcessionReturnBatch(AccountReturnBatch):
    payments: tuple[BanrisulConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BanrisulConcessionReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    bank_message: str
    header_occurrences: tuple[str, ...]
    batches: tuple[BanrisulConcessionReturnBatch, ...]


def _payment(group: list[str]) -> BanrisulConcessionReturnPayment:
    row, *complements = group
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    fields = read_concession_return_fields(row)
    concession_complements = tuple(
        BanrisulConcessionReturnComplement(int(detail[8:13]), detail[14:], _occurrences(detail))
        for detail in complements if detail[13] == "W"
    )
    return BanrisulConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, fields.raw_occurrences, concession_complements, _read_authentication(z) if z else None,
        z[230:] if z else None, False,
    )


def _batch(number: int, rows: list[str], _confirmed: bool, *, origin: str,
           generated: date | None) -> BanrisulConcessionReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1C2211107" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno BanriPag C/22/11, versão 107.")
    payments = tuple(_payment(group) for group in _physical_groups(number, rows[1:-1], "OWZ", repeatable=("W",)))
    return BanrisulConcessionReturnBatch(
        number, "11", "107", header[18:32], header[32:38], header[52:72], _occurrences(header),
        _occurrences(trailer), _read_amount(trailer[23:41]), payments,
    )


def parse_banrisul_concession_return(content: bytes) -> BanrisulConcessionReturn:
    """Lê O/W/Z BanriPag 107 para conferência, sem baixa automática."""
    version, sequence, generated, message, codes, _confirmed, batches = _read_banripag_return(
        content, False, False, _batch,
    )
    return BanrisulConcessionReturn(version, sequence, generated, message, codes, batches)
