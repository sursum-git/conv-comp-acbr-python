"""Conferências compartilhadas do retorno de boletos convencionais."""

from datetime import date
from decimal import Decimal
from typing import NamedTuple

from ._account_return import aligned_identifier
from ._cnab240_return import _occurrences, _positive_digits, _read_amount, _read_date


FIRST_DUE_FACTOR_DAY = date(2000, 7, 3)
_DUE_FACTOR_RESET_DAY = date(2025, 2, 22)


class BoletoFields(NamedTuple):
    sequence: int
    movement: str
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    currency_code: str
    occurrences: tuple[str, ...]

    @classmethod
    def read(cls, row: str):
        return cls(int(row[8:13]), row[14:17], row[17:61], row[61:91].rstrip(" "), _read_date(row[91:99]),
                   _read_amount(row[99:114]), _read_amount(row[114:129]), _read_amount(row[129:144]),
                   _read_date(row[144:152]), _read_amount(row[152:167]), row[182:202].rstrip(" "),
                   row[202:222].rstrip(" "), row[222:224], _occurrences(row))

    def confirmed_in_reais(self, row: str, form: str, generated_on: date | None, *, own_bank: str) -> bool:
        return (form in ("30", "31") and self.movement == "000" and self.occurrences == ("00",)
                and aligned_identifier(self.payer_reference) and aligned_identifier(self.our_number)
                and self.currency_code == "09" and row[224:230] == " " * 6 and self.due_date is not None
                and self.payment_date is not None and generated_on is not None
                and FIRST_DUE_FACTOR_DAY <= self.payment_date <= generated_on
                and self.title_amount is not None and self.title_amount > 0 and self.payment_amount == self.title_amount
                and self.discount == self.addition == 0 and row[167:182] == "0" * 15
                and _barcode_matches(self.barcode, form, self.due_date, self.title_amount, own_bank=own_bank))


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
