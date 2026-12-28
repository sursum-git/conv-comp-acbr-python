"""Retornos legados de arrecadação Inter e Sicredi, apenas para conferência."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial

from ._cnab240_return import _occurrences, _positive_digits, _read_amount, _read_date, _read_lots, _read_rows
from ._concession_return import read_concession_return_fields


@dataclass(frozen=True, slots=True)
class AcbrLegacyConcessionComplement:
    """Registro complementar completo, mantido sem atribuir significado bancário."""

    sequence: int
    segment: str
    raw_record: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrLegacyConcessionPayment:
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
    raw_occurrences: str
    raw_record: str
    complements: tuple[AcbrLegacyConcessionComplement, ...]
    is_settled: bool = False


@dataclass(frozen=True, slots=True)
class AcbrLegacyConcessionBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    agreement: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    total_amount_matches: bool | None
    payments: tuple[AcbrLegacyConcessionPayment, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class AcbrLegacyConcessionReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrLegacyConcessionBatch, ...]
    raw_header: str
    raw_trailer: str


def _payment(group: list[str]) -> AcbrLegacyConcessionPayment:
    row, *details = group
    fields = read_concession_return_fields(row)
    complements = tuple(AcbrLegacyConcessionComplement(
        int(detail[8:13]), detail[13], detail, _occurrences(detail), detail[230:],
    ) for detail in details)
    return AcbrLegacyConcessionPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name,
        fields.due_date, fields.payment_date, fields.payment_amount, fields.payer_reference,
        fields.our_number, fields.raw_reserved, fields.occurrences, fields.raw_occurrences,
        row, complements,
    )


def _groups(number: int, rows: list[str]):
    """O abre grupo; W, 5 e Z seguintes pertencem ao O anterior, como na base ACBr."""
    group = []
    for sequence, row in enumerate(rows, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        if row[13] == "O":
            if group:
                yield group
            group = [row]
        elif row[13] in ("W", "5", "Z") and group:
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {row[13]!r} sem O anterior ou não suportado.")
    if group:
        yield group


def _batch(number: int, rows: list[str], _processing: bool, *, name: str,
           service: str, version: str) -> AcbrLegacyConcessionBatch:
    head, tail = rows[0], rows[-1]
    if (len(rows) < 3 or head[7:16] != f"1C{service}11{version}" or tail[7] != "5"
            or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado {name} C/{service}/11/{version} e contagem válida.")
    payments = tuple(_payment(group) for group in _groups(number, rows[1:-1]))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um registro O.")
    total = _read_amount(tail[23:41])
    amounts = tuple(payment.payment_amount for payment in payments)
    matches = total == sum(amounts) if total is not None and all(v is not None for v in amounts) else None
    return AcbrLegacyConcessionBatch(
        number, "11", version, head[18:32], head[32:52], head[52:72], _occurrences(head),
        _occurrences(tail), total, matches, payments, head, tail,
    )


def _parse(content: bytes, *, bank: str, name: str, file_version: str,
           service: str, batch_version: str) -> AcbrLegacyConcessionReturn:
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, bank.encode(), name)
    if len(rows) < 2:
        raise ValueError(f"Esperado retorno {name} com cabeçalho e trailer.")
    head, tail = rows[0], rows[-1]
    if (head[:8] != f"{bank}00000" or tail[:8] != f"{bank}99999" or head[142] != "2"
            or head[163:166] != file_version or not _positive_digits(head[157:163])):
        raise ValueError(f"Esperado retorno {name} versão {file_version} com sequência válida.")
    batches = _read_lots(rows, partial(_batch, name=name, service=service, version=batch_version), False,
                         f"Esperado ao menos um lote {name} de arrecadação.")
    return AcbrLegacyConcessionReturn(
        bank, file_version, int(head[157:163]), _read_date(head[143:151]), batches, head, tail,
    )


def parse_inter_legacy_concession_return(content: bytes) -> AcbrLegacyConcessionReturn:
    """Lê O/W/5/Z Inter 103/000 para conferência, sem baixa automática."""
    return _parse(content, bank="077", name="Inter legado", file_version="103", service="20", batch_version="000")


def parse_sicredi_legacy_concession_return(content: bytes) -> AcbrLegacyConcessionReturn:
    """Lê O/W/5/Z Sicredi 082/042 para conferência, sem baixa automática."""
    return _parse(content, bank="748", name="Sicredi legado", file_version="082", service="22", batch_version="042")
