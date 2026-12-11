"""Valida a inscrição numérica em campos tributários de retorno CNAB 240."""

from ._cnab240_return import _positive_digits


def valid_numeric_registration(document: str, *, cpf: bool) -> bool:
    if len(document) != 14 or (cpf and document[:3] != "000"):
        return False
    digits = document[3:] if cpf else document
    if not _positive_digits(digits) or len(set(digits)) == 1:
        return False
    for end in (len(digits) - 2, len(digits) - 1):
        weighted = sum(int(digit) * (2 + (index if cpf else index % 8))
                       for index, digit in enumerate(reversed(digits[:end])))
        remainder = weighted % 11
        if int(digits[end]) != (0 if remainder < 2 else 11 - remainder):
            return False
    return True
