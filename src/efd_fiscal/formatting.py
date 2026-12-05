from datetime import date
from decimal import Decimal

from .diagnostics import Diagnostic


type FieldValue = str | int | Decimal | date | None


class FormattingError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def format_field(value: FieldValue) -> str:
    """Formate int e Decimal como números sem sinal e str como texto literal."""
    if value is None:
        return ""
    if isinstance(value, date):
        return f"{value.day:02d}{value.month:02d}{value.year:04d}"
    if isinstance(value, (int, Decimal)):
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise FormattingError(
                    Diagnostic("INVALID_DECIMAL", "O valor decimal deve ser finito.")
                )
            signed = value.is_signed()
            format_spec = "f"
        else:
            signed = value < 0
            format_spec = "d"
        if signed:
            raise FormattingError(
                Diagnostic("SIGNED_NUMERIC_FIELD", "O campo numérico não admite sinal.")
            )
        return format(value, format_spec).replace(".", ",")
    if not isinstance(value, str):
        raise TypeError(f"Tipo de campo EFD não suportado: {type(value).__name__}.")

    if any(char == "|" or ord(char) < 32 for char in value):
        raise FormattingError(
            Diagnostic("INVALID_FIELD_TEXT", "O campo contém delimitador ou caractere de controle.")
        )
    if value.startswith(" ") or value.endswith(" "):
        raise FormattingError(
            Diagnostic("INVALID_FIELD_TEXT", "O campo contém espaço no início ou no fim.")
        )
    try:
        value.encode("iso-8859-1")
    except UnicodeEncodeError as exc:
        raise FormattingError(
            Diagnostic("UNENCODABLE_TEXT", "O campo contém caractere fora de ISO-8859-1.")
        ) from exc
    return value
