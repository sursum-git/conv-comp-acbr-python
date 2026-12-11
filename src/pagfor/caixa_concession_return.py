"""Retorno Caixa CNAB 240 de arrecadação com código de barras (O/Z)."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from ._collection_barcode import _payment_value_matches
from .caixa_account_return import (
    CaixaReturnAuthentication, _positive, _read_authentication, _read_caixa_return, _valid_authentication,
    _valid_batch_controls,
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
    auth = _read_authentication(complements[0]) if complements else None
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    segment, collection_agreement = barcode[1], barcode[15:19]
    fgts = segment == "5" and collection_agreement in ("0181", "0182")
    due, payment_date = _read_date(row[91:99]), _read_date(row[99:107])
    amount = _read_amount(row[107:122])
    reference, ours = row[122:142].rstrip(" "), row[142:162].rstrip(" ")
    codes = _occurrences(row)
    settled = (candidate and row[14:17] == "000" and codes == ("00",)
               and _positive(reference) and not ours and row[162:230] == " " * 68 and bool(name.strip())
               and due is not None and payment_date is not None and generated_on is not None and payment_date <= generated_on
               and amount is not None and amount > 0 and segment in "1234567" and not fgts
               and _payment_value_matches(barcode, amount, exceptional_mod11_digit=0)
               and auth is not None and _valid_authentication(auth))
    return CaixaConcessionReturnPayment(int(row[8:13]), row[14:17], barcode, name, due, payment_date, amount,
                                        reference, ours, row[162:230], codes, auth, settled)


def _file_matches_collection_profile(header: str) -> bool:
    return (header[8:17] == " " * 9 and header[41:52] == "    0000   "
            and header[102:142] == "CAIXA".ljust(40) and header[166:171] == "01600"
            and header[211:] == " " * 14 + "000" + " " * 12)


def _batch(number: int, rows: list[str], candidate: bool, *, generated_on: date | None,
           file_header: str) -> CaixaConcessionReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1C2211041" or header[38:40] != "01"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Caixa C/22/11 de arrecadação, versão 041.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    candidate = (candidate and _file_matches_collection_profile(file_header)
                 and _valid_batch_controls(header, trailer, file_header, header_codes + trailer_codes))
    payments = tuple(_payment(group, candidate, generated_on) for group in _physical_groups(number, rows[1:-1], "OZ"))
    total = _read_amount(trailer[23:41])
    amounts = [payment.payment_amount for payment in payments if payment.movement == "000"]
    if None in amounts or total != sum(amounts) or any(payment.movement not in ("000", "900") for payment in payments):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return CaixaConcessionReturnBatch(number, header[11:13], header[18:32], header[32:44], header[52:72],
                                      header_codes, trailer_codes, total, payments)


def _reference_key(batch: CaixaConcessionReturnBatch, payment: CaixaConcessionReturnPayment):
    return batch.agreement_code, payment.payer_reference.lstrip("0"), payment.payment_date


def _without_duplicates(batches: tuple[CaixaConcessionReturnBatch, ...]) -> tuple[CaixaConcessionReturnBatch, ...]:
    references = Counter(_reference_key(batch, payment) for batch in batches for payment in batch.payments)
    protocols = Counter(payment.authentication.protocol for batch in batches for payment in batch.payments
                        if payment.authentication)
    checked_batches = []
    for batch in batches:
        payments = []
        for payment in batch.payments:
            auth = payment.authentication
            if payment.is_settled and auth and (references[_reference_key(batch, payment)] > 1 or protocols[auth.protocol] > 1):
                payment = replace(payment, is_settled=False)
            payments.append(payment)
        checked_batches.append(replace(batch, payments=tuple(payments)))
    return tuple(checked_batches)


def parse_caixa_concession_return(content: bytes, *, production: bool = False) -> CaixaConcessionReturn:
    """Lê O/Z Caixa 080/041. Informe production=True para arquivos de produção confirmados."""
    version, sequence, generated_on, environment, candidate, batches = _read_caixa_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Caixa.",
    )
    if candidate:
        batches = _without_duplicates(batches)
    return CaixaConcessionReturn(version, sequence, generated_on, environment, batches)
