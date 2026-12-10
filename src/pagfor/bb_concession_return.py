"""Leitura do retorno CNAB 240 do BB para arrecadação com O e Z opcional."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._bb_return import _read_batches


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


_CONFIRMED = {"00", "03"}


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
    kind, batches = _read_batches(content, _parse_batch, allow_j_marker=True,
                                  empty_message="Esperado ao menos um lote de arrecadação.")
    return BBConcessionReturn(kind, batches)
