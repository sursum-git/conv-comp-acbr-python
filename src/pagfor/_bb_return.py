"""Envelope de arquivo de retorno CNAB 240 do Banco do Brasil."""

from collections.abc import Callable
from typing import TypeVar

from ._cnab240_return import _read_lots, _read_rows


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
    rows = _read_rows(content, b"001", "BB")
    if len(rows) < 2 or rows[0][:8] != "00100000" or rows[0][142] != "2" or rows[-1][:8] != "00199999":
        raise ValueError("Esperados cabeçalho de retorno do BB e trailer de arquivo.")
    kind = _return_kind(rows[0][180:191], allow_j_marker)
    processing = kind == "PROCESSAMEN" and rows[0][50:52] == "  "
    return kind, _read_lots(rows, parse_batch, processing, empty_message)
