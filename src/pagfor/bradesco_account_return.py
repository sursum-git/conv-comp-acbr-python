"""Retorno Multipag Bradesco 089 dos lotes de fornecedores em conta 045."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from re import fullmatch
from typing import TypeVar

from ._cnab240_return import (
    _check_bank_numbers, _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows,
)

_ReturnBatch = TypeVar("_ReturnBatch")

# Tabela de ocorrências Multipag, pp. 5–7. O depósito judicial (00100) exige conciliação própria.
_TED_PURPOSES_FOR_SETTLEMENT = frozenset("""
    00001 00002 00003 00004 00005 00006 00007 00008 00009 00010 00011 00012 00013 00014 00015
    00018 00019 00023 00027 00028 00029 00030 00031 00033 00034 00035 00037 00038 00039 00040
    00041 00042 00043 00044 00045 00047 00050 00097 00101 00103 00104 00107 00108 00109 00110
    00111 00112 00113 00114 00117 00123 00124 00131 00132 00200 00201 00202 00203 00204 00205
    00206 00207 00208 00209 00300 00301 00302 00303 00500 00501 00502 00504 00505 00507 00508
    00509 00510 00511 00512 00513 00514 00515 00516 00517 00518 00519 00520
""".split())


@dataclass(frozen=True, slots=True)
class BradescoReturnAuthentication:
    sequence: int
    code: str
    protocol: str
    conversion_indicator: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BradescoReturnAdditionalData:
    income_tax: Decimal | None
    service_tax: Decimal | None
    financial_operations_tax: Decimal | None
    other_deductions: Decimal | None
    other_additions: Decimal | None
    substitute_account: str
    social_security: Decimal | None
    payment_account: str
    raw_fields: str


@dataclass(frozen=True, slots=True)
class BradescoReturnDebitList:
    number: str
    debit_time: str
    document_type: str
    document_number: str
    document_series: str
    issue_date: date | None
    occurrences: tuple[str, ...]
    raw_fields: str
    entry_code: str = ""
    statement_second_line: str = ""
    company_usage: str = ""
    judicial_claimant_name: str | None = None
    judicial_process_number: str | None = None
    judicial_pis_pasep: str | None = None
    tax_version: str | None = None
    tax_effective_time: str | None = None
    tax_revenue_code: str | None = None
    tax_municipality_code: str | None = None
    tax_plate: str | None = None
    tax_aiim_number: str | None = None
    tax_active_debt: str | None = None
    tax_exercise: str | None = None
    tax_single_installment: str | None = None


@dataclass(frozen=True, slots=True)
class BradescoPixReturn:
    """Campos do primeiro segmento B Pix, preservados para conferência."""

    initiation: str
    txid: str
    message: str
    key: str | None
    account_type: str | None
    ispb: str
    government_unit_code: str
    raw_information_12: str


@dataclass(frozen=True, slots=True)
class BradescoAccountReturnPayment:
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
    information: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None
    additional_data: BradescoReturnAdditionalData | None
    debit_list: BradescoReturnDebitList | None
    authentication: BradescoReturnAuthentication | None
    is_settled: bool
    ted_purpose: str = "     "
    raw_b_complements: tuple[str, ...] = ()
    additional_data_items: tuple[BradescoReturnAdditionalData, ...] = ()
    raw_c_complements: tuple[str, ...] = ()
    purpose_complement: str = ""
    pix: BradescoPixReturn | None = None


@dataclass(frozen=True, slots=True)
class BradescoAccountReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    debit_notice: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[BradescoAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BradescoAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    pix_marker: str
    batches: tuple[BradescoAccountReturnBatch, ...]


def _digits(field: str) -> bool:
    return field.isascii() and field.isdigit()


def _identifier(field: str) -> bool:
    return field.isascii() and field.isprintable() and bool(field.strip(" 0"))


def _document(kind: str, digits: str) -> bool:
    return (_digits(digits) and bool(digits.strip("0"))
            and (kind == "2" or (kind == "1" and digits.startswith("000"))))


def _account(field: str) -> bool:
    return (_digits(field[:5]) and bool(field[:5].strip("0"))
            and _digits(field[6:18]) and bool(field[6:18].strip("0"))
            and field[18].isascii() and field[18].isalnum()
            and all(c == " " or (c.isascii() and c.isalnum()) for c in (field[5], field[19])))


def _destination(row: str, b: str | None, header: str) -> bool:
    form, chamber, bank = header[11:13], row[17:20], row[20:23]
    if not (_account(row[23:43]) and row[43:73].strip() and row[177:217] == " " * 40):
        return False
    if b is not None and (b[14:17] != "   " or not _document(b[17], b[18:32])
                          or b[226:232] not in ("000000", " " * 6) or b[232:240] not in ("0" * 8, " " * 8)):
        return False
    if form in ("01", "05"):
        return bank == "237" and chamber == "000" and row[217:226] == " " * 9
    purpose = row[219:224]
    if (form not in ("03", "41", "43") or b is None or chamber != "018" or not _digits(bank)
            or bank in ("000", "237") or row[217:219] != "  " or purpose not in _TED_PURPOSES_FOR_SETTLEMENT
            or row[224:226] != "CC"):
        return False
    same_owner = b[17:32] == header[17:32]
    return (purpose != "00110" or same_owner) and (form == "03" or (form == "43") == same_owner)


def _read_debit_list(
    row: str, *, account: bool = False, tax_form: str | None = None,
) -> BradescoReturnDebitList:
    """Preserva o segmento 5 e interpreta a cauda conforme o serviço do lote."""
    if account and tax_form is not None:
        raise ValueError("O segmento 5 Bradesco não pode ser simultaneamente de conta e tributário.")
    context: dict[str, str] = {}
    if account:
        context = {
            "judicial_claimant_name": row[135:165],
            "judicial_process_number": row[165:190],
            "judicial_pis_pasep": row[190:205],
        }
    elif tax_form is not None:
        context = {
            "tax_version": row[135:138],
            "tax_effective_time": row[138:144],
            "tax_revenue_code": row[144:150],
            "tax_municipality_code": row[150:154],
            "tax_plate": row[154:161],
            "tax_aiim_number": row[161:170],
            "tax_active_debt": row[170:183],
            "tax_exercise": row[183:187],
            "tax_single_installment": row[187:197],
        }
    return BradescoReturnDebitList(
        row[17:26], row[26:32], row[92:95], row[95:110], row[110:112], _read_date(row[127:135]),
        _occurrences(row), row[14:], row[32:37], row[37:42], row[42:92], **context,
    )


def _read_authentication(row: str) -> BradescoReturnAuthentication:
    return BradescoReturnAuthentication(int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "),
                                        row[103:106], _occurrences(row))


def _read_pix_b(row: str | None, form: str) -> BradescoPixReturn | None:
    """Interpreta o B de Pix sem validar a chave nem substituir os dados brutos."""
    if form != "45" or row is None or row[14:17] not in ("01 ", "02 ", "03 ", "04 ", "05 "):
        return None
    initiation = row[14:16]
    information = row[127:226]
    return BradescoPixReturn(
        initiation=initiation,
        txid=row[32:67].rstrip(" "),
        message=row[67:127].rstrip(" "),
        key=information.rstrip(" ") if initiation != "05" else None,
        account_type=information[:2] if initiation == "05" else None,
        ispb=row[232:240],
        government_unit_code=row[226:232],
        raw_information_12=information,
    )


def _payment(rows: list[str], header: str, production: bool, generated_on: date | None) -> BradescoAccountReturnPayment:
    row = rows[0]
    details = {detail[13]: detail for detail in rows[1:]}
    b_rows = tuple(detail for detail in rows[1:] if detail[13] == "B")
    c_rows = tuple(detail for detail in rows[1:] if detail[13] == "C")
    b, five, z = (details.get(segment) for segment in "B5Z")
    if b_rows:
        b = b_rows[0]
    additional_items = tuple(
        BradescoReturnAdditionalData(
            *(_read_amount(c[pos:pos + 15]) for pos in (17, 32, 47, 62, 77)), c[92:112],
            _read_amount(c[112:127]), c[127:147], c[14:],
        ) for c in c_rows
    )
    additional = additional_items[0] if additional_items else None
    debit = _read_debit_list(five, account=True) if five is not None else None
    auth = _read_authentication(z) if z is not None else None
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    codes = _occurrences(row)
    settled = (production and row[14:17] == "000" and set(codes) == {"00"} and row[101:119] == "BRL" + "0" * 15
               and _identifier(row[73:93]) and _identifier(row[134:154]) and _destination(row, b, header)
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and row[226:229] == "   " and row[229] == "0" and additional is None and debit is None
               and len(b_rows) <= 1 and (b is None or not b[32:226].strip(" 0"))
               and (auth is None or (_identifier(auth.code) and _identifier(auth.protocol)
                                    and z[103:230] == " " * 127 and set(auth.occurrences) <= {"00"})))
    return BradescoAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        row[73:93].rstrip(" "), row[134:154].rstrip(" "), scheduled, amount, effective, paid, row[177:217], codes,
        b[17] if b else None, b[18:32] if b else None, b[14:] if b else None, additional, debit, auth, settled,
        ted_purpose=row[219:224], raw_b_complements=b_rows,
        additional_data_items=additional_items, raw_c_complements=c_rows,
        purpose_complement=row[224:226],
        pix=_read_pix_b(b, header[11:13]),
    )


def _batch(number: int, rows: list[str], production: bool, *, file_header: str, generated_on: date | None,
           require_identification: bool = False):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (len(rows) < 3 or header[7:11] != "1C20" or header[13:16] != "045"
            or form not in ("01", "02", "03", "05", "10", "20", "41", "43", "45")
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Multipag C/20 em conta, versão 045.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    production = (production and header[17:72] == file_header[17:72] and header[16] == " "
                  and header[222:230] == "01" + " " * 6 and set(head_codes + tail_codes) <= {"00"}
                  and trailer[8:17] == " " * 9 and trailer[41:59] == "0" * 18 and _digits(trailer[59:65])
                  and trailer[65:230] == " " * 165)
    payments = tuple(_payment(group, header, production, generated_on)
                     for group in _physical_groups(number, rows[1:-1], "ABC5Z", repeatable=("B", "C")))
    if require_identification:
        payments = tuple(replace(p, is_settled=False) if p.beneficiary_document is None else p for p in payments)
    total = _read_amount(trailer[23:41])
    amounts = [p.scheduled_amount for p in payments]
    if None in amounts or total != sum(amounts) or any(r[104:119] != "0" * 15 for r in rows[1:-1] if r[13] == "A"):
        payments = tuple(replace(p, is_settled=False) for p in payments)
    return BradescoAccountReturnBatch(number, form, header[18:32], header[32:52], header[52:72], trailer[59:65],
                                      head_codes, tail_codes, total, payments)


def _valid_financial_controls(header: str, trailer: str, file_header: str, codes: tuple[str, ...], method: str) -> bool:
    bank_name = file_header[102:132].rstrip(" ")
    clock = file_header[151:157]
    return (header[17:102] == file_header[17:102] and header[16] == " "
                 and bank_name in ("BRADESCO", "BANCO BRADESCO S.A", "BANCO BRADESCO S.A.")
                 and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", clock) is not None
                 and file_header[166:171] in ("01600", "06250") and file_header[174:191] == " " * 17
                 and header[222:230] == method + " " * 6 and set(codes) <= {"00"}
                 and trailer[8:17] == " " * 9 and trailer[41:59] == "0" * 18 and _digits(trailer[59:65])
                 and trailer[65:230] == " " * 165)


def _read_multipag_rows(content: bytes) -> tuple[list[str], str, int, date | None, str]:
    """Lê o envelope físico comum dos retornos Multipag 089."""
    rows = _read_rows(content, b"237", "Bradesco")
    if len(rows) < 2 or rows[0][:8] != "23700000" or rows[-1][:8] != "23799999" or rows[0][142] != "2":
        raise ValueError("Esperados cabeçalho de retorno Bradesco e trailer de arquivo.")
    header, trailer = rows[0], rows[-1]
    version, sequence, marker = header[163:166], header[157:163], header[171:174]
    if version != "089" or not _digits(sequence) or int(sequence) == 0:
        raise ValueError("Esperado retorno Multipag versão 089 com sequencial de arquivo válido.")
    generated_on = _read_date(header[143:151])
    return rows, version, int(sequence), generated_on, marker


def _read_multipag_return(
    content: bytes, production: bool, read_batch: Callable[..., _ReturnBatch], empty_message: str,
) -> tuple[str, int, date | None, str, bool, tuple[_ReturnBatch, ...]]:
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows, version, sequence, generated_on, marker = _read_multipag_rows(content)
    header, trailer = rows[0], rows[-1]
    confirmed = (production and _document(header[17], header[18:32]) and _identifier(header[32:52])
                 and _account(header[52:72]) and marker == "   " and header[8:17] == " " * 9
                 and header[132:142] == " " * 10 and header[211:240] == " " * 29
                 and trailer[8:17] == " " * 9 and trailer[29:] == "000000" + " " * 205)
    batches = _read_lots(rows, partial(read_batch, file_header=header, generated_on=generated_on), confirmed, empty_message)
    return version, sequence, generated_on, marker, confirmed, batches


def parse_bradesco_account_return(content: bytes, *, production: bool = False,
                                  require_identification: bool = False) -> BradescoAccountReturn:
    """Lê o retorno Multipag; opcionalmente exige identificação no segmento B para baixa."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    version, sequence, generated_on, marker, confirmed, batches = _read_multipag_return(
        content, production, partial(_batch, require_identification=require_identification),
        "Esperado ao menos um lote de pagamentos em conta Bradesco.",
    )
    if confirmed:
        batches = _check_bank_numbers(batches)
        # G021 separa os arquivos Pix; perfil misto exige conferência de todos os lotes.
        if any(batch.form == "45" for batch in batches):
            batches = tuple(replace(batch, payments=tuple(replace(p, is_settled=False) for p in batch.payments))
                            for batch in batches)
    return BradescoAccountReturn(version, sequence, generated_on, marker, batches)
