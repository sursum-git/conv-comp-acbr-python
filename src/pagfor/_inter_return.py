"""Validação compartilhada do envelope CNAB 240 de retorno do Inter."""

from collections.abc import Callable
from datetime import date
from functools import partial
from re import fullmatch
from typing import TypeVar

from ._cnab240_return import _document, _positive_digits, _read_date, _read_lots, _read_rows


_Batch = TypeVar("_Batch")


def _identifier(field: str) -> bool:
    return bool(field.strip(" 0")) and fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ]*", field) is not None


def _account(field: str) -> bool:
    return (field[:6] == "000019" and _positive_digits(field[6:18])
            and field[18] in "0123456789" and field[19] == " ")


def read_inter_return(content: bytes, *, production: bool,
                      parse_batch: Callable[..., _Batch], empty_message: str) -> tuple[int, date | None, tuple[_Batch, ...]]:
    """Lê o envelope 077/107 e delega a validação específica de cada lote."""
    rows = _read_rows(content, b"077", "Inter")
    if (len(rows) < 2 or rows[0][3:8] != "00000" or rows[-1][3:8] != "99999"
            or rows[0][142] != "2" or rows[0][163:166] != "107" or not _positive_digits(rows[0][157:163])):
        raise ValueError("Esperado arquivo de retorno Inter 107 com número sequencial positivo.")
    header = rows[0]
    generated = _read_date(header[143:151])
    confirmed = (production is True and header[8:17] == " " * 9 and header[17] == "2"
                 and _document("2", header[18:32]) and header[32:52] == " " * 20
                 and _account(header[52:72]) and _identifier(header[72:102])
                 and header[102:142] == "BANCO INTER".ljust(40) and header[166:] == "01600" + " " * 69
                 and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", header[151:157]) is not None
                 and rows[-1][8:17] == " " * 9 and rows[-1][29:] == " " * 211)
    batches = _read_lots(rows, partial(parse_batch, origin=header[17:102], generated=generated), confirmed, empty_message)
    return int(header[157:163]), generated, batches
