"""Validação do dígito geral e do valor efetivo em código de arrecadação óptico."""

from datetime import date
from decimal import Decimal

from ._cnab240_return import _positive_digits, _read_amount


FIRST_BRL_DAY = date(1994, 7, 1)


def _mod10(digits: str) -> int:
    products = (int(digit) * (2 - index % 2) for index, digit in enumerate(reversed(digits)))
    return -sum(product if product < 10 else product - 9 for product in products) % 10


def _payment_value_matches(field: str, amount: Decimal | None, *, exceptional_mod11_digit: int) -> bool:
    if len(field) != 44 or not field.isascii() or not field.isdigit() or field[0] != "8" or field[2] not in "68":
        return False
    digits = field[:3] + field[4:]
    if field[2] == "6":
        dac = _mod10(digits)
    else:
        remainder = sum(int(digit) * (2 + index % 8) for index, digit in enumerate(reversed(digits))) % 11
        dac = exceptional_mod11_digit if remainder < 2 else 11 - remainder
    return dac == int(field[3]) and _read_amount(field[4:15]) == amount


def _ordinary_collection_profile(field: str) -> bool:
    segment, agreement = field[1:2], field[15:19]
    return segment in ("1", "2", "3", "4", "5", "6", "7") and (segment, agreement) not in (("5", "0181"), ("5", "0182"))


def _has_collection_identity(field: str) -> bool:
    # O segmento 6 identifica o arrecadador pela raiz numérica do CNPJ.
    free_field_start = 23 if field[1:2] == "6" else 19
    return _positive_digits(field[15:free_field_start]) and _positive_digits(field[free_field_start:])
