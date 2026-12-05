import re
from collections.abc import Iterable
from dataclasses import dataclass, replace

from .diagnostics import Diagnostic
from .formatting import FieldValue, FormattingError, format_field


@dataclass(frozen=True, slots=True)
class Record:
    code: str
    fields: tuple[FieldValue, ...] = ()


def serialize_record(code: str, fields: Iterable[FieldValue]) -> str:
    if not re.fullmatch(r"[A-Z0-9]{4}", code):
        raise FormattingError(
            Diagnostic("INVALID_RECORD_CODE", "Código de registro EFD inválido.", record=code)
        )

    parts = ["", code]
    for position, value in enumerate(fields, start=2):
        try:
            parts.append(format_field(value))
        except FormattingError as exc:
            raise FormattingError(
                replace(exc.diagnostic, field=f"{position:02d}", record=code)
            ) from exc
    parts.append("")
    return "|".join(parts)


def serialize_bytes(records: Iterable[Record]) -> bytes:
    return b"".join(
        f"{serialize_record(record.code, record.fields)}\r\n".encode("iso-8859-1")
        for record in records
    )
