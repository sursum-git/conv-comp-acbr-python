"""Leitura estrutural de retorno Santander OCT, sem baixa automática."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._account_return import AccountReturn, AccountReturnBatch, read_authentication
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date, _read_lots
from .santander_account_return import SantanderReturnAuthentication, _read_santander_file


@dataclass(frozen=True, slots=True)
class SantanderOctReturnPayment:
    sequence: int
    movement: str
    oct_code: str
    sender_description: str
    purpose_description: str
    payment_amount: Decimal | None
    payment_date: date | None
    payer_reference: str
    our_number: str
    collection_agreement: str
    occurrences: tuple[str, ...]
    authentication: SantanderReturnAuthentication | None
    raw_oct: str
    is_settled: bool = False


@dataclass(frozen=True, slots=True)
class SantanderOctReturnBatch(AccountReturnBatch):
    payments: tuple[SantanderOctReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SantanderOctReturn(AccountReturn):
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderOctReturnBatch, ...]


def _batch(number: int, rows: list[str], _confirmed: bool):
    head, tail = rows[0], rows[-1]
    if (len(rows) < 3 or head[7:9] != "1C" or head[11:16] != "35030"
            or head[9:11] not in ("10", "20", "22", "50", "60", "70", "75", "80", "90", "98")
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander OCT, forma 35 e versão 030.")
    payments = []
    for group in _physical_groups(number, rows[1:-1], "IZ"):
        row, *rest = group
        auth = read_authentication(rest[0], SantanderReturnAuthentication) if rest else None
        payments.append(SantanderOctReturnPayment(
            int(row[8:13]), row[14:17], row[17:32], row[32:72].rstrip(" "), row[72:112].rstrip(" "),
            _read_amount(row[112:127]), _read_date(row[127:135]), row[135:155].rstrip(" "),
            row[155:175].rstrip(" "), row[175:184], _occurrences(row), auth, row[14:],
        ))
    return SantanderOctReturnBatch(number, "35", "030", head[18:32], head[32:52], head[52:72],
                                   _occurrences(head), _occurrences(tail), _read_amount(tail[23:41]), tuple(payments))


def parse_santander_oct_return(content: bytes, *, production: bool = False) -> SantanderOctReturn:
    """Lê I/Z OCT; production não habilita baixa automática."""
    rows, version, sequence, generated, codes, confirmed = _read_santander_file(content, production)
    batches = _read_lots(rows, _batch, confirmed, "Esperado ao menos um lote OCT Santander.")
    return SantanderOctReturn(version, sequence, generated, codes, batches)
