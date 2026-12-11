"""Leitura de retornos Sicredi de fornecedores em conta (A, B e Z)."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._cnab240_return import (
    _check_bank_numbers, _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows,
)


_CONVENTIONAL_TED_PURPOSES = frozenset(f"{purpose:05d}" for purpose in range(1, 12))


@dataclass(frozen=True, slots=True)
class SicrediReturnAuthentication:
    sequence: int
    code: str
    protocol: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SicrediAccountReturnPayment:
    sequence: int
    movement: str
    instruction: str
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
    ted_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None
    authentication: SicrediReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class SicrediAccountReturnBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[SicrediAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SicrediAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[SicrediAccountReturnBatch, ...]


def _positive_digits(field: str) -> bool:
    return field.isascii() and field.isdigit() and bool(field.strip("0"))


def _document(kind: str, field: str) -> bool:
    return _positive_digits(field) and (kind == "2" or (kind == "1" and field.startswith("000")))


def _identifier(field: str) -> bool:
    return bool(field.strip(" 0")) and field.isascii() and field.isprintable()


def _origin(row: str) -> bool:
    return (_document(row[17], row[18:32]) and _identifier(row[32:36]) and row[36:52] == " " * 16
            and _positive_digits(row[52:57]) and _positive_digits(row[58:70]) and row[70] in "0123456789"
            and row[71] == " " and _identifier(row[72:102]))


def _destination(row: str, form: str) -> bool:
    bank, chamber, purpose = row[20:23], row[17:20], row[219:224]
    if (not _positive_digits(row[23:28]) or not _positive_digits(row[29:41]) or not _identifier(row[43:73])
            or not row[41].isascii() or not row[41].isalnum() or row[217:219] != "  " or row[224:230] != "     0"):
        return False
    if form == "01":
        return bank == "748" and chamber == "000" and purpose == " " * 5
    return _positive_digits(bank) and bank != "748" and chamber == "018" and purpose in _CONVENTIONAL_TED_PURPOSES


def _beneficiary(row: str, amount: Decimal) -> bool:
    due_date = row[127:135]
    return (row[14:17] == "   " and _document(row[17], row[18:32])
            and (due_date == "00000000" or _read_date(due_date) is not None)
            and _read_amount(row[135:150]) in (Decimal(0), amount) and row[150:210] == "0" * 60
            and row[210:225] == " " * 15 and row[225] == "0" and row[226:240] == " " * 14)


def _payment(rows: list[str], form: str, production: bool, generated_on: date | None) -> SicrediAccountReturnPayment:
    row, *complements = rows
    b = next((detail for detail in complements if detail[13] == "B"), None)
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = None if z is None else SicrediReturnAuthentication(
        int(z[8:13]), z[14:78].rstrip(" "), z[78:103].rstrip(" "), _occurrences(z),
    )
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    payer, ours = row[73:93].rstrip(" "), row[134:154].rstrip(" ")
    codes = _occurrences(row)
    settled = (production and row[14:17] == "000" and codes == ("00",)
               and row[101:119] == "BRL" + "0" * 15 and _identifier(payer) and not payer.startswith(" ")
               and _identifier(ours)
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and _destination(row, form) and b is not None and _beneficiary(b, amount)
               and z is not None and auth is not None and _identifier(auth.code) and _identifier(auth.protocol)
               and auth.occurrences in ((), ("00",)) and z[103:230] == " " * 127)
    return SicrediAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        payer, ours, scheduled, amount, effective, paid, row[219:224], codes,
        b[17] if b else None, b[18:32] if b else None, b[14:] if b else None, auth, settled,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None,
                 identity: str) -> SicrediAccountReturnBatch:
    header, trailer = rows[0], rows[-1]
    form, version = header[11:13], header[13:16]
    if (len(rows) < 3 or header[7:11] != "1C20" or form not in ("01", "41") or version != "045"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicredi C/20 nas formas 01 ou 41, versão 045.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    production = (production and _origin(header) and header[17:72] == identity and header[16] == " "
                  and header[222:230] == " " * 8 and set(head_codes + tail_codes) <= {"00"}
                  and trailer[8:17] == " " * 9 and trailer[41:59] == "0" * 18 and trailer[59:230] == " " * 171)
    payments = tuple(_payment(group, form, production, generated_on)
                     for group in _physical_groups(number, rows[1:-1], "ABZ"))
    amounts = tuple(payment.scheduled_amount for payment in payments)
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SicrediAccountReturnBatch(number, form, version, header[18:32], header[32:36], header[52:72],
                                     head_codes, tail_codes, total, payments)


def _check_authentications(batches: tuple[SicrediAccountReturnBatch, ...]) -> tuple[SicrediAccountReturnBatch, ...]:
    auths = [payment.authentication for batch in batches for payment in batch.payments if payment.authentication]
    protocols = Counter(auth.protocol for auth in auths)
    codes = Counter(auth.code for auth in auths)
    checked_batches = []
    for batch in batches:
        payments = []
        for payment in batch.payments:
            auth = payment.authentication
            if payment.is_settled and auth and (protocols[auth.protocol] > 1 or codes[auth.code] > 1):
                payment = replace(payment, is_settled=False)
            payments.append(payment)
        checked_batches.append(replace(batch, payments=tuple(payments)))
    return tuple(checked_batches)


def parse_sicredi_account_return(content: bytes, *, production: bool = False) -> SicrediAccountReturn:
    """Lê retornos Sicredi 089/045 de crédito em conta e TED. Informe o ambiente de origem para habilitar a baixa."""
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"748", "Sicredi")
    if len(rows) < 2 or rows[0][:8] != "74800000" or rows[-1][:8] != "74899999" or rows[0][142] != "2":
        raise ValueError("Esperado arquivo retorno Sicredi com cabeçalho e trailer de arquivo.")
    header, trailer = rows[0], rows[-1]
    version, sequence = header[163:166], header[157:163]
    if version != "089" or not _positive_digits(sequence):
        raise ValueError("Esperado retorno Sicredi versão 089 e sequencial de arquivo válido.")
    generated_on = _read_date(header[143:151])
    confirmed = (production and _origin(header) and header[8:17] == " " * 9 and header[151:157] == " " * 6
                 and header[102:132] == "SICREDI".ljust(30) and header[132:142] == " " * 10
                 and header[166:171].isascii() and header[166:171].isdigit()
                 and header[171:191] == " " * 20 and header[211:] == " " * 29
                 and trailer[8:17] == " " * 9 and trailer[29:] == "000000" + " " * 205)
    batches = _read_lots(rows, partial(_parse_batch, generated_on=generated_on, identity=header[17:72]), confirmed,
                         "Esperado ao menos um lote de pagamentos em conta Sicredi.")
    if confirmed:
        batches = _check_authentications(_check_bank_numbers(batches))
    return SicrediAccountReturn(version, int(sequence), generated_on, batches)
