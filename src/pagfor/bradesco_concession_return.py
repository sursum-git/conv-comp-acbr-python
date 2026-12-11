"""Retorno Multipag Bradesco 089/012 de arrecadação com código de barras."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, ReturnAuthentication, aligned_identifier, unique_account_identities
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date
from ._collection_barcode import _ordinary_collection_profile, _payment_value_matches
from .bradesco_account_return import (
    BradescoReturnDebitList, _read_debit_list, _read_multipag_return, _valid_financial_controls,
)


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnAuthentication(ReturnAuthentication):
    raw_reserved: str
    obb_reference: str
    obb_description: str
    obb_document: str


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnPayment:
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
    raw_b_complement: str | None
    debit_list: BradescoReturnDebitList | None
    authentication: BradescoConcessionReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnBatch(AccountReturnBatch):
    debit_notice: str
    payments: tuple[BradescoConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturn(AccountReturn):
    environment_marker: str
    batches: tuple[BradescoConcessionReturnBatch, ...]


def _record_kind(row: str) -> str:
    # O quadro do retorno admite W, B, 5 e Z. A sequência física é comum aos quatro.
    return "complemento" if row[13] in "WB5Z" else row[13]


def _receipt(z: str) -> BradescoConcessionReturnAuthentication:
    return BradescoConcessionReturnAuthentication(
        int(z[8:13]), z[14:78].rstrip(" "), z[78:103].rstrip(" "), _occurrences(z), z[103:152],
        z[152:192].rstrip(" "), z[192:215].rstrip(" "), z[215:230].rstrip(" "),
    )


def _payment(group: list[str], confirmed: bool, generated: date | None) -> BradescoConcessionReturnPayment:
    row, *complements = group
    tax = tuple(c for c in complements if c[13] == "W")
    single = {c[13]: c for c in complements if c[13] != "W"}
    if len(single) + len(tax) != len(complements):
        raise ValueError("Complemento B, 5 ou Z repetido na arrecadação Multipag.")
    if any(w[14] != str(i) for i, w in enumerate(tax, 1)):
        raise ValueError("Sequência do complemento W divergente na arrecadação Multipag.")
    b, five, z = single.get("B"), single.get("5"), single.get("Z")
    auth = _receipt(z) if z else None
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    due, day = _read_date(row[91:99]), _read_date(row[99:107])
    amount = _read_amount(row[107:122])
    payer, ours = row[122:142].rstrip(" "), row[142:162].rstrip(" ")
    codes = _occurrences(row)
    issuer = barcode[15:23] if barcode[1] == "6" else barcode[15:19]
    settled = (confirmed and row[14:17] == "000" and codes == ("00",) and row[162:230] == " " * 68
               and aligned_identifier(name) and aligned_identifier(payer) and aligned_identifier(ours)
               and due is not None and due.year >= 1000 and day is not None and day.year >= 1000
               and generated is not None and day <= generated and amount is not None and amount > 0
               and _ordinary_collection_profile(barcode) and _positive_digits(issuer)
               and _payment_value_matches(barcode, amount, exceptional_mod11_digit=0)
               and not tax and b is None and five is None and auth is not None
               and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and z[103:230] == " " * 127 and auth.occurrences in ((), ("00",)))
    return BradescoConcessionReturnPayment(
        int(row[8:13]), row[14:17], barcode, name, due, day, amount, payer, ours, row[162:230], codes,
        tax, b, _read_debit_list(five) if five else None, auth, settled,
    )


def _batch(number: int, rows: list[str], production: bool, *, file_header: str, generated_on: date | None):
    head, tail = rows[0], rows[-1]
    if (len(rows) < 3 or head[7:16] != "1C2211012" or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Multipag C/22/11 de arrecadação, versão 012.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (production and _valid_financial_controls(head, tail, file_header, head_codes + tail_codes, "01")
                 and aligned_identifier(head[32:52]) and aligned_identifier(head[72:102]) and _positive_digits(tail[59:65])
                 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",)))
    groups = _physical_groups(number, rows[1:-1], ("O", "complemento"), identify=_record_kind, repeatable=("complemento",))
    payments = tuple(_payment(group, confirmed, generated_on) for group in groups)
    total = _read_amount(tail[23:41])
    amounts = tuple(payment.payment_amount for payment in payments)
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return BradescoConcessionReturnBatch(number, "11", "012", head[18:32], head[32:52].rstrip(" "), head[52:72],
                                         head_codes, tail_codes, total, tail[59:65], payments)


def parse_bradesco_concession_return(content: bytes, *, production: bool = False) -> BradescoConcessionReturn:
    """Lê arrecadação com O e complementos. Informe produção para conciliar o perfil convencional O/Z."""
    version, sequence, generated, marker, candidate, batches = _read_multipag_return(
        content, production, _batch, "Esperado ao menos um lote de arrecadação Bradesco.",
    )
    if candidate:
        batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
        batches = _check_duplicate_keys(batches, attrgetter("barcode"))
    return BradescoConcessionReturn(version, sequence, generated, marker, batches)
