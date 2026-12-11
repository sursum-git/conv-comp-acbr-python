"""Conferências compartilhadas do retorno de boletos convencionais."""

from datetime import date
from decimal import Decimal

from ._cnab240_return import _positive_digits, _read_amount


FIRST_DUE_FACTOR_DAY = date(2000, 7, 3)
_DUE_FACTOR_RESET_DAY = date(2025, 2, 22)


def _boleto_segment(row: str) -> str:
    # J principal tem movimento na posição 15, mesmo para código de barras iniciado em 52 ou 53.
    return "J" + row[17:19] if row[13] == "J" and row[14] == " " else row[13]


def _matches_name(full_name: str, short_name: str) -> bool:
    return (bool(short_name) and not short_name.startswith(" ") and full_name.isprintable()
            and full_name[:30].rstrip(" ") == short_name)


def _barcode_matches(barcode: str, form: str, due: date, amount: Decimal, *, own_bank: str) -> bool:
    bank = barcode[:3]
    if (not _positive_digits(barcode) or not _positive_digits(bank) or barcode[3] != "9"
            or (bank == own_bank) != (form == "30")):
        return False
    digits = barcode[:4] + barcode[5:]
    weighted = sum(int(digit) * (2 + index % 8) for index, digit in enumerate(reversed(digits)))
    check = 11 - weighted % 11
    base = FIRST_DUE_FACTOR_DAY if due < _DUE_FACTOR_RESET_DAY else _DUE_FACTOR_RESET_DAY
    factor = (due - base).days + 1000
    return (1000 <= factor <= 9999 and int(barcode[5:9]) == factor
            and int(barcode[4]) == (1 if check > 9 else check) and _read_amount(barcode[9:19]) == amount)
