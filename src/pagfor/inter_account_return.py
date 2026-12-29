"""Retorno Inter de fornecedores em conta e Pix, arquivo 107 e lote 046."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from operator import attrgetter

from ._cnab240_return import (
    _check_duplicate_keys, _document, _occurrences, _physical_groups, _read_amount, _read_date,
)
from ._inter_return import _account, _identifier, read_inter_return


@dataclass(frozen=True, slots=True)
class InterAccountReturnPayment:
    sequence: int
    movement: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    payer_reference: str
    our_number: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    effective_date: date | None
    effective_amount: Decimal | None
    account_type: str
    ted_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str
    beneficiary_document: str
    ispb: str
    pix_document: str
    pix_initiation: str
    pix_txid: str
    pix_key: str
    raw_b_complement: str
    is_settled: bool
    raw_c_complement: str | None = None


@dataclass(frozen=True, slots=True)
class InterAccountReturnBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[InterAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class InterAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[InterAccountReturnBatch, ...]


def _payment(group: list[str], form: str, confirmed: bool, generated: date | None) -> InterAccountReturnPayment:
    if len(group) not in (2, 3) or group[1][13] != "B":
        raise ValueError("O retorno Inter exige um segmento B imediatamente após cada A.")
    a, b = group[:2]
    complement_c = group[2] if len(group) == 3 else None
    pix = form == "45"
    scheduled, effective = _read_date(a[93:101]), _read_date(a[154:162])
    amount, paid = _read_amount(a[119:134]), _read_amount(a[162:177])
    codes = _occurrences(a)
    settled = (complement_c is None and confirmed and form == "01" and codes == ("00",) and a[14:23] == "000000077"
               and _account(a[23:43]) and _identifier(a[43:73]) and _identifier(a[73:93])
               and a[101:119] == "BRL" + "0" * 15 and a[134:154] == " " * 20
               and a[177:199] == " " * 22 and a[199:201] == "01" and a[201:219] == " " * 18
               and a[219:224] in ("00005", "00010") and a[224:230] == " " * 6
               and scheduled is not None and effective is not None and generated is not None
               and scheduled <= effective <= generated and scheduled.weekday() < 5 and effective.weekday() < 5
               and amount is not None and amount > 0 and paid == amount
               and b[14:17] == "   " and _document(b[17], b[18:32]) and b[127:232] == " " * 105
               and b[232:240] in ("00000000", "00416968"))
    return InterAccountReturnPayment(
        int(a[8:13]), a[14:17], a[17:20], a[20:23], a[23:43], a[43:73].rstrip(" "),
        a[73:93].rstrip(" "), a[134:154].rstrip(" "), scheduled, amount, effective, paid,
        a[199:201], a[219:224].rstrip(" "), codes, b[17], b[18:32].rstrip(" "), b[232:240],
        a[177:191].rstrip(" ") if pix else "", b[14:17].rstrip(" ") if pix else "",
        b[32:67].rstrip(" ") if pix else "", b[127:226].rstrip(" ") if pix else "", b, settled, complement_c,
    )


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (len(rows) < 4 or header[7:11] != "1C20" or form not in ("01", "03", "45")
            or header[13:16] != "046" or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado lote Inter 046 de fornecedores com A/B e contagem válida.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    confirmed = (confirmed and header[16] == " " and header[17:102] == origin
                 and header[222:230] == " " * 8 and trailer[8:17] == " " * 9
                 and trailer[41:230] == "0" * 18 + " " * 171
                 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",)))
    payments = tuple(_payment(group, form, confirmed, generated)
                     for group in _physical_groups(number, rows[1:-1], "ABC"))
    amounts = [p.scheduled_amount for p in payments]
    if None in amounts or sum(amounts) != total:
        payments = tuple(replace(p, is_settled=False) for p in payments)
    return InterAccountReturnBatch(number, form, header[13:16], header[18:32], header[52:72],
                                   head_codes, tail_codes, total, payments)


def parse_inter_account_return(content: bytes, *, production: bool = False) -> InterAccountReturn:
    """Lê arquivo de retorno de fornecedores. A baixa do crédito em conta exige origem de produção."""
    sequence, generated, batches = read_inter_return(
        content, production=production, parse_batch=_batch,
        empty_message="Esperado ao menos um lote Inter de fornecedores.",
    )
    return InterAccountReturn("107", sequence, generated, _check_duplicate_keys(batches, attrgetter("payer_reference")))
