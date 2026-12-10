"""Leitura de registros físicos e contagens de lotes em retornos CNAB 240."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from itertools import groupby
from typing import TypeVar


_Batch = TypeVar("_Batch")


def _read_rows(content: bytes, bank: bytes, name: str) -> list[str]:
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    lines = content.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    rows = []
    for line_number, raw in enumerate(lines, 1):
        line = raw.removesuffix(b"\r")
        if len(line) != 240 or not line.startswith(bank) or b"\r" in line:
            raise ValueError(f"Linha {line_number}: esperado registro {name} de 240 bytes.")
        rows.append(line.decode("latin-1"))
    return rows


def _read_lots(rows: list[str], parse_batch: Callable[[int, list[str], bool], _Batch], processing: bool,
               empty_message: str) -> tuple[_Batch, ...]:
    batches = []
    for number, (batch, records) in enumerate(groupby(rows[1:-1], key=lambda row: row[3:7]), 1):
        if batch != f"{number:04d}":
            raise ValueError(f"Esperado lote {number:04d}, encontrado {batch!r}.")
        batches.append(parse_batch(number, list(records), processing))
    if not batches:
        raise ValueError(empty_message)
    if rows[-1][17:29] != f"{len(batches):06d}{len(rows):06d}":
        raise ValueError("Quantidade de lotes ou registros divergente no trailer de arquivo.")
    return tuple(batches)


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


def _read_amount(cents: str) -> Decimal | None:
    return Decimal(f"{cents[:-2]}.{cents[-2:]}") if cents.isascii() and cents.isdigit() else None
