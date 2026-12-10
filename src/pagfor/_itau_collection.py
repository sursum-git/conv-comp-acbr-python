"""Conferência do código de arrecadação em reais nas guias SISPAG."""

from decimal import Decimal

from ._cnab240_return import _read_amount


def _mod10(digits: str) -> int:
    products = (int(digit) * (2 - index % 2) for index, digit in enumerate(reversed(digits)))
    return -sum(n if n < 10 else n - 9 for n in products) % 10


def _confirmed_barcode(field: str, paid: Decimal | None, *, exceptional_mod11_digit: int) -> str | None:
    if (len(field) not in (44, 48) or not field.isascii() or not field.isdigit()
            or field[0] != "8" or field[2] not in "68"):
        return None
    if len(field) == 48:
        # O anexo B exemplifica o DV local módulo 10. A linha com identificador 8 requer conferência.
        blocks = [field[i:i + 12] for i in range(0, 48, 12)]
        if field[2] != "6" or any(_mod10(block[:11]) != int(block[11]) for block in blocks):
            return None
        field = "".join(block[:11] for block in blocks)
    digits = field[:3] + field[4:]
    if field[2] == "6":
        dac = _mod10(digits)
    else:
        remainder = sum(int(n) * (2 + i % 8) for i, n in enumerate(reversed(digits))) % 11
        dac = exceptional_mod11_digit if remainder < 2 else 11 - remainder
    if dac == int(field[3]) and _read_amount(field[4:15]) == paid:
        return field
    return None
