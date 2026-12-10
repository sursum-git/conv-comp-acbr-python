"""Leitura do retorno CNAB 240 do BB para arrecadação com O e Z opcional."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from itertools import groupby


@dataclass(frozen=True, slots=True)
class BBReturnAuthentication:
    legal_authentication: str
    bank_protocol: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BBConcessionReturnPayment:
    sequence: int
    movement: str
    barcode: str
    concessionaire_name: str
    due_date: date | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    occurrences: tuple[str, ...]
    is_settled: bool
    authentication: BBReturnAuthentication | None = None


@dataclass(frozen=True, slots=True)
class BBConcessionReturnBatch:
    number: int
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    payments: tuple[BBConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BBConcessionReturn:
    kind: str
    batches: tuple[BBConcessionReturnBatch, ...]


_RETURN_KINDS = ("PREVIA", "PROCESSAMEN", "CONSOLIDADO", "RECUSADO", "ESPORADICO", "INTRADIA")
_CONFIRMED = {"00", "03"}


def _return_kind(field: str) -> str:
    for kind in _RETURN_KINDS:
        plain = kind.ljust(11)
        if field in (plain, plain[:10] + "J"):
            return kind
    raise ValueError(f"Tipo de retorno BB desconhecido nas posições 181–191: {field!r}.")


def _occurrences(record: str) -> tuple[str, ...]:
    fields = (record[pos:pos + 2] for pos in range(230, 240, 2))
    codes = tuple(code for code in fields if code != "  ")
    if any(not code.isascii() or not code.isalnum() for code in codes):
        raise ValueError("Ocorrência inválida nas posições 231–240.")
    return codes


def _read_date(field: str) -> date | None:
    if field.isascii() and field.isdigit():
        try:
            return date(int(field[4:]), int(field[2:4]), int(field[:2]))
        except ValueError:
            pass
    return None


def _payment(row: str, sequence: int, may_settle: bool, codes: tuple[str, ...]) -> BBConcessionReturnPayment:
    movement = row[14:17]
    cents = row[107:122]
    amount = Decimal(f"{cents[:-2]}.{cents[-2:]}") if cents.isascii() and cents.isdigit() else None
    payment_date = _read_date(row[99:107])
    settled = (may_settle and movement == "000" and bool(codes) and set(codes) <= _CONFIRMED
               and payment_date is not None and amount is not None and amount > 0)
    return BBConcessionReturnPayment(
        sequence=sequence, movement=movement, barcode=row[17:61].rstrip(" "),
        concessionaire_name=row[61:91].rstrip(" "), due_date=_read_date(row[91:99]),
        payment_date=payment_date, payment_amount=amount,
        payer_reference=row[122:142].rstrip(" "), our_number=row[142:162].rstrip(" "),
        occurrences=codes, is_settled=settled,
    )


def _parse_batch(number: int, records: list[str], processing: bool) -> BBConcessionReturnBatch:
    header, trailer = records[0], records[-1]
    if header[7:13] != "1C9811" or trailer[7] != "5":
        raise ValueError(f"Lote {number}: esperados cabeçalho C/98/11 e trailer tipo 5.")
    if trailer[17:23] != f"{len(records):06d}":
        raise ValueError(f"Lote {number}: quantidade de registros divergente no trailer.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    may_settle = processing and header[50:52] == "  " and set(header_codes + trailer_codes) <= _CONFIRMED
    payments = []
    for sequence, row in enumerate(records[1:-1], 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado detalhe com sequencial {sequence}.")
        codes = _occurrences(row)
        if row[13] == "O":
            payments.append(_payment(row, sequence, may_settle, codes))
        elif row[13] == "Z" and payments and payments[-1].authentication is None:
            previous = payments[-1]
            authentication = BBReturnAuthentication(row[14:78].rstrip(" "), row[78:103].rstrip(" "), codes)
            payments[-1] = replace(previous, authentication=authentication,
                                   is_settled=previous.is_settled and set(codes) <= _CONFIRMED)
        else:
            raise ValueError(f"Lote {number}, detalhe {sequence}: esperado O ou um Z logo após O.")
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento no segmento O.")
    return BBConcessionReturnBatch(number, header_codes, trailer_codes, tuple(payments))


def parse_bb_concession_return(content: bytes) -> BBConcessionReturn:
    """Lê um arquivo completo de lotes O/Z. Levanta ValueError se a estrutura for inválida."""
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    lines = content.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    rows = []
    for line_number, raw in enumerate(lines, 1):
        line = raw.removesuffix(b"\r")
        if len(line) != 240 or not line.startswith(b"001") or b"\r" in line:
            raise ValueError(f"Linha {line_number}: esperado registro BB de 240 bytes.")
        rows.append(line.decode("latin-1"))
    if len(rows) < 2 or rows[0][:8] != "00100000" or rows[0][142] != "2" or rows[-1][:8] != "00199999":
        raise ValueError("Esperados cabeçalho de retorno do BB e trailer de arquivo.")
    kind = _return_kind(rows[0][180:191])
    processing = kind == "PROCESSAMEN" and rows[0][50:52] == "  "
    batches = []
    for number, (batch, records) in enumerate(groupby(rows[1:-1], key=lambda row: row[3:7]), 1):
        if batch != f"{number:04d}":
            raise ValueError(f"Esperado lote {number:04d}, encontrado {batch!r}.")
        batches.append(_parse_batch(number, list(records), processing))
    if not batches:
        raise ValueError("Esperado ao menos um lote de arrecadação.")
    if rows[-1][17:29] != f"{len(batches):06d}{len(rows):06d}":
        raise ValueError("Quantidade de lotes ou registros divergente no trailer de arquivo.")
    return BBConcessionReturn(kind, tuple(batches))
