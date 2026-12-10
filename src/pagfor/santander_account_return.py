"""Leitura de retornos Santander de fornecedores em conta (A, B e Z)."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from re import fullmatch

from ._cnab240_return import _occurrences, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class SantanderReturnAuthentication:
    sequence: int
    code: str
    protocol: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SantanderAccountReturnPayment:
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
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None
    authentication: SantanderReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class SantanderAccountReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    debit_notice: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[SantanderAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SantanderAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderAccountReturnBatch, ...]


def _positive_digits(value: str) -> bool:
    return value.isascii() and value.isdigit() and bool(value.strip("0"))


def _document(kind: str, number: str) -> bool:
    if kind == "1":
        return number.startswith("000") and _positive_digits(number[3:])
    return kind == "2" and bool(number.strip("0")) and fullmatch(r"[A-Z0-9]{12}[0-9]{2}", number) is not None


def _origin(record: str) -> bool:
    return (_document(record[17], record[18:32]) and record[32:36] == "0033" and _positive_digits(record[36:40])
            and _positive_digits(record[40:52]) and _positive_digits(record[52:57])
            and _positive_digits(record[58:70]) and record[70].isascii() and record[70].isalnum()
            and record[71] == " ")


def _destination(row: str, form: str, b: str | None) -> bool:
    bank, chamber = row[20:23], row[17:20]
    digit = row[41]
    if not (_positive_digits(row[23:28]) and _positive_digits(row[29:41]) and digit.isascii() and digit.isalnum()
            and row[43:73].strip()):
        return False
    identified = b is not None and _document(b[17], b[18:32])
    if form in ("01", "05"):
        optional_document = b is None or (b[17] == "0" and b[18:32] in (" " * 14, "0" * 14))
        return bank == "033" and chamber == "000" and (identified or optional_document)
    # G029 assume N para indicador em branco. TED judicial ou para IF e a rota 888 ficam para conferência.
    return (form == "03" and digit.isdigit() and b is not None and identified and b[231] in (" ", "N") and bank != "033"
            and _positive_digits(bank) and chamber in ("018", "810"))


def _payment(rows: list[str], form: str, production: bool, generated_on: date | None) -> SantanderAccountReturnPayment:
    row, *complements = rows
    b = next((detail for detail in complements if detail[13] == "B"), None)
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = None if z is None else SantanderReturnAuthentication(
        int(z[8:13]), z[14:78].rstrip(" "), z[78:103].rstrip(" "), _occurrences(z),
    )
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    payer, ours = row[73:93].rstrip(" "), row[134:154].rstrip(" ")
    codes = _occurrences(row)
    settled = (production and row[14:17] == "000" and set(codes) == {"00"} and row[101:104] == "BRL"
               and row[104:119] == "0" * 15 and bool(payer.strip()) and bool(ours.strip(" 0"))
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and row[217:219] == "  " and row[226:229] == "   " and _destination(row, form, b)
               and (b is None or b[14:17] == "   ")
               and (auth is None or (bool(auth.code.strip(" 0")) and z[103:230] == " " * 127
                                      and set(auth.occurrences) <= {"00"})))
    return SantanderAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        payer, ours, scheduled, amount, effective, paid, codes, b[17] if b else None, b[18:32] if b else None,
        b[14:] if b else None, auth, settled,
    )


def _groups(number: int, details: list[str]):
    group = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        segment = row[13]
        if segment == "A":
            if group:
                yield group
            group = [row]
        elif ((segment == "B" and len(group) == 1)
              or (segment == "Z" and group and group[-1][13] in ("A", "B"))):
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {segment!r} sem A, duplicado ou fora de ordem.")
    if group:
        yield group


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None, identity: str):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (len(rows) < 3 or header[7:11] != "1C20" or form not in ("01", "03", "05", "45") or header[13:16] != "031"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander C/20 de pagamentos em conta, versão 031.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    production = (production and _origin(header) and header[17:52] == identity and set(head_codes + tail_codes) <= {"00"}
                  and trailer[41:59] == "0" * 18 and trailer[65:230] == " " * 165)
    payments = tuple(_payment(group, form, production, generated_on) for group in _groups(number, rows[1:-1]))
    amounts = [payment.scheduled_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SantanderAccountReturnBatch(number, form, header[18:32], header[32:52], header[52:72], trailer[59:65],
                                        head_codes, tail_codes, total, payments)


def parse_santander_account_return(content: bytes, *, production: bool = False) -> SantanderAccountReturn:
    """Lê lotes C/20 de pagamentos em conta. Use production=True para o retorno de produção confirmado."""
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"033", "Santander")
    if len(rows) < 2 or rows[0][:8] != "03300000" or rows[-1][:8] != "03399999" or rows[0][142] != "2":
        raise ValueError("Esperado arquivo retorno Santander com cabeçalho e trailer de arquivo.")
    header = rows[0]
    version, sequence = header[163:166], header[157:163]
    if version != "060" or not _positive_digits(sequence):
        raise ValueError("Esperado retorno Santander versão 060 e sequencial de arquivo válido.")
    generated_on, codes = _read_date(header[143:151]), _occurrences(header)
    confirmed = production and _origin(header) and set(codes) <= {"00"} and rows[-1][29:] == " " * 211
    batches = _read_lots(rows, partial(_parse_batch, generated_on=generated_on, identity=header[17:52]), confirmed,
                         "Esperado ao menos um lote de pagamentos em conta Santander.")
    if confirmed:
        numbers = Counter(payment.our_number for batch in batches for payment in batch.payments)
        batches = tuple(replace(batch, payments=tuple(
            replace(payment, is_settled=False) if payment.is_settled and numbers[payment.our_number] > 1 else payment
            for payment in batch.payments
        )) for batch in batches)
    return SantanderAccountReturn(version, int(sequence), generated_on, codes, batches)
