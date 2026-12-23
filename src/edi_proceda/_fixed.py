import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

from .diagnostics import EdiDiagnostic, EdiValidationError


ENCODING = "iso-8859-1"


def _error(code: str, message: str, *, field: str, record: str) -> EdiValidationError:
    return EdiValidationError(EdiDiagnostic(code, message, field=field, record=record))


def has_control_character(value: str) -> bool:
    return any(unicodedata.category(char).startswith("C") for char in value)


def text(value: str, width: int, *, field: str, record: str) -> str:
    if not isinstance(value, str):
        raise _error("INVALID_TEXT", "O campo alfanumérico deve ser texto.", field=field, record=record)
    if has_control_character(value):
        raise _error("INVALID_TEXT", "O campo alfanumérico contém caractere de controle.", field=field, record=record)
    try:
        encoded = value.encode(ENCODING)
    except UnicodeEncodeError as exc:
        raise _error(
            "UNENCODABLE_TEXT",
            "O campo contém caractere fora de ISO-8859-1.",
            field=field,
            record=record,
        ) from exc
    if len(encoded) > width:
        raise _error("FIELD_OVERFLOW", "O campo excede a largura do leiaute.", field=field, record=record)
    return value + (" " * (width - len(encoded)))


def digits(value: str, width: int, *, field: str, record: str) -> str:
    if not isinstance(value, str):
        raise _error("INVALID_NUMERIC", "O campo numérico deve ser texto ou dígitos.", field=field, record=record)
    if not re.fullmatch(r"[0-9 .()/\-]*", value):
        raise _error("INVALID_NUMERIC", "O campo numérico contém caractere não permitido.", field=field, record=record)
    normalized = re.sub(r"\D", "", value)
    if not normalized:
        raise _error("INVALID_NUMERIC", "O campo numérico deve conter dígitos.", field=field, record=record)
    if len(normalized) > width:
        raise _error("FIELD_OVERFLOW", "O campo numérico excede a largura do leiaute.", field=field, record=record)
    return normalized.zfill(width)


def tax_id(value: str, *, field: str, record: str) -> str:
    normalized = digits(value, 14, field=field, record=record)
    if len(re.sub(r"\D", "", value)) != 14:
        raise _error("INVALID_TAX_ID", "O CNPJ deve conter 14 dígitos.", field=field, record=record)
    return normalized


def decimal(value: Decimal, width: int, scale: int, *, field: str, record: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise _error("INVALID_DECIMAL", "O campo decimal deve ser Decimal ou inteiro.", field=field, record=record)
    try:
        normalized = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise _error("INVALID_DECIMAL", "O campo decimal é inválido.", field=field, record=record) from exc
    if not normalized.is_finite() or normalized.is_signed():
        raise _error("INVALID_DECIMAL", "O campo decimal deve ser finito e sem sinal.", field=field, record=record)
    scaled = normalized * (Decimal(10) ** scale)
    if scaled != scaled.to_integral_value():
        raise _error("INVALID_DECIMAL_SCALE", "O campo decimal excede as casas do leiaute.", field=field, record=record)
    digits_value = str(int(scaled))
    if len(digits_value) > width:
        raise _error("FIELD_OVERFLOW", "O campo decimal excede a largura do leiaute.", field=field, record=record)
    return digits_value.zfill(width)


def format_date(value: date, *, short: bool, field: str, record: str) -> str:
    if not isinstance(value, date):
        raise _error("INVALID_DATE", "O campo de data deve ser date ou datetime.", field=field, record=record)
    return value.strftime("%d%m%y" if short else "%d%m%Y")


def choice(value: str, allowed: set[str], *, field: str, record: str) -> str:
    if value not in allowed:
        raise _error("INVALID_CODE", "O código informado não é aceito pelo leiaute.", field=field, record=record)
    return value


def assert_record(record: str, value: str) -> str:
    try:
        size = len(value.encode(ENCODING))
    except UnicodeEncodeError as exc:  # pragma: no cover - validated at each field
        raise AssertionError(f"Registro {record} fora da codificação.") from exc
    if size != 680:
        raise AssertionError(f"Registro {record} deveria ter 680 posições; recebeu {size}.")
    return value
