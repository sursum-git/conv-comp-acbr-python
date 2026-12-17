"""Controles dos retornos financeiros Santander de boletos e arrecadação."""

from dataclasses import replace
from functools import partial
from re import fullmatch

from ._account_return import aligned_identifier
from ._cnab240_return import _positive_digits, _read_lots
from .santander_account_return import _read_santander_file


def _financial_return_confirmed(rows, confirmed, codes, sequence):
    """Aplica os controles extras que Santander exige para J, N e O."""
    head = rows[0]
    return (confirmed and codes in ((), ("00",)) and sequence > 10 and head[8:17] == " " * 9
            and head[52:57] == "0" + head[36:40] and fullmatch(r"[ A-Za-z0-9]", head[57]) is not None
            and head[70] in "0123456789" and aligned_identifier(head[72:102])
            and head[102:132].rstrip(" ").upper() in ("BANCO SANTANDER", "BANCO SANTANDER BRASIL S.A")
            and head[132:142] == " " * 10 and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", head[151:157])
            is not None and head[166:171] in ("01600", "06250", "00000", "     ")
            and head[171:191] == " " * 20 and head[211:230] == " " * 19
            and rows[-1][8:17] == " " * 9)


def read_financial_return(content, production, parse_batch, empty_message):
    rows, version, sequence, generated, codes, confirmed = _read_santander_file(content, production)
    head = rows[0]
    confirmed = _financial_return_confirmed(rows, confirmed, codes, sequence)
    batches = _read_lots(rows, partial(parse_batch, origin=head, generated=generated), confirmed, empty_message)
    return version, sequence, generated, codes, batches


def batch_controls(head, tail, origin, head_codes, tail_codes):
    return (head[16] == " " and head[17:102] == origin[17:102] and head[222:230] == " " * 8
            and tail[8:17] == " " * 9 and tail[41:59] == "0" * 18 and _positive_digits(tail[59:65])
            and tail[65:230] == " " * 165 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",)))


def check_total(items, total):
    amounts = tuple(item.payment_amount for item in items)
    if None in amounts or total != sum(amounts):
        return tuple(replace(item, is_settled=False) for item in items)
    return items


def valid_receipt(auth, z):
    return (auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
            and z[103:230] == " " * 127 and auth.occurrences in ((), ("00",)))
