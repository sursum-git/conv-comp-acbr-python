"""Envelope de arquivo de retorno CNAB 240 do Banco do Brasil."""

from collections.abc import Callable
from itertools import groupby
from typing import TypeVar


_Batch = TypeVar("_Batch")
_RETURN_KINDS = ("PREVIA", "PROCESSAMEN", "CONSOLIDADO", "RECUSADO", "ESPORADICO", "INTRADIA")


def _return_kind(field: str, allow_j_marker: bool) -> str:
    for kind in _RETURN_KINDS:
        plain = kind.ljust(11)
        if field == plain or (allow_j_marker and field == plain[:10] + "J"):
            return kind
    raise ValueError(f"Tipo de retorno BB desconhecido nas posições 181–191: {field!r}.")


def _read_batches(content: bytes, parse_batch: Callable[[int, list[str], bool], _Batch], *,
                  allow_j_marker: bool, empty_message: str) -> tuple[str, tuple[_Batch, ...]]:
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
    kind = _return_kind(rows[0][180:191], allow_j_marker)
    processing = kind == "PROCESSAMEN" and rows[0][50:52] == "  "
    batches = []
    for number, (batch, records) in enumerate(groupby(rows[1:-1], key=lambda row: row[3:7]), 1):
        if batch != f"{number:04d}":
            raise ValueError(f"Esperado lote {number:04d}, encontrado {batch!r}.")
        batches.append(parse_batch(number, list(records), processing))
    if not batches:
        raise ValueError(empty_message)
    if rows[-1][17:29] != f"{len(batches):06d}{len(rows):06d}":
        raise ValueError("Quantidade de lotes ou registros divergente no trailer de arquivo.")
    return kind, tuple(batches)
