"""Retorno Caixa CNAB 240 de pagamentos a fornecedores em conta (A/B/Z)."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from typing import TypeVar

from ._acbr_account_return import AcbrAccountReturnRetention, _retention
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows


_ReturnBatch = TypeVar("_ReturnBatch")


@dataclass(frozen=True, slots=True)
class CaixaReturnAuthentication:
    sequence: int
    tax_authentication: str
    protocol: str
    raw_reserved: str


def _read_authentication(row: str) -> CaixaReturnAuthentication:
    return CaixaReturnAuthentication(int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "), row[103:])


def _valid_authentication(auth: CaixaReturnAuthentication) -> bool:
    return (not auth.tax_authentication and len(auth.protocol) == 25 and _positive(auth.protocol)
            and auth.raw_reserved == " " * 137)


@dataclass(frozen=True, slots=True)
class CaixaAccountReturnPayment:
    sequence: int
    movement: str
    instruction: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    payer_reference: str
    our_number: str
    account_type: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    installments: str
    installment: str
    effective_date: date | None
    effective_amount: Decimal | None
    information: str
    doc_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None
    authentication: CaixaReturnAuthentication | None
    is_settled: bool
    beneficiary_notice: str = "0"
    retentions: tuple[AcbrAccountReturnRetention, ...] = ()
    raw_c_complements: tuple[str, ...] = ()
    raw_b_complements: tuple[str, ...] = ()
    installment_block_indicator: str = ""
    installment_frequency: str = ""
    installment_day_or_period: str = ""


@dataclass(frozen=True, slots=True)
class CaixaAccountReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[CaixaAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class CaixaAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaAccountReturnBatch, ...]


def _digits(field: str) -> bool:
    return field.isascii() and field.isdigit()


def _positive(field: str) -> bool:
    return _digits(field) and bool(field.strip("0"))


def _document(subject: str) -> bool:
    kind, number = subject[0], subject[1:]
    return _positive(number) and (kind == "2" or (kind == "1" and number.startswith("000")))


def _account(field: str, *, external: bool = False) -> bool:
    agency_digit, account_digit = field[5], field[18]
    return (_positive(field[:5]) and _positive(field[6:18]) and field[19] == " "
            and (agency_digit == " " or (agency_digit.isascii() and agency_digit.isalnum()))
            and ((external and account_digit == " ") or (account_digit.isascii() and account_digit.isalnum())))


def _destination(row: str, form: str) -> bool:
    chamber, bank, kind = row[17:20], row[20:23], row[92]
    if not _account(row[23:43], external=bank != "104") or not row[43:73].strip():
        return False
    if form in ("01", "05"):
        return chamber == "000" and bank == "104" and row[28] != " " and kind == ("1" if form == "01" else "2")
    return form == "41" and chamber == "018" and bank != "104" and _positive(bank) and kind in ("1", "2")


def _beneficiary_matches(b: str | None, scheduled: date | None) -> bool:
    return (b is not None and scheduled is not None and b[14:17] == "   " and _document(b[17:32])
            and b[32:62] == " " * 30 and b[62:67] in (" " * 5, "0" * 5)
            and b[67:117] == " " * 50 and b[117:125] in (" " * 8, "0" * 8) and b[125:127] == "  "
            and _read_date(b[127:135]) == scheduled and b[135:210] == "0" * 75 and b[210:] == " " * 30)


def _payment(rows: list[str], form: str, candidate: bool, generated_on: date | None) -> CaixaAccountReturnPayment:
    row = rows[0]
    details = rows[1:]
    b_rows = tuple(detail for detail in details if detail[13] == "B")
    b = b_rows[0] if b_rows else None
    z = next((detail for detail in details if detail[13] == "Z"), None)
    c_rows = tuple(detail for detail in details if detail[13] == "C")
    if c_rows and b is None:
        raise ValueError("Segmento C de retenção Caixa exige o segmento B anterior.")
    auth = None if z is None else _read_authentication(z)
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    codes = _occurrences(row)
    settled = (form != "71" and candidate and row[14:17] == "000" and set(codes) == {"00"} and _destination(row, form)
               and _positive(row[73:79]) and row[79:92] == " " * 13 and row[101:119] == "BRL" + "0" * 15
               and row[134:146] == " " * 12 and row[146:150] == "01N1" and row[152:154] == "00"
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and row[150:152] == row[93:95]
               and amount is not None and amount > 0 and amount == paid and len(b_rows) == 1 and _beneficiary_matches(b, scheduled)
               and row[177:217] == " " * 40 and row[217:219] == "00" and row[219:229] == " " * 10
               and row[229] in "02567"
               and (auth is None or _valid_authentication(auth)) and not c_rows)
    return CaixaAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        row[73:79], row[134:143].rstrip(" "), row[92], scheduled, amount, row[146:148], row[152:154], effective, paid,
        row[177:217], row[217:219], codes, b[17] if b else None, b[18:32] if b else None, b[14:] if b else None,
        auth, settled, beneficiary_notice=row[229], retentions=tuple(_retention(detail) for detail in c_rows),
        raw_c_complements=tuple(detail[14:] for detail in c_rows), raw_b_complements=b_rows,
        installment_block_indicator=row[148], installment_frequency=row[149], installment_day_or_period=row[150:152],
    )


def _batch(number: int, rows: list[str], candidate: bool, *, generated_on: date | None, file_header: str):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    commitment = header[38:40]
    if (len(rows) < 3 or header[7:11] != "1C20" or header[13:16] != "041" or form not in ("01", "03", "05", "41", "71")
            or (commitment != "01" and (commitment != "03" or form != "41"))
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Caixa C/20 de fornecedores em conta, versão 041.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    candidate = (candidate and commitment == "01"
                 and _valid_batch_controls(header, trailer, file_header, header_codes + trailer_codes))
    segments, repeatable = ("ABCZ", ("B", "C")) if form != "71" else ("ABZ", ())
    payments = tuple(_payment(group, form, candidate, generated_on)
                     for group in _physical_groups(number, rows[1:-1], segments, repeatable=repeatable))
    amounts = [payment.scheduled_amount for payment in payments if payment.movement == "0"]
    total = _read_amount(trailer[23:41])
    if None in amounts or total != sum(amounts) or any(payment.movement not in ("0", "9") for payment in payments):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return CaixaAccountReturnBatch(number, form, header[18:32], header[32:44], header[52:72],
                                   header_codes, trailer_codes, total, payments)


def _reference_key(batch: CaixaAccountReturnBatch, payment: CaixaAccountReturnPayment) -> tuple[str, str, date | None]:
    return batch.agreement_code, payment.payer_reference, payment.scheduled_date


def _without_duplicate_references(batches: tuple[CaixaAccountReturnBatch, ...]) -> tuple[CaixaAccountReturnBatch, ...]:
    counts = Counter(_reference_key(batch, payment) for batch in batches for payment in batch.payments)
    if all(count == 1 for count in counts.values()):
        return batches
    return tuple(replace(batch, payments=tuple(
        replace(payment, is_settled=False) if payment.is_settled and counts[_reference_key(batch, payment)] > 1 else payment
        for payment in batch.payments
    )) for batch in batches)


def _valid_batch_controls(header: str, trailer: str, file_header: str, codes: tuple[str, ...]) -> bool:
    return (header[17:38] == file_header[17:38] and _digits(header[40:44])
            and header[44:46] == file_header[38:40] and header[52:72] == file_header[52:72]
            and header[16] == " " and header[46:52] == " " * 6 and set(codes) <= {"00"}
            and trailer[8:17] == " " * 9 and trailer[41:65] == "0" * 24 and trailer[65:230] == " " * 165)


def _file_matches_payment_profile(header: str) -> bool:
    return (header[8:17] == " " * 9 and header[41:52] == "    0000   "
            and header[102:142] == "CAIXA".ljust(40) and header[166:171] == "01600"
            and header[211:] == " " * 14 + "000" + " " * 12)


def _without_duplicate_receipts(batches: tuple[_ReturnBatch, ...], reference_key: Callable) -> tuple[_ReturnBatch, ...]:
    references = Counter(reference_key(batch, payment) for batch in batches for payment in batch.payments)
    protocols = Counter(payment.authentication.protocol for batch in batches for payment in batch.payments
                        if payment.authentication)
    checked_batches = []
    for batch in batches:
        payments = []
        for payment in batch.payments:
            auth = payment.authentication
            if payment.is_settled and auth and (references[reference_key(batch, payment)] > 1 or protocols[auth.protocol] > 1):
                payment = replace(payment, is_settled=False)
            payments.append(payment)
        checked_batches.append(replace(batch, payments=tuple(payments)))
    return tuple(checked_batches)


def _read_caixa_return(content: bytes, production: bool, read_batch: Callable[..., _ReturnBatch], empty_message: str,
                       *, file_controls: Callable[[str, str], bool] | None = None
                       ) -> tuple[str, int, date | None, str, bool, tuple[_ReturnBatch, ...]]:
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"104", "Caixa")
    if len(rows) < 2 or rows[0][:8] != "10400000" or rows[-1][:8] != "10499999" or rows[0][142] != "2":
        raise ValueError("Esperados cabeçalho de retorno Caixa e trailer de arquivo.")
    header, trailer = rows[0], rows[-1]
    version, sequence, environment = header[163:166], header[157:163], header[40]
    if version != "080" or not _positive(sequence):
        raise ValueError("Esperado retorno Caixa versão 080 com NSA válido.")
    if file_controls is not None and not file_controls(header, trailer):
        raise ValueError("Esperados controles de arquivo compatíveis com o retorno Caixa.")
    generated_on = _read_date(header[143:151])
    candidate = (production and environment == "P" and _document(header[17:32]) and _positive(header[32:38])
                 and _digits(header[38:40]) and _account(header[52:72]) and header[171:191] == " " * 20
                 and trailer[8:17] == " " * 9 and trailer[29:] == "000000" + " " * 205)
    batches = _read_lots(rows, partial(read_batch, generated_on=generated_on, file_header=header), candidate, empty_message)
    return version, int(sequence), generated_on, environment, candidate, batches


def parse_caixa_account_return(content: bytes, *, production: bool = False) -> CaixaAccountReturn:
    """Lê A/B/C*/Z Caixa 080. Use production=True para arquivos do canal de produção confirmado."""
    version, sequence, generated_on, environment, candidate, batches = _read_caixa_return(
        content, production, _batch, "Esperado ao menos um lote de pagamentos em conta Caixa.",
    )
    if candidate:
        batches = _without_duplicate_references(batches)
    return CaixaAccountReturn(version, sequence, generated_on, environment, batches)
