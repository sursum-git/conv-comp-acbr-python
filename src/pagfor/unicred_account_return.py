"""Leitura de retorno Unicred de pagamentos em conta, para conferência."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._acbr_account_return import AcbrAccountReturnBeneficiary, AcbrAccountReturnRetention
from ._account_return import AccountReturnBatch
from ._cnab240_return import (
    _occurrences,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_lots,
    _read_rows,
)


_BANK_CODE = "136"
_BANK_NAME = "Unicred Cooperativa"
_FILE_VERSION = "103"
_BATCH_VERSION = "042"
_FORMS = frozenset(("01", "03", "41", "45"))
_COMPLEMENTS = frozenset(("B", "C", "D", "E", "F", "Z"))


@dataclass(frozen=True, slots=True)
class UnicredAccountReturnRawComplement:
    """Complemento A físico que o leitor Unicred do ACBr não interpreta."""

    sequence: int
    kind: str
    raw_fields: str
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class UnicredAccountReturnPixBeneficiary:
    """Campos que o leitor Unicred do ACBr expõe no B identificado como Pix."""

    sequence: int
    pix_key_type: str
    registration_type: str
    registration_number: str
    message: str
    government_unit: str
    ispb: str
    raw_fields: str


@dataclass(frozen=True, slots=True)
class UnicredAccountReturnPayment:
    sequence: int
    movement: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    beneficiary_name_extension: str
    payer_reference: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    our_number: str
    effective_date: date | None
    effective_amount: Decimal | None
    additional_information: str
    document_purpose: str
    ted_purpose: str
    notice: str
    raw_currency: str
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_a: str
    raw_occurrences: str
    raw_complements: tuple[UnicredAccountReturnRawComplement, ...]
    beneficiaries: tuple[AcbrAccountReturnBeneficiary, ...]
    pix_beneficiaries: tuple[UnicredAccountReturnPixBeneficiary, ...]
    retentions: tuple[AcbrAccountReturnRetention, ...]
    is_settled: bool


@dataclass(frozen=True, slots=True)
class UnicredAccountReturnBatch(AccountReturnBatch):
    payments: tuple[UnicredAccountReturnPayment, ...]
    raw_header_occurrences: str
    raw_trailer_occurrences: str


@dataclass(frozen=True, slots=True)
class UnicredAccountReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    raw_header_occurrences: str
    trailer_occurrences: tuple[str, ...]
    raw_trailer_occurrences: str
    batches: tuple[UnicredAccountReturnBatch, ...]


def _groups(number: int, details: list[str]):
    """Agrupa A e os complementos fisicamente aceitos pelo leitor Unicred."""
    group: list[str] = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        kind = row[13]
        if kind == "A":
            if group:
                yield group
            group = [row]
        elif group and kind in _COMPLEMENTS:
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {kind!r} sem A principal ou não suportado.")
    if group:
        yield group


def _beneficiary(row: str) -> AcbrAccountReturnBeneficiary:
    return AcbrAccountReturnBeneficiary(
        int(row[8:13]), row[17], row[18:32].rstrip(" "), row[32:62].rstrip(" "),
        row[62:67].rstrip(" "), row[67:82].rstrip(" "), row[82:97].rstrip(" "),
        row[97:117].rstrip(" "), row[117:125], row[125:127].rstrip(" "), _read_date(row[127:135]),
        _read_amount(row[135:150]), _read_amount(row[150:165]), _read_amount(row[165:180]),
        _read_amount(row[180:195]), _read_amount(row[195:210]), row[210:225].rstrip(" "),
        row[14:230], _occurrences(row), row[230:],
    )


def _pix_beneficiary(row: str) -> UnicredAccountReturnPixBeneficiary:
    return UnicredAccountReturnPixBeneficiary(
        int(row[8:13]), row[14:16].rstrip(" "), row[17], row[18:32].rstrip(" "),
        row[127:226].rstrip(" "), row[226:232].rstrip(" "), row[232:240].rstrip(" "), row[14:240],
    )


def _retention(row: str) -> AcbrAccountReturnRetention:
    return AcbrAccountReturnRetention(
        int(row[8:13]), _read_amount(row[17:32]), _read_amount(row[32:47]), _read_amount(row[47:62]),
        _read_amount(row[62:77]), _read_amount(row[77:92]), row[92:97], row[97], row[98:110], row[110],
        row[111], _read_amount(row[112:127]), row[14:230], _occurrences(row), row[230:],
    )


def _raw_complement(row: str) -> UnicredAccountReturnRawComplement:
    return UnicredAccountReturnRawComplement(int(row[8:13]), row[13], row[14:230], row[230:])


def _payment(group: list[str]) -> UnicredAccountReturnPayment:
    row, *details = group
    conventional_b = tuple(_beneficiary(detail) for detail in details if detail[13] == "B" and not detail[14:16].strip())
    pix_b = tuple(_pix_beneficiary(detail) for detail in details if detail[13] == "B" and detail[14:16].strip())
    retentions = tuple(_retention(detail) for detail in details if detail[13] == "C")
    raw_complements = tuple(_raw_complement(detail) for detail in details if detail[13] in {"D", "E", "F", "Z"})
    return UnicredAccountReturnPayment(
        int(row[8:13]), row[14:17], row[17:20], row[20:23], row[23:43], row[43:63].rstrip(" "),
        row[63:73].rstrip(" "), row[73:93].rstrip(" "), _read_date(row[93:101]), _read_amount(row[119:134]),
        row[134:154].rstrip(" "), _read_date(row[154:162]), _read_amount(row[162:177]),
        row[177:217].rstrip(" "), row[217:219], row[219:224], row[229], row[101:119], row[224:229],
        _occurrences(row), row[17:230], row[230:], raw_complements, conventional_b, pix_b, retentions, False,
    )


def _batch(number: int, rows: list[str], _processing: bool) -> UnicredAccountReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (
        len(rows) < 3
        or header[7:11] != "1C20"
        or form not in _FORMS
        or header[13:16] != _BATCH_VERSION
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError("Lote %s: esperado retorno Unicred C/20 de pagamentos em conta compatível." % number)
    payments = tuple(_payment(group) for group in _groups(number, rows[1:-1]))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento A de pagamento em conta.")
    return UnicredAccountReturnBatch(
        number, form, _BATCH_VERSION, header[18:32], header[32:52], header[52:72],
        _occurrences(header), _occurrences(trailer), _read_amount(trailer[23:41]), payments,
        header[230:], trailer[230:],
    )


def parse_unicred_account_return(content: bytes) -> UnicredAccountReturn:
    """Lê A/B/C Unicred 136/103/042 apenas para conferência, sem baixa automática."""
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    if isinstance(content, bytes) and b"\x1a" in content:
        raise ValueError("Ctrl-Z é aceito somente no final do retorno Unicred.")
    rows = _read_rows(content, _BANK_CODE.encode(), _BANK_NAME)
    if len(rows) < 2:
        raise ValueError("Esperado retorno Unicred versão 103 com cabeçalho, trailer e sequencial válidos.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (
        header[:8] != "13600000"
        or trailer[:8] != "13699999"
        or header[142] != "2"
        or header[163:166] != _FILE_VERSION
        or not _positive_digits(sequence)
    ):
        raise ValueError("Esperado retorno Unicred versão 103 com cabeçalho, trailer e sequencial válidos.")
    batches = _read_lots(rows, _batch, False, "Esperado ao menos um lote Unicred de pagamentos em conta.")
    return UnicredAccountReturn(
        _BANK_CODE, _FILE_VERSION, int(sequence), _read_date(header[143:151]),
        _occurrences(header), header[230:], _occurrences(trailer), trailer[230:], batches,
    )
