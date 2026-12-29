"""Leitura de retornos Santander de fornecedores em conta (A, B e Z)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._acbr_account_return import AcbrAccountReturnRetention, _retention
from ._santander_account import _destination, _document, _positive_digits
from ._cnab240_return import _check_bank_numbers, _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class SantanderReturnAuthentication:
    sequence: int
    code: str
    protocol: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SantanderJudicialTedReturn:
    """Dados judiciais preservados para conferência, sem validar o processo."""

    process_number: str
    defendant_tax_id: str
    reserved: str
    beneficiary_indicator: str | None
    raw_information: str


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
    credited_payment_account: str | None = None
    raw_c_complement: str | None = None
    raw_b_complements: tuple[str, ...] = ()
    retentions: tuple[AcbrAccountReturnRetention, ...] = ()
    raw_c_complements: tuple[str, ...] = ()
    judicial: SantanderJudicialTedReturn | None = None
    purpose_complement: str = ""
    beneficiary_indicator: str | None = None
    information_2: str = field(default="", kw_only=True)
    raw_segment_a: str = field(default="", repr=False, compare=False, kw_only=True)
    ted_purpose: str | None = field(default=None, kw_only=True)
    beneficiary_notice: str | None = field(default=None, kw_only=True)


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
    service: str = "20"


@dataclass(frozen=True, slots=True)
class SantanderAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderAccountReturnBatch, ...]


def _origin(record: str) -> bool:
    return (_document(record[17], record[18:32]) and record[32:36] == "0033" and _positive_digits(record[36:40])
            and _positive_digits(record[40:52]) and _positive_digits(record[52:57])
            and _positive_digits(record[58:70]) and record[70].isascii() and record[70].isalnum()
            and record[71] == " ")


def _payment(rows: list[str], service: str, form: str, production: bool,
             generated_on: date | None) -> SantanderAccountReturnPayment:
    row, *complements = rows
    b_rows = [detail for detail in complements if detail[13] == "B"]
    b = b_rows[0] if b_rows else None
    c_rows = [detail for detail in complements if detail[13] == "C"]
    c = c_rows[0] if service == "23" and c_rows else None
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    if service == "23" and c is None:
        raise ValueError("Retorno Santander C/23 exige segmento C para cada TED em conta de pagamento.")
    retentions = tuple(_retention(detail) for detail in c_rows) if service == "20" else ()
    auth = None if z is None else SantanderReturnAuthentication(
        int(z[8:13]), z[14:78].rstrip(" "), z[78:103].rstrip(" "), _occurrences(z),
    )
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    payer, ours = row[73:93].rstrip(" "), row[134:154].rstrip(" ")
    codes = _occurrences(row)
    judicial_prefix = form == "03" and row[177:180] == "JUD"
    judicial_indicator = form == "03" and any(detail[231] == "J" for detail in b_rows)
    structured_judicial = (judicial_prefix and row[180:198].isascii() and row[180:198].isdigit()
                           and bool(row[198:212].strip()) and row[212:217] == "00000")
    is_judicial = judicial_indicator or structured_judicial
    judicial = (SantanderJudicialTedReturn(row[180:198], row[198:212].rstrip(" "), row[212:217],
                                           b[231] if b else None, row[177:217]) if is_judicial else None)
    # A free-text message may begin with JUD. Retain it, but do not settle an ambiguous return.
    settled = (service == "20" and form not in ("10", "20") and production
               and not (judicial_prefix or judicial_indicator)
               and (b is None or b[18:32].isdigit() or (b[17] == "0" and b[18:32] == " " * 14))
               and row[14:17] == "000" and set(codes) == {"00"}
               and row[101:104] == "BRL"
               and row[104:119] == "0" * 15 and bool(payer.strip()) and bool(ours.strip(" 0"))
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and row[217:219] == "  " and row[226:229] == "   " and _destination(row, form, b)
               and (form != "03" or row[224:226] in ("  ", "CC"))
               and len(b_rows) <= 1 and not c_rows
               and (b is None or b[14:17] == "   ")
               and (auth is None or (bool(auth.code.strip(" 0")) and z[103:230] == " " * 127
                                      and set(auth.occurrences) <= {"00"})))
    return SantanderAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        payer, ours, scheduled, amount, effective, paid, codes, b[17] if b else None, b[18:32] if b else None,
        b[14:] if b else None, auth, settled, c[127:147].rstrip(" ") if c else None, c[14:] if c else None,
        tuple(detail[14:] for detail in b_rows), retentions,
        tuple(detail[14:] for detail in c_rows) if service == "20" else (), judicial, row[224:226],
        b[231] if b is not None and form == "03" else None,
        information_2="" if is_judicial else row[177:217].rstrip(" "),
        raw_segment_a=row,
        ted_purpose=row[219:224] if service in ("20", "23") and form in ("03", "45") else None,
        beneficiary_notice=row[229] if service == "20" else None,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None, identity: str,
                 require_identification: bool = False):
    header, trailer = rows[0], rows[-1]
    service, form = header[9:11], header[11:13]
    valid_route = ((service == "20" and form in ("01", "03", "05", "10", "20", "45")) or (service == "23" and form == "03"))
    if (len(rows) < 3 or header[7:9] != "1C" or not valid_route or header[13:16] != "031"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander C/20 ou C/23 de pagamentos em conta, versão 031.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    production = (production and header[18:32].isdigit() and _origin(header) and header[17:52] == identity and set(head_codes + tail_codes) <= {"00"}
                  and trailer[41:59] == "0" * 18 and trailer[65:230] == " " * 165)
    if service == "23":
        segments, repeatable = "ABCZ", ("B",)
    elif form in ("01", "03"):
        segments, repeatable = "ABCZ", ("B", "C")
    else:
        segments, repeatable = "ABZ", ("B",)
    payments = tuple(_payment(group, service, form, production, generated_on)
                     for group in _physical_groups(number, rows[1:-1], segments, repeatable=repeatable))
    if require_identification:
        payments = tuple(replace(p, is_settled=False) if p.beneficiary_document_type not in ("1", "2") else p
                         for p in payments)
    amounts = [payment.scheduled_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SantanderAccountReturnBatch(number, form, header[18:32], header[32:52], header[52:72], trailer[59:65],
                                        head_codes, tail_codes, total, payments, service)


def _read_santander_file(content: bytes, production: bool):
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
    confirmed = (production and header[18:32].isdigit() and _origin(header)
                 and set(codes) <= {"00"} and rows[-1][29:] == " " * 211)
    return rows, version, int(sequence), generated_on, codes, confirmed


def parse_santander_account_return(content: bytes, *, production: bool = False,
                                   require_identification: bool = False) -> SantanderAccountReturn:
    """Lê lotes Santander; opcionalmente exige identificação no segmento B para baixa."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    rows, version, sequence, generated_on, codes, confirmed = _read_santander_file(content, production)
    batches = _read_lots(rows, partial(_parse_batch, generated_on=generated_on, identity=rows[0][17:52],
                                      require_identification=require_identification), confirmed,
                         "Esperado ao menos um lote de pagamentos em conta Santander.")
    if confirmed:
        batches = _check_bank_numbers(batches)
    return SantanderAccountReturn(version, sequence, generated_on, codes, batches)
