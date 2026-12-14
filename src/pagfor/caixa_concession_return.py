"""Retorno Caixa CNAB 240 de arrecadação com código de barras (O/W/Z)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount
from ._cnab240_fgts import FGTSW1ReturnComplement, _read_fgts_w1_return
from ._collection_barcode import _ordinary_collection_profile, _payment_value_matches
from ._concession_return import read_concession_return_fields
from .caixa_account_return import (
    CaixaReturnAuthentication, _file_matches_payment_profile, _positive, _read_authentication, _read_caixa_return,
    _valid_authentication, _valid_batch_controls, _without_duplicate_receipts,
)


@dataclass(frozen=True, slots=True)
class CaixaConcessionReturnPayment:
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
    authentication: CaixaReturnAuthentication | None
    is_settled: bool
    raw_w_complements: tuple[str, ...] = ()
    fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()


@dataclass(frozen=True, slots=True)
class CaixaConcessionReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[CaixaConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class CaixaConcessionReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaConcessionReturnBatch, ...]


def _payment(rows: list[str], candidate: bool, generated_on: date | None) -> CaixaConcessionReturnPayment:
    row, *complements = rows
    w_complements = tuple(complement for complement in complements if complement[13] == "W")
    fgts_w1 = tuple(item for complement in w_complements if (item := _read_fgts_w1_return(complement)) is not None)
    z = next((complement for complement in complements if complement[13] == "Z"), None)
    auth = _read_authentication(z) if z is not None else None
    fields = read_concession_return_fields(row)
    settled = (candidate and fields.movement == "000" and fields.occurrences == ("00",)
               and _positive(fields.payer_reference) and not fields.our_number and fields.raw_reserved == " " * 68
               and bool(fields.concessionaire_name.strip()) and fields.due_date is not None
               and fields.payment_date is not None and generated_on is not None and fields.payment_date <= generated_on
               and fields.payment_amount is not None and fields.payment_amount > 0
               and _ordinary_collection_profile(fields.barcode)
               and _payment_value_matches(fields.barcode, fields.payment_amount, exceptional_mod11_digit=0)
                and auth is not None and _valid_authentication(auth) and not w_complements)
    return CaixaConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, auth, settled, w_complements, fgts_w1,
    )


def _batch(number: int, rows: list[str], candidate: bool, *, generated_on: date | None,
           file_header: str) -> CaixaConcessionReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1C2211041" or header[38:40] != "01"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Caixa C/22/11 de arrecadação, versão 041.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    candidate = (candidate and _file_matches_payment_profile(file_header)
                 and _valid_batch_controls(header, trailer, file_header, header_codes + trailer_codes))
    payments = tuple(
        _payment(group, candidate, generated_on)
        for group in _physical_groups(number, rows[1:-1], "OWZ", repeatable=("W",))
    )
    total = _read_amount(trailer[23:41])
    amounts = [payment.payment_amount for payment in payments if payment.movement == "000"]
    if None in amounts or total != sum(amounts) or any(payment.movement not in ("000", "900") for payment in payments):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return CaixaConcessionReturnBatch(number, header[11:13], header[18:32], header[32:44], header[52:72],
                                      header_codes, trailer_codes, total, payments)


def _reference_key(batch: CaixaConcessionReturnBatch, payment: CaixaConcessionReturnPayment):
    return batch.agreement_code, payment.payer_reference.lstrip("0"), payment.payment_date


def parse_caixa_concession_return(content: bytes, *, production: bool = False) -> CaixaConcessionReturn:
    """Lê O/W/Z Caixa 080/041. Informe production=True para arquivos de produção confirmados."""
    version, sequence, generated_on, environment, candidate, batches = _read_caixa_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Caixa.",
    )
    if candidate:
        batches = _without_duplicate_receipts(batches, _reference_key)
    return CaixaConcessionReturn(version, sequence, generated_on, environment, batches)
