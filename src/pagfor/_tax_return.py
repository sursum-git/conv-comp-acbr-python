"""Campos e validações comuns de retornos tributários CNAB 240."""

from collections.abc import Callable
from typing import TypeVar

from ._cnab240_return import _positive_digits, _read_amount, _read_date


_Guide = TypeVar("_Guide")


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


def read_federal_tax_guide(row: str, form: str, factory: Callable[..., _Guide]) -> _Guide:
    """Lê o complemento N1/N2/N3 nas posições comuns do CNAB 240."""
    common = (row[110:114], row[116:118], row[118:132], row[132:134])
    if form == "17":
        return factory(
            *common, row[134:140], _read_amount(row[140:155]),
            other_entities=_read_amount(row[155:170]), monetary_update=_read_amount(row[170:185]),
        )
    if form == "18":
        return factory(
            *common, row[134:142], _read_amount(row[164:179]), gross_revenue=_read_amount(row[142:157]),
            percentage=_read_amount(row[157:164]), penalty=_read_amount(row[179:194]), interest=_read_amount(row[194:209]),
        )
    if form == "16":
        return factory(
            *common, row[134:142], _read_amount(row[159:174]), reference=row[142:159],
            due_date=_read_date(row[204:212]), penalty=_read_amount(row[174:189]), interest=_read_amount(row[189:204]),
        )
    raise ValueError(f"Forma tributária federal não suportada: {form!r}.")


def read_acbr_vehicle_tax_guide(
    row: str, form: str, factory: Callable[..., _Guide], vehicle_factory: Callable[..., object],
) -> _Guide:
    """Lê N5/N6/N7 do perfil de compatibilidade ACBr, sem assumir baixa."""
    if form not in ("25", "26", "27"):
        raise ValueError(f"Forma tributária veicular ACBr não suportada: {form!r}.")
    withdrawal_option = row[162] if form == "26" else None
    new_renavam_start = 163 if form == "26" else 162
    vehicle = vehicle_factory(
        row[134:138], row[138:147], row[147:149], row[149:154], row[154:161], row[161],
        withdrawal_option, row[new_renavam_start:new_renavam_start + 12],
    )
    return factory(
        row[110:116], row[116:118], row[118:132], form, None, None, vehicle=vehicle,
    )
