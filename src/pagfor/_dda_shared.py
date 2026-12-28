"""Decodificação posicional compartilhada dos segmentos G e H de títulos capturados."""

from collections.abc import Callable
from typing import TypeVar

from ._cnab240_return import _read_amount, _read_dda_date, _read_decimal

_Party = TypeVar("_Party")


def _party(record: str, start: int, name_size: int, factory: Callable[[str, str, str], _Party]) -> _Party:
    return factory(record[start], record[start + 1:start + 16],
                   record[start + 16:start + 16 + name_size].rstrip(" "))


def dda_h_fields(record: str, party_factory: Callable[[str, str, str], _Party]) -> dict[str, object]:
    discount_two_raw, discount_three_raw = record[82:97], record[106:121]
    fine_raw, allowance_raw = record[130:145], record[145:160]
    discount_two_date_raw, discount_three_date_raw, fine_date_raw = record[74:82], record[98:106], record[122:130]
    return dict(
        sequence=int(record[8:13]), movement=record[15:17], guarantor=_party(record, 17, 40, party_factory),
        discount_two_code=record[73], discount_two_date_raw=discount_two_date_raw,
        discount_two_date=_read_dda_date(discount_two_date_raw), discount_two_amount_raw=discount_two_raw,
        discount_two_amount=_read_amount(discount_two_raw), discount_three_code=record[97],
        discount_three_date_raw=discount_three_date_raw, discount_three_date=_read_dda_date(discount_three_date_raw),
        discount_three_amount_raw=discount_three_raw, discount_three_amount=_read_amount(discount_three_raw),
        fine_code=record[121], fine_starts_on_raw=fine_date_raw, fine_starts_on=_read_dda_date(fine_date_raw),
        fine_amount_raw=fine_raw, fine_amount=_read_amount(fine_raw), allowance_amount_raw=allowance_raw,
        allowance_amount=_read_amount(allowance_raw), message_one=record[160:200].rstrip(" "),
        message_two=record[200:240].rstrip(" "),
    )


def dda_g_fields(g: str, party_factory: Callable[[str, str, str], _Party], *,
                 variable_currency_scale: bool) -> dict[str, object]:
    due_raw, issued_raw, discount_raw, deadline_raw = g[107:115], g[181:189], g[205:213], g[231:239]
    nominal_raw, quantity_raw, interest_raw, discount_amount_raw = g[115:130], g[130:145], g[189:204], g[213:228]
    currency = g[145:147]
    return dict(
        sequence=int(g[8:13]), movement=g[15:17], barcode=g[17:61], creditor=_party(g, 61, 30, party_factory),
        due_date_raw=due_raw, due_date=_read_dda_date(due_raw), nominal_amount_raw=nominal_raw,
        nominal_amount=_read_decimal(nominal_raw, 5 if variable_currency_scale and currency != "09" else 2),
        currency_quantity_raw=quantity_raw, currency_quantity=_read_decimal(quantity_raw, 5), currency_code=currency,
        document_number=g[147:162].rstrip(" "), collecting_branch=g[162:167], collecting_branch_digit=g[167],
        collection_city=g[168:178].rstrip(" "), wallet_code=g[178], title_species=g[179:181],
        issued_on_raw=issued_raw, issued_on=_read_dda_date(issued_raw), daily_interest_raw=interest_raw,
        daily_interest=_read_amount(interest_raw), discount_one_code=g[204], discount_one_date_raw=discount_raw,
        discount_one_date=_read_dda_date(discount_raw), discount_one_amount_raw=discount_amount_raw,
        discount_one_amount=_read_amount(discount_amount_raw), protest_code=g[228], protest_days=g[229:231],
        deadline_date_raw=deadline_raw, deadline_date=_read_dda_date(deadline_raw),
    )
