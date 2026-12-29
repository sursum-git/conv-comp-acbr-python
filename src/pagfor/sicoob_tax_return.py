"""Retorno Sicoob CNAB 240 de guias federais (N/W/Z)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, read_authentication, unique_account_identities
from ._cnab240_return import (
    _RAW_OCCURRENCES_BLANK, _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits,
    _raw_occurrences_are_blank_or_confirmed, _raw_occurrences_are_confirmed, _read_amount, _read_date,
)
from ._collection_barcode import FIRST_BRL_DAY
from ._darj_return import DarjReturnGuide, read_darj_return_guide, validate_darj_complement_order
from ._tax_return import read_federal_tax_guide, valid_numeric_registration
from .sicoob_account_return import SicoobReturnAuthentication, _read_sicoob_return


_NO_OCCURRENCES = _RAW_OCCURRENCES_BLANK


@dataclass(frozen=True, slots=True)
class SicoobTaxReturnGuide:
    revenue_code: str
    registration_type: str
    registration_number: str
    tax_code: str
    period: str
    principal: Decimal | None
    reference: str | None = None
    due_date: date | None = None
    penalty: Decimal | None = None
    interest: Decimal | None = None
    other_entities: Decimal | None = None
    monetary_update: Decimal | None = None
    gross_revenue: Decimal | None = None
    percentage: Decimal | None = None


@dataclass(frozen=True, slots=True)
class SicoobTaxReturnComplement:
    sequence: int
    raw_fields: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SicoobTaxReturnPayment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    guide: SicoobTaxReturnGuide
    raw_guide: str
    occurrences: tuple[str, ...]
    tax_complements: tuple[SicoobTaxReturnComplement, ...]
    authentication: SicoobReturnAuthentication | None
    is_settled: bool
    darj: DarjReturnGuide | None = field(default=None, kw_only=True)
    raw_b_complement: str | None = field(default=None, kw_only=True)
    raw_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    raw_z_occurrences: str | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class SicoobTaxReturnBatch(AccountReturnBatch):
    payments: tuple[SicoobTaxReturnPayment, ...]
    raw_header_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    raw_trailer_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    payment_indicator: str = field(default="", kw_only=True)


@dataclass(frozen=True, slots=True)
class SicoobTaxReturn(AccountReturn):
    batches: tuple[SicoobTaxReturnBatch, ...]


def _guide(row: str, form: str, darj: DarjReturnGuide | None = None) -> SicoobTaxReturnGuide:
    if form == "21":
        darj = darj or read_darj_return_guide(row)
        return SicoobTaxReturnGuide(
            darj.revenue_code, darj.registration_type, darj.registration_number, "21", darj.period_or_installment,
            darj.principal_amount, due_date=darj.due_date, penalty=darj.penalty_amount,
            interest=darj.mora_amount, monetary_update=darj.monetary_update_amount,
        )
    return read_federal_tax_guide(row, form, SicoobTaxReturnGuide)


def _valid_gps_competence(field: str, day: date) -> bool:
    if not field.isascii() or not field.isdigit():
        return False
    month, year = int(field[:2]), int(field[2:])
    if not 1994 <= year <= day.year:
        return False
    if 1 <= month <= 12:
        return (year, month) <= (day.year, day.month)
    return month == 13 and year == day.year and day.month == 12


def _guide_matches(row: str, guide: SicoobTaxReturnGuide, form: str, day: date, amount: Decimal) -> bool:
    if (row[114:116] != "  " or guide.tax_code != form or not _positive_digits(guide.revenue_code)
            or guide.registration_type not in ("01", "02")
            or not valid_numeric_registration(guide.registration_number, cpf=guide.registration_type == "02")
            or guide.principal is None or guide.principal <= 0):
        return False
    if form == "17":
        components = (guide.other_entities, guide.monetary_update)
        controls = _valid_gps_competence(guide.period, day) and row[185:230] == " " * 45
    elif form == "16":
        period = _read_date(guide.period)
        components = (guide.penalty, guide.interest)
        controls = (guide.revenue_code != "6106" and _positive_digits(guide.reference or "")
                    and period is not None and guide.due_date is not None
                    and FIRST_BRL_DAY <= period <= day and FIRST_BRL_DAY <= guide.due_date
                    and period <= guide.due_date and row[212:230] == " " * 18)
    else:
        period = _read_date(guide.period)
        components = (guide.penalty, guide.interest)
        controls = (guide.revenue_code == "6106" and period is not None and FIRST_BRL_DAY <= period <= day
                    and guide.gross_revenue is not None and guide.gross_revenue > 0
                    and guide.percentage is not None and guide.percentage > 0 and row[209:230] == " " * 21)
    return controls and None not in components and guide.principal + sum(components) == amount


def _payment(group: list[str], form: str, candidate: bool, generated_on: date | None) -> SicoobTaxReturnPayment:
    row, *complements = group
    if form == "21":
        validate_darj_complement_order(complements)
    b = next((detail for detail in complements if detail[13] == "B"), None)
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    authentication = read_authentication(z, SicoobReturnAuthentication) if z is not None else None
    tax_complements = tuple(
        SicoobTaxReturnComplement(int(detail[8:13]), detail[14:], _occurrences(detail))
        for detail in complements if detail[13] == "W"
    )
    payer_reference, our_number, taxpayer_name = (
        row[start:end].rstrip(" ") for start, end in ((17, 37), (37, 57), (57, 87))
    )
    payment_date, payment_amount = _read_date(row[87:95]), _read_amount(row[95:110])
    darj = read_darj_return_guide(row) if form == "21" else None
    guide, occurrences, raw_occurrences = _guide(row, form, darj), _occurrences(row), row[230:]
    raw_z_occurrences = z[230:] if z is not None else None
    settled = (
        form != "21" and candidate and row[14:17] == "000" and _raw_occurrences_are_confirmed(raw_occurrences)
        and not tax_complements and z is not None and authentication is not None
        and aligned_identifier(payer_reference) and aligned_identifier(taxpayer_name)
        and payment_date is not None and generated_on is not None and FIRST_BRL_DAY <= payment_date <= generated_on
        and payment_amount is not None and payment_amount > 0
        and _guide_matches(row, guide, form, payment_date, payment_amount)
        and aligned_identifier(authentication.code) and aligned_identifier(authentication.protocol)
        and _raw_occurrences_are_blank_or_confirmed(raw_z_occurrences)
        and authentication.occurrences in ((), ("00",)) and z[103:230] == " " * 127
    )
    return SicoobTaxReturnPayment(
        int(row[8:13]), row[14:17], payer_reference, our_number, taxpayer_name, payment_date, payment_amount,
        guide, row[110:230], occurrences, tax_complements, authentication, settled,
        darj=darj, raw_b_complement=b, raw_occurrences=raw_occurrences, raw_z_occurrences=raw_z_occurrences,
    )


def _batch(number: int, rows: list[str], candidate: bool, *, origin: str,
           generated_on: date | None) -> SicoobTaxReturnBatch:
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    if (len(rows) < 3 or head[7:11] != "1C22" or form not in ("16", "17", "18", "21") or head[13:16] != "012"
            or (form == "21" and head[222:224] not in ("01", "02", "03"))
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicoob C/22 de tributos, formas 16/17/18/21, versão 012.")
    header_occurrences, trailer_occurrences = _occurrences(head), _occurrences(tail)
    raw_header_occurrences, raw_trailer_occurrences = head[230:], tail[230:]
    candidate = (
        candidate and head[16] == " " and head[17:102] == origin
        and head[222:224] in ("01", "  ") and head[224:230] == " " * 6
        and _raw_occurrences_are_blank_or_confirmed(raw_header_occurrences)
        and _raw_occurrences_are_blank_or_confirmed(raw_trailer_occurrences)
        and header_occurrences in ((), ("00",)) and trailer_occurrences in ((), ("00",))
        and tail[8:17] == " " * 9 and tail[41:230] == " " * 189
    )
    segments = "NBWZ" if form == "21" else "NWZ"
    payments = tuple(_payment(group, form, candidate, generated_on)
                     for group in _physical_groups(number, rows[1:-1], segments, repeatable=("W",)))
    total = _read_amount(tail[23:41])
    amounts = [payment.payment_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SicoobTaxReturnBatch(
        number, form, "012", head[18:32], head[32:52].rstrip(" "), head[52:72],
        header_occurrences, trailer_occurrences, total, payments,
        raw_header_occurrences=raw_header_occurrences, raw_trailer_occurrences=raw_trailer_occurrences,
        payment_indicator=head[222:224],
    )


def _fiscal_key(payment: SicoobTaxReturnPayment):
    guide = payment.guide
    return (guide.tax_code, guide.registration_type, guide.registration_number,
            guide.revenue_code.lstrip("0"), guide.period, guide.reference)


def parse_sicoob_tax_return(content: bytes, *, production: bool = False) -> SicoobTaxReturn:
    """Lê N1/N2/N3 e DARJ N8 Sicoob 087/012; N8 fica sempre em conferência."""
    sequence, generated_on, batches = _read_sicoob_return(
        content, production, _batch, "Esperado ao menos um lote Sicoob de tributos.",
    )
    if production:
        batches = unique_account_identities(batches, normalize=lambda value: value.lstrip(" ") or None)
        batches = _check_duplicate_keys(batches, lambda payment: payment.payer_reference.lstrip(" ") or None)
        batches = _check_duplicate_keys(batches, _fiscal_key)
    return SicoobTaxReturn("087", sequence, generated_on, batches)
