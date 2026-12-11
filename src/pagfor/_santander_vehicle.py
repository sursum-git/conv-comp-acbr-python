"""Validações de veículo compartilhadas pelos N3, N4 e N5 Santander v11.7.

Nesta nomenclatura do manual Santander, N3 é IPVA, N4 é DPVAT e N5 é
licenciamento. O N567 do ACBr usa uma numeração histórica diferente.
"""

import re
from typing import Protocol

from ._cnab240 import _InvalidField, _digits, _identifier
from ._tax_return import valid_numeric_registration


class _VehicleGuide(Protocol):
    renavam: str
    new_renavam: str


_DETRAN_STATES = frozenset(("SP", "PR", "MG"))
_PLATE = re.compile(r"[A-Za-z]{3}[0-9]{4}")


def _optional_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _document(value: str, guide: str = "IPVA") -> tuple[str, str]:
    if not isinstance(value, str) or len(value) not in (11, 14):
        raise _InvalidField("taxpayer_tax_id", "Informe os 11 dígitos do CPF ou os 14 dígitos do CNPJ.")
    cpf = len(value) == 11
    document = _digits(value, len(value), "taxpayer_tax_id", exact=True)
    padded = document.zfill(14)
    if not valid_numeric_registration(padded, cpf=cpf):
        raise _InvalidField("taxpayer_tax_id", f"Informe um CPF ou CNPJ válido para o {guide} Santander.")
    return ("01" if cpf else "02"), padded


def _renavam_fields(payment: _VehicleGuide) -> tuple[str, str]:
    old = "0" * 9 if payment.renavam == "" else _digits(payment.renavam, 9, "renavam", exact=True)
    raw_new = payment.new_renavam
    if raw_new == "":
        new = "0" * 12
    else:
        if (not isinstance(raw_new, str) or not raw_new.isascii() or not raw_new.isdigit()
                or len(raw_new) not in (11, 12) or (len(raw_new) == 12 and raw_new[0] != "0")):
            raise _InvalidField("new_renavam", "Informe o novo RENAVAM com 11 dígitos.")
        new = raw_new[-11:].zfill(12)
    if old == "0" * 9 and new == "0" * 12:
        raise _InvalidField("renavam", "Informe o RENAVAM antigo ou o novo RENAVAM.")
    return old, new


def _normalized_renavam(payment: _VehicleGuide) -> str:
    """Devolve a identidade lógica, preferindo o novo RENAVAM quando informado."""
    old, new = _renavam_fields(payment)
    return new[-11:] if new != "0" * 12 else old
