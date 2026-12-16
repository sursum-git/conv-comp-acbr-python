"""Leitura O/W/5/Z herdada do leitor CNAB-240 base do ACBr, para conferência."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturnBatch
from ._cnab240_return import (
    _occurrences,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_lots,
    _read_rows,
)
from ._concession_return import ConcessionReturnFields, read_concession_return_fields


@dataclass(frozen=True, slots=True)
class AcbrConcessionReturnComplement:
    """Complemento físico de O, preservado sem semântica específica de banco."""

    sequence: int
    kind: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrConcessionReturnAuthentication:
    sequence: int
    code: str
    reference: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrConcessionReturnPayment:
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
    raw_o: str
    raw_occurrences: str
    complements: tuple[AcbrConcessionReturnComplement, ...]
    authentications: tuple[AcbrConcessionReturnAuthentication, ...]
    is_settled: bool


@dataclass(frozen=True, slots=True)
class AcbrConcessionReturnBatch(AccountReturnBatch):
    service: str
    payments: tuple[AcbrConcessionReturnPayment, ...]
    raw_header_occurrences: str
    raw_trailer_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrConcessionReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    raw_header_occurrences: str
    trailer_occurrences: tuple[str, ...]
    raw_trailer_occurrences: str
    batches: tuple[AcbrConcessionReturnBatch, ...]


@dataclass(frozen=True, slots=True)
class _Profile:
    bank_code: str
    bank_name: str
    file_version: str
    service: str
    form: str
    batch_version: str
    read_o: Callable[[str], ConcessionReturnFields]


def _read_hsbc_o(row: str) -> ConcessionReturnFields:
    """Lê o O HSBC, que reserva 19 posições para Nosso Número e uma para `N`."""
    return ConcessionReturnFields(
        int(row[8:13]), row[14:17], row[17:61], row[61:91].rstrip(" "),
        _read_date(row[91:99]), _read_date(row[99:107]), _read_amount(row[107:122]),
        row[122:142].rstrip(" "), row[142:161].rstrip(" "), row[161:230],
        _occurrences(row), row[230:],
    )


_CECRED = _Profile("085", "CECRED/Ailos", "088", "22", "11", "045", read_concession_return_fields)
_CRESOL = _Profile("133", "Cresol", "087", "22", "11", "012", read_concession_return_fields)
_HSBC = _Profile("269", "HSBC legado", "020", "20", "13", "020", _read_hsbc_o)
_SAFRA = _Profile("422", "Safra", "103", "22", "11", "000", read_concession_return_fields)
_UNICRED = _Profile("136", "Unicred Cooperativa", "103", "20", "11", "042", read_concession_return_fields)
_COMPLEMENTS = frozenset(("W", "5", "Z"))


def _groups(number: int, details: list[str]):
    """Agrupa O e complementos na ordem física aceita pelo leitor-base do ACBr."""
    group: list[str] = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        kind = row[13]
        if kind == "O":
            if group:
                yield group
            group = [row]
        elif group and kind in _COMPLEMENTS:
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {kind!r} sem O principal ou não suportado.")
    if group:
        yield group


def _authentication(row: str) -> AcbrConcessionReturnAuthentication:
    return AcbrConcessionReturnAuthentication(
        int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "), row[103:230],
        _occurrences(row), row[230:],
    )


def _payment(group: list[str], profile: _Profile) -> AcbrConcessionReturnPayment:
    row, *detail_rows = group
    fields = profile.read_o(row)
    complements = tuple(
        AcbrConcessionReturnComplement(
            int(detail[8:13]), detail[13], detail[14:230], _occurrences(detail), detail[230:],
        )
        for detail in detail_rows
    )
    authentications = tuple(_authentication(detail) for detail in detail_rows if detail[13] == "Z")
    return AcbrConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, row[17:230], fields.raw_occurrences, complements, authentications, False,
    )


def _batch(number: int, rows: list[str], _processing: bool, *, profile: _Profile) -> AcbrConcessionReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (
        len(rows) < 3
        or header[7:13] != f"1C{profile.service}{profile.form}"
        or header[13:16] != profile.batch_version
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(
            f"Lote {number}: esperado retorno {profile.bank_name} C/{profile.service}/{profile.form}, "
            f"versão {profile.batch_version}."
        )
    payments = tuple(_payment(group, profile) for group in _groups(number, rows[1:-1]))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento O de arrecadação.")
    return AcbrConcessionReturnBatch(
        number, profile.form, profile.batch_version, header[18:32], header[32:52], header[52:72],
        _occurrences(header), _occurrences(trailer), _read_amount(trailer[23:41]), profile.service, payments,
        header[230:], trailer[230:],
    )


def _parse(content: bytes, profile: _Profile) -> AcbrConcessionReturn:
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, profile.bank_code.encode(), profile.bank_name)
    if len(rows) < 2:
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (
        header[:8] != f"{profile.bank_code}00000"
        or trailer[:8] != f"{profile.bank_code}99999"
        or header[142] != "2"
        or header[163:166] != profile.file_version
        or not _positive_digits(sequence)
    ):
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    batches = _read_lots(
        rows, partial(_batch, profile=profile), False,
        f"Esperado ao menos um lote de arrecadação {profile.bank_name}.",
    )
    return AcbrConcessionReturn(
        profile.bank_code, profile.file_version, int(sequence), _read_date(header[143:151]),
        _occurrences(header), header[230:], _occurrences(trailer), trailer[230:], batches,
    )


def parse_cecred_concession_return(content: bytes) -> AcbrConcessionReturn:
    """Lê O/W/5/Z CECRED/Ailos 088/045 apenas para conferência."""
    return _parse(content, _CECRED)


def parse_cresol_concession_return(content: bytes) -> AcbrConcessionReturn:
    """Lê O/W/5/Z Cresol 087/012 apenas para conferência."""
    return _parse(content, _CRESOL)


def parse_hsbc_concession_return(content: bytes) -> AcbrConcessionReturn:
    """Lê O/W/5/Z HSBC legado 020 apenas para conferência."""
    return _parse(content, _HSBC)


def parse_safra_concession_return(content: bytes) -> AcbrConcessionReturn:
    """Lê O/W/5/Z Safra 103/000 apenas para conferência."""
    return _parse(content, _SAFRA)


def parse_unicred_concession_return(content: bytes) -> AcbrConcessionReturn:
    """Lê O/W/5/Z Unicred Cooperativa 103/042 apenas para conferência."""
    return _parse(content, _UNICRED)
