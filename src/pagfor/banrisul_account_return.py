"""Retorno BanriPag de fornecedores em conta. Arquivo e lote 107."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._acbr_account_return import AcbrAccountReturnBeneficiary, AcbrAccountReturnRetention, _read_conventional_b, _retention
from ._cnab240_return import (
    _check_bank_numbers, _check_duplicate_keys, _document, _occurrences, _physical_groups, _positive_digits, _read_amount,
    _read_date, _read_lots, _read_rows,
)


@dataclass(frozen=True, slots=True)
class BanrisulReturnAuthentication:
    sequence: int
    tracking_index: str
    authentication_1: str
    authentication_2: str
    occurrences: tuple[str, ...]
    raw_record: str = field(default="", kw_only=True, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class BanrisulReturnReplacementAccount:
    """Segmento C: conta substituta ou conta de pagamento da instituição."""

    sequence: int
    branch: str
    branch_digit: str
    account: str
    payment_account: str
    raw_complement: str


@dataclass(frozen=True, slots=True)
class BanrisulAccountReturnPayment:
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
    additional_information: str
    doc_purpose: str
    ted_purpose: str
    complementary_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None
    pix_initiation: str | None
    pix_txid: str | None
    pix_rejection: str | None
    pix_key: str | None
    ispb: str | None
    replacement_account: BanrisulReturnReplacementAccount | None
    authentication: BanrisulReturnAuthentication | None
    is_settled: bool
    pix_account_type: str | None = field(default=None, kw_only=True)
    retentions: tuple[AcbrAccountReturnRetention, ...] = field(default=(), kw_only=True)
    raw_c_complements: tuple[str, ...] = field(default=(), kw_only=True)
    raw_information: str = field(default="", kw_only=True)
    beneficiary: AcbrAccountReturnBeneficiary | None = field(default=None, kw_only=True)
    beneficiary_notice: str = field(default="", kw_only=True)


@dataclass(frozen=True, slots=True)
class BanrisulAccountReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[BanrisulAccountReturnPayment, ...]
    service: str = field(default="20", kw_only=True)


@dataclass(frozen=True, slots=True)
class BanrisulAccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    bank_message: str
    header_occurrences: tuple[str, ...]
    batches: tuple[BanrisulAccountReturnBatch, ...]


def _identifier(value: str) -> bool:
    return bool(value.strip(" 0")) and not value.startswith(" ") and value.isascii() and value.isprintable()


def _internal_account(fields: str) -> bool:
    return (fields[0] == "0" and _positive_digits(fields[:5]) and fields[5] in "0 "
            and fields[6:9] == "000" and _positive_digits(fields[6:18])
            and fields[18] in "0123456789" and fields[19] in "0 ")


def _origin(row: str) -> bool:
    return (row[18:32].isascii() and row[18:32].isdigit() and _document(row[17], row[18:32])
            and _positive_digits(row[32:38]) and row[38:52] == " " * 14
            and row[57] == "0" and _internal_account(row[52:72]) and _identifier(row[72:102]))


def _beneficiary(b: str, amount: Decimal) -> bool:
    due = b[127:135]
    nominal = b[135:150]
    return (b[14:17] == "   " and b[18:32].isascii() and b[18:32].isdigit() and _document(b[17], b[18:32])
            and (due in ("0" * 8, " " * 8) or _read_date(due) is not None)
            and (nominal in ("0" * 15, " " * 15) or _read_amount(nominal) == amount)
            and not b[150:210].strip(" 0") and not b[225:240].strip(" 0"))


def _authenticated(z: str, ours: str, effective: date, paid: Decimal) -> bool:
    first, second = z[55:73], z[78:93]
    return (_identifier(z[14:54]) and z[54] == " " and first.isascii() and first.isdigit()
            and first[8:14] == ours[-6:] and first[14:] == effective.strftime("%d%m")
            and z[73:78] == " " * 5 and second[:4] == f"{effective.year:04d}" and _read_amount(second[4:]) == paid
            and z[93:230] == " " * 137 and set(_occurrences(z)) <= {"00"})


def _authentication_key(payment: BanrisulAccountReturnPayment) -> tuple[str, str, str] | None:
    auth = payment.authentication
    if auth:
        return auth.tracking_index, auth.authentication_1, auth.authentication_2
    return None


def _read_authentication(z: str):
    return BanrisulReturnAuthentication(int(z[8:13]), z[14:54].rstrip(" "), z[55:73], z[78:93], _occurrences(z),
                                       raw_record=z)


def _payment(group: list[str], form: str, confirmed: bool, generated: date | None, *, retention_compatible: bool):
    row = group[0]
    complements = {line[13]: line for line in group[1:]}
    b, z = (complements.get(segment) for segment in "BZ")
    c_rows = tuple(line for line in group[1:] if line[13] == "C")
    c = c_rows[0] if c_rows else None
    pix = b if form == "45" else None
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    payer, ours = row[73:93].rstrip(" "), row[134:154].rstrip(" ")
    codes = _occurrences(row)
    settled = (confirmed and form == "01" and row[14:23] == "000000041" and set(codes) == {"00"}
               and _internal_account(row[23:43]) and _identifier(row[43:73]) and _identifier(payer) and _identifier(ours)
               and row[101:119] == "BRL" + "0" * 15 and row[177:230] == " " * 52 + "0"
               and scheduled is not None and effective is not None and generated is not None
               and scheduled <= effective <= generated and amount is not None and paid == amount and amount > 0
               and c is None and (b is None or _beneficiary(b, amount))
               and (z is None or _authenticated(z, ours, effective, paid)))
    return BanrisulAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        payer, ours, scheduled, amount, effective, paid, row[177:217].rstrip(" "), row[217:219], row[219:224],
        row[224:226], codes, b[17] if b else None, b[18:32] if b else None,
        b[14:] if b else None, pix[14:17].strip() if pix else None, pix[32:67].rstrip(" ") if pix else None,
        pix[123:127].rstrip(" ") if pix else None, pix[127:226].rstrip(" ") if pix else None, b[232:240] if b else None,
        BanrisulReturnReplacementAccount(int(c[8:13]), c[92:97], c[97], c[98:111], c[127:147].rstrip(" "), c[14:]) if c else None,
        _read_authentication(z) if z else None,
        settled, raw_information=row[177:217],
        pix_account_type=pix[67:123].rstrip(" ") if pix and pix[14:16] == "05" else None,
        retentions=tuple(_retention(item) for item in c_rows) if retention_compatible else (),
        raw_c_complements=tuple(item[14:] for item in c_rows) if retention_compatible else (),
        beneficiary=_read_conventional_b(b, b_has_occurrences=False)
        if b is not None and form != "45" and b[14:17] == "   " else None,
        beneficiary_notice=row[229],
    )


def _batch_controls(header, trailer, origin, head_codes, tail_codes):
    return (header[17:72] == origin[17:72] and _origin(header) and set(head_codes + tail_codes) <= {"00"}
            and header[16] == " " and header[102:142] == " " * 40 and header[222:224] in ("  ", "VA", "VD")
            and header[224:230] == " " * 6 and trailer[8:17] == " " * 9 and trailer[41:230] == "0" * 24 + " " * 165)


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None,
           payroll: bool = False):
    header, trailer = rows[0], rows[-1]
    service, form = header[9:11], header[11:13]
    supported = ((payroll and service == "30" and form == "01") or
                 (not payroll and ((service == "20" and form in ("01", "03", "05", "10", "41", "43", "45"))
                                   or (service == "23" and form in ("03", "45")))))
    if (len(rows) < 3 or header[7:9] != "1C" or not supported
            or header[13:16] != "107" or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno BanriPag C/20 ou C/23/03|45 de pagamentos em conta, versão 107.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    confirmed = service == "20" and confirmed and _batch_controls(header, trailer, origin, head_codes, tail_codes)
    retention_compatible = service == "20" and form in ("01", "03", "05", "41", "43") and not payroll
    groups = _physical_groups(number, rows[1:-1], "ABCZ", repeatable=("C",) if retention_compatible else ())
    payments = tuple(_payment(group, form, confirmed, generated, retention_compatible=retention_compatible)
                     for group in groups)
    amounts = [payment.scheduled_amount for payment in payments]
    if None in amounts or sum(amounts) != total:
        payments = tuple(replace(item, is_settled=False) for item in payments)
    return BanrisulAccountReturnBatch(number, form, header[18:32], header[32:38], header[52:72],
                                     head_codes, tail_codes, total, payments, service=service)


def _read_banripag_return(content: bytes, production: bool, payment_file: bool, read_batch):
    if type(production) is not bool or type(payment_file) is not bool:
        raise TypeError("Informe production e payment_file como booleanos.")
    if isinstance(content, bytes) and content.endswith(b"\n\x1a"):
        content = content[:-1]
    rows = _read_rows(content, b"041", "Banrisul")
    if len(rows) < 2 or rows[0][:8] != "04100000" or rows[-1][:8] != "04199999" or rows[0][142] != "2":
        raise ValueError("Esperado arquivo retorno BanriPag com cabeçalho e trailer.")
    header = rows[0]
    version, sequence = header[163:166], header[157:163]
    if version != "107" or not _positive_digits(sequence):
        raise ValueError("Esperado retorno BanriPag versão 107 com sequencial válido.")
    generated = _read_date(header[143:151])
    message, codes = header[171:180].rstrip(" "), _occurrences(header, start=181)
    confirmed = (production and payment_file and not message and set(codes) <= {"00"} and _origin(header)
                 and header[8:17] == " " * 9 and header[102:142] == "BANRISUL".ljust(40)
                 and header[166:171] in ("01600", "06250") and header[180] == " " and header[211:240] == " " * 29
                 and rows[-1][8:17] == " " * 9 and rows[-1][29:] == "0" * 6 + " " * 205)
    batches = _read_lots(rows, partial(read_batch, origin=header, generated=generated), confirmed,
                         "Esperado ao menos um lote de fornecedores BanriPag.")
    return version, int(sequence), generated, message, codes, confirmed, batches


def parse_banrisul_account_return(content: bytes, *, production: bool = False, payment_file: bool = False) -> BanrisulAccountReturn:
    """Lê A/B/C/Z dos serviços 20 e 23; este último fica sempre para conferência."""
    version, sequence, generated, message, codes, confirmed, batches = _read_banripag_return(
        content, production, payment_file, _batch,
    )
    if confirmed:
        batches = _check_duplicate_keys(_check_bank_numbers(batches), _authentication_key)
    return BanrisulAccountReturn(version, sequence, generated, message, codes, batches)


def parse_banrisul_payroll_return(content: bytes) -> BanrisulAccountReturn:
    """Lê folha Banrisul exclusivamente para conferência, sem baixa automática."""
    version, sequence, generated, message, codes, _confirmed, batches = _read_banripag_return(
        content, False, False, partial(_batch, payroll=True),
    )
    return BanrisulAccountReturn(version, sequence, generated, message, codes, batches)
