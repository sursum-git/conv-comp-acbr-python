"""Retorno Caixa CNAB 240 de tributos e perfis estruturais ACBr."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import identifiable_text
from ._cnab240_return import (
    _RAW_OCCURRENCES_BLANK, _check_duplicate_keys, _occurrences, _physical_groups,
    _raw_occurrences_are_blank_or_confirmed, _raw_occurrences_are_confirmed, _read_amount, _read_date,
)
from ._collection_barcode import FIRST_BRL_DAY
from ._darj_return import DarjReturnGuide, read_darj_return_guide
from ._gare_sp_return import GareSpReturnGuide, read_gare_sp_return_guide
from ._tax_return import read_acbr_vehicle_tax_guide, read_federal_tax_guide, valid_numeric_registration
from .caixa_account_return import (
    CaixaReturnAuthentication, _digits, _file_matches_payment_profile, _positive, _read_authentication,
    _read_caixa_return, _valid_authentication, _valid_batch_controls, _without_duplicate_receipts,
)


_NO_OCCURRENCES = _RAW_OCCURRENCES_BLANK
_FEDERAL_FORMS = ("16", "17")
_MANUAL_FEDERAL_FORMS = ("18",)
_DARJ_FORMS = ("21",)
_GARE_FORMS = ("22", "23", "24")
_VEHICLE_FORMS = ("25", "26", "27")


@dataclass(frozen=True, slots=True)
class CaixaTaxReturnVehicle:
    """Dados de veículo preservados nos retornos N5, N6 e N7 do perfil ACBr."""

    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    payment_option: str
    withdrawal_option: str | None
    new_renavam: str


@dataclass(frozen=True, slots=True)
class CaixaTaxReturnGuide:
    revenue_code: str
    registration_type: str
    registration_number: str
    tax_code: str
    period: str | None
    principal: Decimal | None
    reference: str | None = None
    due_date: date | None = None
    penalty: Decimal | None = None
    interest: Decimal | None = None
    other_entities: Decimal | None = None
    monetary_update: Decimal | None = None
    vehicle: CaixaTaxReturnVehicle | None = None
    gross_revenue: Decimal | None = field(default=None, kw_only=True)
    percentage: Decimal | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class CaixaTaxReturnPayment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    guide: CaixaTaxReturnGuide | None
    raw_guide: str
    occurrences: tuple[str, ...]
    authentication: CaixaReturnAuthentication | None
    is_settled: bool
    raw_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    darj: DarjReturnGuide | None = field(default=None, kw_only=True)
    gare_sp: GareSpReturnGuide | None = field(default=None, kw_only=True)
    raw_w_complements: tuple[str, ...] = field(default=(), kw_only=True)


@dataclass(frozen=True, slots=True)
class CaixaTaxReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[CaixaTaxReturnPayment, ...]
    raw_header_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)
    raw_trailer_occurrences: str = field(default=_NO_OCCURRENCES, kw_only=True)


@dataclass(frozen=True, slots=True)
class CaixaTaxReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaTaxReturnBatch, ...]


def _guide(row: str, form: str) -> CaixaTaxReturnGuide | None:
    if form in _DARJ_FORMS:
        return None
    if form in _FEDERAL_FORMS and row[132:134] != form:
        # Uma divergência não permite escolher com segurança qual dos dois
        # leiautes descreve o restante do registro; preserve apenas o bruto.
        return None
    if form in _MANUAL_FEDERAL_FORMS:
        return replace(read_federal_tax_guide(row, form, CaixaTaxReturnGuide), revenue_code=row[110:116])
    if form in _GARE_FORMS:
        return None
    if form in _VEHICLE_FORMS:
        return read_acbr_vehicle_tax_guide(row, form, CaixaTaxReturnGuide, CaixaTaxReturnVehicle)
    identity = (row[110:116], row[116:118], row[118:132], row[132:134])
    if form == "17":
        return CaixaTaxReturnGuide(*identity, row[134:140], _read_amount(row[140:155]),
                                   other_entities=_read_amount(row[155:170]), monetary_update=_read_amount(row[170:185]))
    return CaixaTaxReturnGuide(*identity, row[134:142], _read_amount(row[159:174]), reference=row[142:159],
                               due_date=_read_date(row[204:212]), penalty=_read_amount(row[174:189]),
                               interest=_read_amount(row[189:204]))


def _guide_matches(row: str, guide: CaixaTaxReturnGuide, form: str, day: date, amount: Decimal) -> bool:
    revenue = guide.revenue_code[2:]
    if (guide.tax_code != form or guide.revenue_code[:2] != "  " or not _positive(revenue)
            or guide.registration_type not in ("01", "02")
            or not valid_numeric_registration(guide.registration_number, cpf=guide.registration_type == "02")
            or guide.principal is None or guide.principal <= 0):
        return False
    if form == "17":
        period = _read_date("01" + guide.period)
        components = (guide.other_entities, guide.monetary_update)
        controls = row[185:230] == " " * 45
    else:
        period = _read_date(guide.period)
        components = (guide.penalty, guide.interest)
        controls = (revenue != "6106" and _digits(row[142:159]) and row[212:230] == " " * 18
                    and period is not None and guide.due_date is not None and period <= guide.due_date)
    return (controls and period is not None and FIRST_BRL_DAY <= period <= day
            and None not in components and guide.principal + sum(components) == amount)


def _payment(group: list[str], form: str, candidate: bool, generated_on: date | None) -> CaixaTaxReturnPayment:
    row, *complements = group
    if form in _MANUAL_FEDERAL_FORMS and row[132:134] != form:
        raise ValueError("Forma tributária do registro N diverge do cabeçalho do lote Caixa.")
    if form in _VEHICLE_FORMS and row[132:134] != form:
        raise ValueError("Forma tributária veicular do registro N diverge do cabeçalho do lote Caixa.")
    w_complements = tuple(item for item in complements if item[13] == "W")
    z = next((item for item in complements if item[13] == "Z"), None)
    authentication = _read_authentication(z) if z is not None else None
    payer_reference, our_number, taxpayer_name = (row[start:end].rstrip(" ") for start, end in ((17, 37), (37, 57), (57, 87)))
    day, amount = _read_date(row[87:95]), _read_amount(row[95:110])
    guide, codes = _guide(row, form), _occurrences(row)
    raw_occurrences = row[230:]
    settled = (form in _FEDERAL_FORMS and candidate and not w_complements and guide is not None and row[14:17] == "000"
               and _raw_occurrences_are_confirmed(raw_occurrences)
               and _positive(payer_reference) and not our_number and identifiable_text(taxpayer_name)
               and day is not None and generated_on is not None and FIRST_BRL_DAY <= day <= generated_on
               and amount is not None and amount > 0 and _guide_matches(row, guide, form, day, amount)
               and authentication is not None and _valid_authentication(authentication))
    return CaixaTaxReturnPayment(int(row[8:13]), row[14:17], payer_reference, our_number, taxpayer_name,
                                 day, amount, guide, row[110:230], codes, authentication, settled,
                                 raw_occurrences=raw_occurrences,
                                 darj=read_darj_return_guide(row) if form in _DARJ_FORMS else None,
                                 gare_sp=read_gare_sp_return_guide(row) if form in _GARE_FORMS else None,
                                 raw_w_complements=w_complements)


def _batch(number: int, rows: list[str], candidate: bool, *, generated_on: date | None,
           file_header: str, acbr_w_compatibility: bool = False) -> CaixaTaxReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    manual_gare = form in _GARE_FORMS
    vehicle = form in _VEHICLE_FORMS
    if (len(rows) < 3 or header[7:11] != "1C22" or form not in _FEDERAL_FORMS + _MANUAL_FEDERAL_FORMS + _DARJ_FORMS + _GARE_FORMS + _VEHICLE_FORMS
            or header[13:16] != "041"
            or header[38:40] != "01" or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Caixa C/22 de tributos 16/17/18/21, N4 ou N5--N7, versão 041.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    raw_header_occurrences, raw_trailer_occurrences = header[230:], trailer[230:]
    hour = file_header[151:157]
    candidate = (candidate and _file_matches_payment_profile(file_header)
                 and _raw_occurrences_are_blank_or_confirmed(raw_header_occurrences)
                 and _raw_occurrences_are_blank_or_confirmed(raw_trailer_occurrences)
                 and _digits(hour) and hour[:2] < "24" and hour[2:4] < "60" and hour[4:6] < "60"
                 and _valid_batch_controls(header, trailer, file_header, header_codes + trailer_codes))
    segments = "NWZ" if acbr_w_compatibility else "N" if manual_gare or vehicle or form in _DARJ_FORMS else "NZ"
    groups = tuple(_physical_groups(number, rows[1:-1], segments, repeatable=("W",)))
    if manual_gare and any(group[0][132:134] != form for group in groups):
        raise ValueError(f"Lote {number}: esperado N4 GARE-SP da mesma forma do lote Caixa.")
    payments = tuple(_payment(group, form, candidate and not manual_gare and not vehicle, generated_on) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = [payment.payment_amount for payment in payments if payment.movement == "000"]
    if None in amounts or total != sum(amounts) or any(payment.movement not in ("000", "900") for payment in payments):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return CaixaTaxReturnBatch(number, form, header[18:32], header[32:44], header[52:72],
                                header_codes, trailer_codes, total, payments,
                                raw_header_occurrences=raw_header_occurrences, raw_trailer_occurrences=raw_trailer_occurrences)


def _reference_key(batch: CaixaTaxReturnBatch, payment: CaixaTaxReturnPayment) -> tuple[str, str, date | None]:
    return batch.agreement_code, payment.payer_reference.lstrip("0"), payment.payment_date


def _fiscal_key(payment: CaixaTaxReturnPayment) -> tuple[str, str, str, str, str, str | None] | None:
    guide = payment.guide
    if guide is None:
        return None
    revenue = guide.revenue_code.strip(" ")
    if not _positive(revenue):
        return None
    if guide.tax_code == "16":
        if not _positive(guide.reference or ""):
            return None
    elif guide.tax_code != "17":
        return None
    return (guide.tax_code, guide.registration_type, guide.registration_number, revenue.lstrip("0"),
            guide.period, guide.reference)


def parse_caixa_tax_return(content: bytes, *, production: bool = False,
                           acbr_w_compatibility: bool = False) -> CaixaTaxReturn:
    """Lê tributos Caixa; o W opt-in de compatibilidade ACBr fica para conferência."""
    if not isinstance(acbr_w_compatibility, bool):
        raise TypeError("Informe acbr_w_compatibility como booleano.")
    version, sequence, generated_on, environment, candidate, batches = _read_caixa_return(
        content, production, partial(_batch, acbr_w_compatibility=acbr_w_compatibility),
        "Esperado ao menos um lote Caixa de tributos sem código de barras.",
    )
    if candidate:
        batches = _without_duplicate_receipts(batches, _reference_key)
        batches = _check_duplicate_keys(batches, _fiscal_key)
    return CaixaTaxReturn(version, sequence, generated_on, environment, batches)
