"""Retorno de fornecedores Sicoob CNAB 240, arquivo 087 e lote 045."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial
from re import fullmatch
from typing import TypeVar

from ._acbr_account_return import (
    AcbrAccountReturnBeneficiary, AcbrAccountReturnRetention, _Profile, _beneficiary, _retention,
)
from ._account_return import (
    AccountReturn, AccountReturnBatch, AccountReturnPayment, ReturnAuthentication,
    aligned_identifier, read_authentication, unique_account_identities,
)
from ._cnab240_return import (
    _document, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date, _read_lots, _read_rows,
)

_ReturnBatch = TypeVar("_ReturnBatch")


@dataclass(frozen=True, slots=True)
class SicoobReturnAuthentication(ReturnAuthentication):
    pass


@dataclass(frozen=True, slots=True)
class SicoobAccountReturnPix:
    """Campos do B Pix da forma 45, sem decisão automática de liquidação."""

    sequence: int
    initiation: str
    registration_type: str
    registration_number: str
    pix_txid: str
    message: str
    pix_key: str | None
    account_type: str | None


@dataclass(frozen=True, slots=True)
class SicoobAccountReturnPayment(AccountReturnPayment):
    authentication: SicoobReturnAuthentication | None
    is_settled: bool
    pix: SicoobAccountReturnPix | None = None
    payroll_information: str | None = None
    retentions: tuple[AcbrAccountReturnRetention, ...] = ()
    raw_c_complements: tuple[str, ...] = ()
    raw_b_complements: tuple[str, ...] = ()
    purpose_complement: str = ""
    requires_statement_review: bool = False
    raw_information: str = ""
    raw_segment_a: str = field(default="", repr=False, compare=False, kw_only=True)
    beneficiary_notice: str = field(default="", kw_only=True)
    beneficiaries: tuple[AcbrAccountReturnBeneficiary, ...] = field(default=(), kw_only=True)
    beneficiary_layout: str | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class SicoobAccountReturnBatch(AccountReturnBatch):
    payments: tuple[SicoobAccountReturnPayment, ...]
    service: str = "20"
    payroll_name: str | None = None
    payment_indicator: str = field(default="", kw_only=True)


@dataclass(frozen=True, slots=True)
class SicoobAccountReturn(AccountReturn):
    batches: tuple[SicoobAccountReturnBatch, ...]


_ORDINARY_TED = frozenset(f"{n:05d}" for n in range(1, 12))
_PIX_INITIATIONS = frozenset(("01", "02", "03", "04", "05"))
_CONVENTIONAL_B_PROFILE = _Profile("756", "Sicoob", "087", ("01", "05", "41", "43"), "045",
                                   b_has_occurrences=False)


def _validate_supplier_b_layout(value: str | None) -> None:
    if value not in (None, "sicoob_g101", "acbr_compatibility"):
        raise ValueError("Informe supplier_b_layout como sicoob_g101, acbr_compatibility ou None.")


def _g101_beneficiary(row: str) -> AcbrAccountReturnBeneficiary | None:
    if row[14:16].strip():
        return None
    return AcbrAccountReturnBeneficiary(
        int(row[8:13]), row[17], row[18:32].rstrip(" "), row[32:67].rstrip(" "),
        row[67:72].rstrip(" "), row[72:87].rstrip(" "), row[87:102].rstrip(" "),
        row[102:117].rstrip(" "), row[117:125], row[125:127].rstrip(" "), _read_date(row[127:135]),
        _read_amount(row[135:150]), _read_amount(row[150:165]), _read_amount(row[165:180]),
        _read_amount(row[180:195]), _read_amount(row[195:210]), row[210:225].rstrip(" "),
        row[14:230], (), row[230:],
    )


def _origin(row: str, valid_company_name: Callable[[str], bool]) -> bool:
    return (_document(row[17], row[18:32]) and aligned_identifier(row[32:52])
            and _positive_digits(row[52:57]) and fullmatch(r"[A-Za-z0-9]", row[57]) is not None
            and _positive_digits(row[58:70]) and row[70] in "0123456789"
            and fullmatch(r"[A-Za-z0-9]", row[71]) is not None and valid_company_name(row[72:102]))


def _ordinary_transfer(a: str, b: str, form: str, company_id: str, amount: Decimal) -> bool:
    if (not _document(b[17], b[18:32]) or b[14:17] != "   " or not _positive_digits(a[23:28])
            or not _positive_digits(a[29:41]) or a[41] not in "0123456789"
            or any(fullmatch(r"[A-Za-z0-9 ]", digit) is None for digit in (a[28], a[42]))
            or not aligned_identifier(a[43:73]) or a[177:219] != " " * 42 or a[224:230] != "     0"):
        return False
    # Informação 12 no B convencional (G101): vencimento, nominal e quatro ajustes.
    if ((b[127:135] != "00000000" and _read_date(b[127:135]) is None)
            or _read_amount(b[135:150]) not in (Decimal(0), amount) or b[150:210] != "0" * 60
            or b[225:240] != "0" * 7 + " " * 8):
        return False
    chamber, bank, purpose = a[17:20], a[20:23], a[219:224]
    if form in ("01", "05"):
        return chamber == "000" and bank == "756" and purpose in ("     ", "00000")
    return (form in ("41", "43") and chamber == "018" and _positive_digits(bank) and bank != "756"
            and purpose in _ORDINARY_TED and (b[17:32] == company_id) == (form == "43"))


def _pix_b(row: str) -> SicoobAccountReturnPix | None:
    initiation = row[14:16]
    if initiation not in _PIX_INITIATIONS:
        return None
    return SicoobAccountReturnPix(
        int(row[8:13]), initiation, row[17], row[18:32], row[32:67].rstrip(" "), row[67:127].rstrip(" "),
        None if initiation == "05" else row[127:226].rstrip(" "),
        row[127:129] if initiation == "05" else None,
    )


def _payment(group: list[str], form: str, company_id: str, production: bool,
             generated_on: date | None, *, service: str, supplier_b_layout: str | None) -> SicoobAccountReturnPayment:
    if len(group) < 2 or group[1][13] != "B":
        raise ValueError("Esperado segmento B obrigatório após A no retorno Sicoob.")
    a = group[0]
    b_rows = tuple(row for row in group[1:] if row[13] == "B")
    b = b_rows[0]
    extra = group[1 + len(b_rows):]
    c_rows = tuple(row for row in extra if row[13] == "C")
    z = next((row for row in extra if row[13] == "Z"), None)
    auth = read_authentication(z, SicoobReturnAuthentication) if z is not None else None
    pix = _pix_b(b) if form == "45" else None
    if service == "20" and form != "45" and supplier_b_layout is not None:
        reader = (_g101_beneficiary if supplier_b_layout == "sicoob_g101"
                  else partial(_beneficiary, profile=_CONVENTIONAL_B_PROFILE))
        beneficiaries = tuple(value for row in b_rows if (value := reader(row)) is not None)
    else:
        beneficiaries = ()
    scheduled, effective = _read_date(a[93:101]), _read_date(a[154:162])
    amount, paid = _read_amount(a[119:134]), _read_amount(a[162:177])
    payer, ours = a[73:93].rstrip(" "), a[134:154].rstrip(" ")
    codes = _occurrences(a)
    settled = (form != "45" and len(b_rows) == 1 and not c_rows and production and b[18:32].isdigit() and codes == ("00",) and a[14:17] == "000" and a[101:119] == "BRL" + "0" * 15
               and scheduled is not None and effective is not None and generated_on is not None
               and scheduled <= effective <= generated_on and amount is not None and amount > 0 and amount == paid
               and aligned_identifier(payer) and aligned_identifier(ours) and _ordinary_transfer(a, b, form, company_id, amount)
               and (z is None or (aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
                                  and auth.occurrences in ((), ("00",)) and z[103:230] == " " * 127)))
    return SicoobAccountReturnPayment(
        int(a[8:13]), a[14], a[15:17], a[17:20], a[20:23], a[23:43], a[43:73].rstrip(" "), payer, ours,
        scheduled, amount, effective, paid, a[219:224], codes, b[17], b[18:32], b[14:], auth, settled,
        pix, retentions=tuple(_retention(row) for row in c_rows),
        raw_c_complements=tuple(row[14:] for row in c_rows), raw_b_complements=tuple(row[14:] for row in b_rows),
        purpose_complement=a[224:226],
        requires_statement_review=service == "20" and form != "45" and "BS" in codes,
        raw_information=a[177:217],
        raw_segment_a=a,
        beneficiary_notice=a[229],
        beneficiaries=beneficiaries,
        beneficiary_layout=supplier_b_layout if beneficiaries else None,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, origin: str,
                 generated_on: date | None, supplier_b_layout: str | None = None) -> SicoobAccountReturnBatch:
    head, tail = rows[0], rows[-1]
    service, form = head[9:11], head[11:13]
    account_form = service == "20" and form in ("01", "05", "41", "43", "45")
    payroll_form = service == "30" and form == "01"
    if (len(rows) < 3 or head[7:9] != "1C" or not (account_form or payroll_form)
            or head[13:16] != "045" or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicoob C/20 ou C/30 de transferência, versão 045 e contagem válida.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    payroll_name = head[102:142].rstrip(" ") if payroll_form else None
    confirmed = (production and head[18:32].isdigit() and head[16] == " " and head[17:72] == origin[:55]
                 and head[222:224] in ("01", "  ") and head[224:230] == " " * 6
                 and tail[8:17] == " " * 9 and tail[41:59] == "0" * 18 and tail[59:65].isascii()
                 and tail[59:65].isdigit() and tail[65:230] == " " * 165 and set(head_codes + tail_codes) <= {"00"}
                 and (not payroll_form or (aligned_identifier(head[102:142]) and head[142:172] == " " * 30)))
    items = []
    segments = "ABCZ" if service == "20" and form != "45" else "ABZ"
    repeatable = ("B", "C") if service == "20" and form != "45" else ()
    for group in _physical_groups(number, rows[1:-1], segments, repeatable=repeatable):
        item = _payment(group, form, head[17:32], confirmed, generated_on, service=service,
                        supplier_b_layout=supplier_b_layout)
        items.append(replace(item, payroll_information=group[0][177:217]) if payroll_form else item)
    items = tuple(items)
    total = _read_amount(tail[23:41])
    amounts = tuple(item.scheduled_amount for item in items)
    if None in amounts or total != sum(amounts):
        items = tuple(replace(item, is_settled=False) for item in items)
    return SicoobAccountReturnBatch(number, form, "045", head[18:32], head[32:52].rstrip(" "), head[52:72],
                                    head_codes, tail_codes, total, items, service=service, payroll_name=payroll_name,
                                    payment_indicator=head[222:224])


def _read_sicoob_return(
    content: bytes, production: bool, read_batch: Callable[..., _ReturnBatch], empty_message: str,
    *, valid_company_name: Callable[[str], bool] = aligned_identifier,
) -> tuple[int, date | None, tuple[_ReturnBatch, ...]]:
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"756", "Sicoob")
    if len(rows) < 2 or rows[0][:8] != "75600000" or rows[-1][:8] != "75699999" or rows[0][142] != "2":
        raise ValueError("Esperado arquivo de retorno Sicoob com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if header[163:166] != "087" or not _positive_digits(sequence):
        raise ValueError("Esperado retorno Sicoob versão 087 e sequencial válido.")
    generated = _read_date(header[143:151])
    clock = header[151:157]
    confirmed = (production and header[18:32].isdigit() and _origin(header, valid_company_name) and header[8:17] == " " * 9
                 and header[102:142] == "SICOOB".ljust(40) and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", clock)
                 is not None and header[166:171] in ("01600", "06250") and header[171:] == " " * 69
                 and trailer[8:17] == " " * 9 and trailer[29:] == "000000" + " " * 205)
    batches = _read_lots(rows, partial(read_batch, origin=header[17:102], generated_on=generated), confirmed, empty_message)
    return int(sequence), generated, batches


def parse_sicoob_account_return(content: bytes, *, production: bool = False,
                                supplier_b_layout: str | None = None) -> SicoobAccountReturn:
    """Lê conta, TED e Pix Sicoob; selecione supplier_b_layout para interpretar o B convencional."""
    _validate_supplier_b_layout(supplier_b_layout)
    sequence, generated, batches = _read_sicoob_return(
        content, production, partial(_parse_batch, supplier_b_layout=supplier_b_layout),
        "Esperado ao menos um lote de pagamentos em conta Sicoob.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    return SicoobAccountReturn("087", sequence, generated, batches)
