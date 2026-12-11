"""Conferência do código de arrecadação em reais nas guias SISPAG."""

from decimal import Decimal

from ._collection_barcode import _mod10, _payment_value_matches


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
    return field if _payment_value_matches(field, paid, exceptional_mod11_digit=exceptional_mod11_digit) else None
