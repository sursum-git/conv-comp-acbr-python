"""Retorno estrutural Pix por arquivo Ailos, sem baixa automática."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class CecredPixReturnPayment:
    sequence: int
    payer_reference: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    effective_date: date | None
    effective_amount: Decimal | None
    occurrences: tuple[str, ...]
    initiation: str
    beneficiary_document_type: str
    beneficiary_document: str
    txid: str
    information_12: str
    raw_a: str
    raw_b: str
    authentication: str | None
    authentication_protocol: str | None
    raw_z: str | None
    z_occurrences: tuple[str, ...]
    is_settled: bool = False


@dataclass(frozen=True, slots=True)
class CecredPixReturnBatch:
    number: int
    total: Decimal | None
    payments: tuple[CecredPixReturnPayment, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class CecredPixReturn:
    file_sequence: int
    generated_on: date | None
    batches: tuple[CecredPixReturnBatch, ...]
    raw_header: str
    raw_trailer: str


def _payment(group: list[str]) -> CecredPixReturnPayment:
    if len(group) not in (2, 3) or group[1][13] != "B":
        raise ValueError("Cada transferência Pix Ailos exige A e B, com Z opcional.")
    a, b = group[:2]
    z = group[2] if len(group) == 3 else None
    return CecredPixReturnPayment(
        int(a[8:13]), a[73:93].rstrip(" "), _read_date(a[93:101]), _read_amount(a[119:134]),
        _read_date(a[154:162]), _read_amount(a[162:177]), _occurrences(a), b[14:16], b[17], b[18:32],
        b[32:67].rstrip(" "), b[127:226].rstrip(" "), a, b,
        z[14:47].rstrip(" ") if z else None, z[47:103].rstrip(" ") if z else None, z,
        _occurrences(z) if z else (),
    )


def _batch(number: int, rows: list[str], _: bool) -> CecredPixReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 4 or header[7:16] != "1C2045103" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado Pix Ailos C/20/45/103 com contagem válida.")
    payments = tuple(_payment(group) for group in _physical_groups(number, rows[1:-1], "ABZ"))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento Pix.")
    return CecredPixReturnBatch(number, _read_amount(trailer[23:41]), payments, header, trailer)


def parse_cecred_pix_return(content: bytes) -> CecredPixReturn:
    """Lê retornos de conciliação ou consolidados 046/103 para conferência."""
    rows = _read_rows(content, b"085", "Pix Ailos")
    if (len(rows) < 2 or rows[0][3:8] != "00000" or rows[-1][3:8] != "99999"
            or rows[0][142] != "2" or rows[0][163:166] != "046"
            or not rows[0][157:163].isascii() or not rows[0][157:163].isdigit()):
        raise ValueError("Esperado arquivo de retorno Pix Ailos 046 com sequência numérica.")
    batches = _read_lots(rows, _batch, False, "Esperado ao menos um lote Pix Ailos.")
    return CecredPixReturn(int(rows[0][157:163]), _read_date(rows[0][143:151]), batches, rows[0], rows[-1])
