"""Conferência do código de arrecadação em reais nas guias SISPAG."""

from decimal import Decimal

from ._collection_barcode import _mod10, _payment_value_matches


def _mod11_line_digit(digits: str) -> int:
    remainder = sum(int(digit) * (2 + index % 8) for index, digit in enumerate(reversed(digits))) % 11
    return 0 if remainder < 2 else 11 - remainder


def _confirmed_barcode(
    field: str,
    paid: Decimal | None,
    *,
    exceptional_mod11_digit: int,
    allow_mod11_line_digit: bool = True,
) -> str | None:
    if (len(field) not in (44, 48) or not field.isascii() or not field.isdigit()
            or field[0] != "8" or field[2] not in "68"):
        return None
    if len(field) == 48:
        blocks = [field[i:i + 12] for i in range(0, 48, 12)]
        if field[2] == "8" and not allow_mod11_line_digit:
            return None
        line_digit = _mod10 if field[2] == "6" else _mod11_line_digit
        if any(line_digit(block[:11]) != int(block[11]) for block in blocks):
            return None
        field = "".join(block[:11] for block in blocks)
    return field if _payment_value_matches(field, paid, exceptional_mod11_digit=exceptional_mod11_digit) else None
