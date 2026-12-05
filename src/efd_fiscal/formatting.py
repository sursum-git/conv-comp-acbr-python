from datetime import date
from decimal import Decimal

from .diagnostics import Diagnostic


type FieldValue = str | int | Decimal | date | None


class FormattingError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def format_field(value: FieldValue) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return f"{value.day:02d}{value.month:02d}{value.year:04d}"
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise FormattingError(
                Diagnostic("INVALID_DECIMAL", "O valor decimal deve ser finito.")
            )
        return format(value, "f").replace(".", ",")
    if isinstance(value, int):
        return format(value, "d")
    if not isinstance(value, str):
        raise TypeError(f"Tipo de campo EFD não suportado: {type(value).__name__}.")

    if any(delimiter in value for delimiter in "|\r\n"):
        raise FormattingError(
            Diagnostic("INVALID_FIELD_TEXT", "O campo contém delimitador ou quebra de linha.")
        )
    try:
        value.encode("iso-8859-1")
    except UnicodeEncodeError as exc:
        raise FormattingError(
            Diagnostic("UNENCODABLE_TEXT", "O campo contém caractere fora de ISO-8859-1.")
        ) from exc
    return value
