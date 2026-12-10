"""Identificação e valores das guias N pelo anexo C do manual SISPAG."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _read_amount, _read_date
from ._itau_tributos import _GPS_IDS
from .itau_account_return import _positive


@dataclass(frozen=True, slots=True)
class _Guide:
    document: str | None = None
    revenue: str | None = None
    payment_date: date | None = None
    totals: tuple[Decimal | None, ...] = (None, None, None, None)
    identified: bool = False


_TYPES = {"16": "02", "17": "01", "18": "03", "22": "05", "25": "07", "27": "08", "35": "11"}


def _digits(field: str) -> bool:
    return field.isascii() and field.isdigit()


def _period(field: str, last_month: str = "12") -> bool:
    return _digits(field) and "01" <= field[:2] <= last_month and field[2:] != "0000"


def _values(row: str, start: int, count: int):
    return tuple(_read_amount(row[pos:pos + 14]) for pos in range(start, start + count * 14, 14))


def _mod10(digits: str) -> int:
    products = (int(digit) * (2 - index % 2) for index, digit in enumerate(reversed(digits)))
    return -sum(n if n < 10 else n - 9 for n in products) % 10


def _fgts_barcode(field: str, paid: Decimal | None) -> bool:
    if not _digits(field) or len(field) not in (44, 48) or field[:2] != "85" or field[2] not in "68":
        return False
    if len(field) == 48:
        # O anexo B exemplifica o DV local módulo 10. A linha com identificador 8 requer conferência.
        blocks = [field[i:i + 12] for i in range(0, 48, 12)]
        if field[2] != "6" or any(_mod10(block[:11]) != int(block[11]) for block in blocks):
            return False
        field = "".join(block[:11] for block in blocks)
    digits = field[:3] + field[4:]
    if field[2] == "6":
        dac = _mod10(digits)
    else:
        remainder = sum(int(n) * (2 + i % 8) for i, n in enumerate(reversed(digits))) % 11
        dac = 0 if remainder < 2 else 11 - remainder
    return dac == int(field[3]) and _read_amount(field[4:15]) == paid


def _tax_data(row: str, form: str) -> _Guide:
    kind = row[17:19]
    if kind != _TYPES.get(form):
        return _Guide()
    revenue, document = row[19:23], row[24:38]
    if kind == "01":
        document = row[29:43]
        totals = _values(row, 43, 4)
        width = _GPS_IDS.get(revenue, ("", 0))[1]
        valid = (width > 0 and _positive(document) and document[:14 - width] == "0" * (14 - width)
                 and _period(row[23:29], "13") and row[107:115] == " " * 8)
        return _Guide(document, revenue, _read_date(row[99:107]), totals,
                      valid and None not in totals and sum(totals[:3]) == totals[3])
    tax_id_type = row[23]
    if kind in ("02", "03") and tax_id_type == "1":
        valid_document = _positive(document[:11]) and document[11:] == "   "
        document = document.rstrip(" ")
    else:
        valid_document = (_positive(document) and (tax_id_type == "2"
                          or (tax_id_type == "1" and document.startswith("000"))))
    if kind in ("02", "03", "05"):
        if kind == "05":
            value_position, due_position, paid_position = 82, 138, 146
            parameters = (_digits(row[38:82]) and _period(row[63:69]) and row[154:165] == " " * 11)
        else:
            value_position, due_position, paid_position = 63, 119, 127
            parameters = (_read_date(row[38:46]) is not None and row[135:165] == " " * 30
                          and (_digits(row[46:63]) if kind == "02" else
                               revenue == "6106" and _digits(row[46:59]) and row[59:63] == " " * 4))
        principal, first, second, paid = _values(row, value_position, 4)
        charges = first + second if first is not None and second is not None else None
        totals = (principal, Decimal(0), charges, paid)
        valid = (_positive(revenue) and valid_document and parameters and _read_date(row[due_position:due_position+8])
                 is not None and None not in totals and principal + charges == paid)
        return _Guide(document, revenue, _read_date(row[paid_position:paid_position+8]), totals, valid)
    if kind == "11":
        barcode = row[38:86].rstrip(" ")
        paid = _read_amount(row[151:165])
        valid = (tax_id_type in ("1", "2") and _positive(document) and _positive(revenue)
                 and (tax_id_type == "1" or document.startswith("00")) and _fgts_barcode(barcode, paid)
                 and _positive(row[86:102])
                 and _positive(row[102:111]) and _digits(row[111:113]) and bool(row[113:143].strip())
                 and row[165:195] == " " * 30)
        return _Guide(document, revenue, _read_date(row[143:151]), (paid, Decimal(0), Decimal(0), paid), valid)
    principal, discount, paid = _values(row, 66, 3)
    old, new = row[42:51], row[153:165]
    significant = new.lstrip("0")
    compatible_vehicle = (_positive(old) and _positive(new) and old == significant[:9].zfill(9))
    # No retorno, o Itaú fornece os dois RENAVAM, inclusive quando a remessa continha apenas um.
    valid = (valid_document and revenue == " " * 4 and _positive(row[38:42]) and compatible_vehicle
             and row[51:53] in ("MG", "SP") and row[58:65].isascii() and row[58:65].isalnum()
             and row[124:153] == " " * 29 and None not in (principal, paid, discount)
             and principal - discount == paid)
    if kind == "07":
        valid = (valid and _positive(row[53:58]) and row[65] in "12345678" and _read_date(row[108:116]) is not None
                 and (row[65] != "2" or (discount == 0 and row[51:53] == "SP")))
    else:
        valid = valid and row[65] == "0" and discount == 0
    return _Guide(document, None, _read_date(row[116:124]), (principal, discount, Decimal(0), paid), valid)
