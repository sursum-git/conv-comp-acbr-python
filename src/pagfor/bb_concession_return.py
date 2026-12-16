"""Leitura do retorno CNAB 240 do BB para arrecadação em grupos O/W*/Z."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._bb_return import _read_batches
from ._cnab240_fgts import FGTSW1ReturnComplement, _read_fgts_w1_return
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date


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
    raw_w_complements: tuple[str, ...] = ()
    fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()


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


def _fgts_w1_complements(raw_w_complements: tuple[str, ...]) -> tuple[FGTSW1ReturnComplement, ...]:
    """Projeta somente W1 válidos, sem descartar o complemento bruto do retorno."""
    complements = []
    for raw in raw_w_complements:
        try:
            complement = _read_fgts_w1_return(raw)
        except ValueError:
            continue
        if complement is not None:
            complements.append(complement)
    return tuple(complements)


def _payment(row: str, sequence: int, may_settle: bool, codes: tuple[str, ...],
             raw_w_complements: tuple[str, ...] = ()) -> BBConcessionReturnPayment:
    movement = row[14:17]
    amount = _read_amount(row[107:122])
    payment_date = _read_date(row[99:107])
    settled = (may_settle and not raw_w_complements and movement == "000" and bool(codes) and set(codes) <= _CONFIRMED
               and payment_date is not None and amount is not None and amount > 0)
    fgts_w1_complements = _fgts_w1_complements(raw_w_complements)
    return BBConcessionReturnPayment(
        sequence=sequence, movement=movement, barcode=row[17:61].rstrip(" "),
        concessionaire_name=row[61:91].rstrip(" "), due_date=_read_date(row[91:99]),
        payment_date=payment_date, payment_amount=amount,
        payer_reference=row[122:142].rstrip(" "), our_number=row[142:162].rstrip(" "),
        occurrences=codes, is_settled=settled, raw_w_complements=raw_w_complements,
        fgts_w1_complements=fgts_w1_complements,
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
    for group in _physical_groups(number, records[1:-1], "OWZ", repeatable=("W",)):
        row, *complements = group
        codes = _occurrences(row)
        w_complements = tuple(detail for detail in complements if detail[13] == "W")
        item = _payment(row, int(row[8:13]), may_settle, codes, w_complements)
        z = next((detail for detail in complements if detail[13] == "Z"), None)
        if z is not None:
            z_codes = _occurrences(z)
            authentication = BBReturnAuthentication(z[14:78].rstrip(" "), z[78:103].rstrip(" "), z_codes)
            item = replace(item, authentication=authentication,
                           is_settled=item.is_settled and set(z_codes) <= _CONFIRMED)
        payments.append(item)
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento no segmento O.")
    return BBConcessionReturnBatch(number, header_codes, trailer_codes, tuple(payments))


def parse_bb_concession_return(content: bytes) -> BBConcessionReturn:
    """Lê um arquivo completo de lotes O/W*/Z. Levanta ValueError se a estrutura for inválida."""
    kind, batches = _read_batches(content, _parse_batch, allow_j_marker=True,
                                  empty_message="Esperado ao menos um lote de arrecadação.")
    return BBConcessionReturn(kind, batches)
