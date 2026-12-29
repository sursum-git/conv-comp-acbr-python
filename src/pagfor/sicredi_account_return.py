"""Leitura de retornos Sicredi de fornecedores em conta (A, B e Z)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from re import fullmatch

from ._account_return import (
    AccountReturn, AccountReturnBatch, AccountReturnPayment, ReturnAuthentication,
    read_authentication, unique_account_identities,
)
from ._cnab240_return import (
    _document, _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows,
)
from ._pix import _SISPAG_STATIC_KEY, _UUID_KEY


_SICREDI_TED_PURPOSES = frozenset({f"{purpose:05d}" for purpose in range(1, 12)} | {"00101"})


@dataclass(frozen=True, slots=True)
class SicrediReturnAuthentication(ReturnAuthentication):
    pass


@dataclass(frozen=True, slots=True)
class SicrediPixReturn:
    """Dados validados do segmento B Pix Sicredi, quando disponíveis no retorno."""

    initiation: str
    txid: str | None
    message: str | None
    key: str | None
    ispb: str | None
    account_type: str | None


@dataclass(frozen=True, slots=True)
class SicrediAccountReturnPayment(AccountReturnPayment):
    authentication: SicrediReturnAuthentication | None
    is_settled: bool
    pix: SicrediPixReturn | None = None


@dataclass(frozen=True, slots=True)
class SicrediAccountReturnBatch(AccountReturnBatch):
    payments: tuple[SicrediAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SicrediAccountReturn(AccountReturn):
    batches: tuple[SicrediAccountReturnBatch, ...]


def _positive_digits(field: str) -> bool:
    return field.isascii() and field.isdigit() and bool(field.strip("0"))


def _identifier(field: str) -> bool:
    return bool(field.strip(" 0")) and field.isascii() and field.isprintable()


def _origin(row: str) -> bool:
    return (_document(row[17], row[18:32]) and _identifier(row[32:36]) and row[36:52] == " " * 16
            and _positive_digits(row[52:57]) and _positive_digits(row[58:70]) and row[70] in "0123456789"
            and row[71] == " " and _identifier(row[72:102]))


def _ted_ispb(row: str | None) -> bool:
    return row is not None and row[226:232] == " " * 6 and _positive_digits(row[232:240])


def _destination(row: str, form: str, b: str | None = None) -> bool:
    bank, chamber, purpose = row[20:23], row[17:20], row[219:224]
    if (not _positive_digits(row[23:28]) or not _positive_digits(row[29:41]) or not _identifier(row[43:73])
            or not row[41].isascii() or not row[41].isalnum() or row[217:219] != "  " or row[224:230] != "     0"):
        return False
    if form == "01":
        return bank == "748" and chamber == "000" and purpose == " " * 5
    if form == "10":
        return _positive_digits(bank) and chamber == "000" and purpose == " " * 5
    return (_positive_digits(bank) and bank != "748" and purpose in _SICREDI_TED_PURPOSES
            and (chamber == "018" or (chamber == "888" and _ted_ispb(b))))


def _beneficiary(row: str, amount: Decimal, *, ted_ispb: bool = False) -> bool:
    due_date = row[127:135]
    tail = _ted_ispb(row) if ted_ispb else row[226:240] == " " * 14
    return (row[14:17] == "   " and _document(row[17], row[18:32])
            and (due_date == "00000000" or _read_date(due_date) is not None)
            and _read_amount(row[135:150]) in (Decimal(0), amount) and row[150:210] == "0" * 60
            and row[210:225] == " " * 15 and row[225] == "0" and tail)


def _optional_ascii(field: str) -> str | None:
    value = field.rstrip(" ")
    return value if not value or (value.isascii() and value.isprintable()) else None


def _parse_pix_b(row: str | None) -> SicrediPixReturn | None:
    """Lê B01–B05 do perfil atual sem descartar o complemento bruto inválido."""
    if row is None or row[13] != "B" or row[16] != " " or row[226:240] != " " * 14:
        return None
    initiation, kind, registration = row[14:16], row[17], row[18:32]
    txid = _optional_ascii(row[32:62])
    document_missing = initiation in ("01", "02", "04") and kind == "0" and registration == "0" * 14
    if (initiation not in ("01", "02", "03", "04", "05")
            or not (_document(kind, registration) or document_missing) or txid is None):
        return None
    if initiation == "05":
        banking = row[67:91]
        if (not row[62:67].isascii() or not row[62:67].isprintable() or row[91:240] != " " * 149
                or banking[:14] != registration
                or not banking[14:22].isascii() or not banking[14:22].isdigit()
                or banking[22:24] not in ("01", "02", "03")):
            return None
        return SicrediPixReturn(initiation, txid or None, None, None, banking[14:22], banking[22:24])
    message = _optional_ascii(row[62:127])
    key = row[127:226].rstrip(" ")
    if message is None:
        return None
    if initiation == "03":
        if row[127:226] != " " * 99:
            return None
        key = registration[3:] if kind == "1" else registration
    elif (not key or _SISPAG_STATIC_KEY.fullmatch(key) is None
          or (initiation == "01" and not key.startswith("+"))
          or (initiation == "02" and ("@" not in key or key != key.lower()))
          or (initiation == "04" and fullmatch(_UUID_KEY, key) is None)):
        return None
    return SicrediPixReturn(initiation, txid or None, message or None, key, None, None)


def _pix_banking_destination(row: str, *, identifiable: bool) -> bool:
    bank, branch, account = row[20:23], row[23:28], row[29:41]
    if (not bank.isascii() or not bank.isdigit() or not branch.isascii() or not branch.isdigit()
            or row[28] not in " " + "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
            or not account.isascii() or not account.isdigit()
            or not row[41].isascii() or not row[41].isalnum()
            or (row[42] != " " and (not row[42].isascii() or not row[42].isalnum()))):
        return False
    return not identifiable or all(_positive_digits(value) for value in (bank, branch, account))


def _pix_destination(row: str, pix: SicrediPixReturn | None, *, current_layout: bool = False,
                     b05_identifiable: bool = False) -> bool:
    if (pix is None or row[17:20] != "009" or not _identifier(row[43:73])
            or _optional_ascii(row[177:217]) is None or row[217:229] != " " * 12 or row[229] != "0"):
        return False
    if pix.initiation != "05":
        return (row[20:43] == "0" * 8 + " " + "0" * 13 + " "
                or (not current_layout and _pix_banking_destination(row, identifiable=False)))
    return _pix_banking_destination(row, identifiable=b05_identifiable)


def _payment(rows: list[str], form: str, production: bool, generated_on: date | None) -> SicrediAccountReturnPayment:
    row, *complements = rows
    b = next((detail for detail in complements if detail[13] == "B"), None)
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = None if z is None else read_authentication(z, SicrediReturnAuthentication)
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    payer, ours = row[73:93].rstrip(" "), row[134:154].rstrip(" ")
    codes = _occurrences(row)
    pix = _parse_pix_b(b) if form == "45" else None
    ted_ispb = form == "41" and row[17:20] == "888"
    destination = _pix_destination(row, pix) if form == "45" else _destination(row, form, b)
    settlement_destination = (
        _pix_destination(row, pix, current_layout=True, b05_identifiable=True)
        if form == "45" else destination
    )
    canonical_pix_b = pix is not None and (pix.initiation != "05" or b[62:67] == " " * 5)
    valid_b = pix is not None if form == "45" else b is not None and _beneficiary(b, amount, ted_ispb=ted_ispb)
    settled = (production and b is not None and b[18:32].isdigit() and row[14:17] == "000" and codes == ("00",)
               and row[101:119] == "BRL" + "0" * 15 and _identifier(payer) and not payer.startswith(" ")
               and _identifier(ours)
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and (form != "10" or amount <= Decimal("10000"))
               and settlement_destination and valid_b and (form != "45" or (canonical_pix_b and b[17] in ("1", "2")))
               and z is not None and auth is not None and _identifier(auth.code) and _identifier(auth.protocol)
               and auth.occurrences in ((), ("00",)) and z[103:230] == " " * 127)
    return SicrediAccountReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        payer, ours, scheduled, amount, effective, paid, row[219:224], codes,
        b[17] if b else None, b[18:32] if b else None, b[14:] if b else None, auth, settled, pix,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None,
                 identity: str) -> SicrediAccountReturnBatch:
    header, trailer = rows[0], rows[-1]
    form, version = header[11:13], header[13:16]
    if (len(rows) < 3 or header[7:11] != "1C20" or form not in ("01", "10", "41", "45") or version != "045"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicredi C/20 nas formas 01, 10, 41 ou 45, versão 045.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    total = _read_amount(trailer[23:41])
    production = (production and header[18:32].isdigit() and _origin(header) and header[17:72] == identity[:55] and header[16] == " "
                  and header[222:230] == " " * 8 and set(head_codes + tail_codes) <= {"00"}
                  and trailer[8:17] == " " * 9 and trailer[41:59] == "0" * 18 and trailer[59:230] == " " * 171)
    payments = tuple(_payment(group, form, production, generated_on)
                     for group in _physical_groups(number, rows[1:-1], "ABZ"))
    amounts = tuple(payment.scheduled_amount for payment in payments)
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SicrediAccountReturnBatch(number, form, version, header[18:32], header[32:36], header[52:72],
                                     head_codes, tail_codes, total, payments)


def _read_sicredi_return(content: bytes, production: bool, read_batch: Callable, empty_message: str):
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"748", "Sicredi")
    if len(rows) < 2 or rows[0][:8] != "74800000" or rows[-1][:8] != "74899999" or rows[0][142] != "2":
        raise ValueError("Esperado arquivo retorno Sicredi com cabeçalho e trailer de arquivo.")
    header, trailer = rows[0], rows[-1]
    version, sequence = header[163:166], header[157:163]
    if version != "089" or not _positive_digits(sequence):
        raise ValueError("Esperado retorno Sicredi versão 089 e sequencial de arquivo válido.")
    generated_on = _read_date(header[143:151])
    confirmed = (production and header[18:32].isdigit() and _origin(header) and header[8:17] == " " * 9 and header[151:157] == " " * 6
                 and header[102:132] == "SICREDI".ljust(30) and header[132:142] == " " * 10
                 and header[166:171].isascii() and header[166:171].isdigit()
                 and header[171:191] == " " * 20 and header[211:] == " " * 29
                 and trailer[8:17] == " " * 9 and trailer[29:] == "000000" + " " * 205)
    batches = _read_lots(rows, partial(read_batch, generated_on=generated_on, identity=header[17:102]), confirmed,
                         empty_message)
    return version, int(sequence), generated_on, confirmed, batches


def parse_sicredi_account_return(content: bytes, *, production: bool = False) -> SicrediAccountReturn:
    """Lê retornos Sicredi 089/045 de conta, OP, TED e Pix. Informe o ambiente de origem para habilitar a baixa."""
    version, sequence, generated_on, confirmed, batches = _read_sicredi_return(
        content, production, _parse_batch, "Esperado ao menos um lote de pagamentos em conta Sicredi.",
    )
    if confirmed:
        batches = unique_account_identities(batches)
    return SicrediAccountReturn(version, sequence, generated_on, batches)
