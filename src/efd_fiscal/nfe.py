"""Validação local da chave de acesso da NF-e."""

import re
from datetime import date


# Layout da chave na NT Conjunta 2025.001, com letras no trecho do CNPJ.
_KEY = re.compile(r"[0-9]{6}[A-Z0-9]{12}[0-9]{26}")


def matches_nfe_key(
    key: str | None, issue_date: date, model: str, number: str, series: str | None,
) -> bool:
    if not key or not _KEY.fullmatch(key):
        return False
    if key[2:6] != f"{issue_date.year % 100:02d}{issue_date.month:02d}":
        return False
    if key[20:22] != model or key[25:34] != number.zfill(9):
        return False
    if series is not None and key[22:25] != series.zfill(3):
        return False
    total = sum((ord(char) - 48) * (2 + index % 8) for index, char in enumerate(reversed(key[:-1])))
    remainder = total % 11
    check_digit = 0 if remainder < 2 else 11 - remainder
    return int(key[-1]) == check_digit
