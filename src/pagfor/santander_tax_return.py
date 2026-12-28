"""Retorno Santander de tributos sem código de barras (N/B/W/Z)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._account_return import (
    AccountReturn, AccountReturnBatch, aligned_identifier, read_authentication, unique_account_identities,
)
from ._cnab240_return import (
    _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date, _read_decimal,
)
from ._collection_barcode import FIRST_BRL_DAY
from ._darj_return import DarjReturnGuide, read_darj_return_guide, validate_darj_complement_order
from ._gare_sp_return import GareSpReturnGuide, read_gare_sp_return_guide
from ._santander_financial_return import batch_controls, check_total, read_financial_return, valid_receipt
from ._tax_return import valid_numeric_registration
from .santander_account_return import SantanderReturnAuthentication


_FEDERAL_FORMS = ("16", "17", "18")
_GARE_FORMS = ("22", "23", "24")
_VEHICLE_FORMS = ("25", "26", "27")
_DARJ_FORMS = ("21",)
_MANUAL_ONLY_FORMS = ("18",) + _GARE_FORMS + _DARJ_FORMS


@dataclass(frozen=True, slots=True)
class SantanderTaxReturnVehicle:
    exercise: str
    renavam: str
    new_renavam: str
    state: str
    municipality_code: str
    plate: str
    payment_option: str
    crlv_delivery: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class SantanderTaxReturnPayment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    tax_type: str
    revenue_code: str
    taxpayer_document_type: str
    taxpayer_document: str
    tax_period: date | None
    competence: str | None
    tax_reference: str | None
    due_date: date | None
    tax_amounts: tuple[Decimal | None, ...]
    vehicle: SantanderTaxReturnVehicle | None
    raw_tax_data: str
    occurrences: tuple[str, ...]
    raw_b_complement: str | None
    raw_w_complements: tuple[str, ...]
    authentication: SantanderReturnAuthentication | None
    is_settled: bool
    gross_revenue: Decimal | None = None
    percentage: Decimal | None = None
    darj: DarjReturnGuide | None = None
    gare_sp: GareSpReturnGuide | None = None


@dataclass(frozen=True, slots=True)
class SantanderTaxReturnBatch(AccountReturnBatch):
    service: str
    debit_notice: str
    payments: tuple[SantanderTaxReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SantanderTaxReturn(AccountReturn):
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderTaxReturnBatch, ...]


def _read_vehicle(row: str, tax_type: str) -> SantanderTaxReturnVehicle:
    licensing = tax_type == "26"
    renavam_start = 163 if licensing else 162
    return SantanderTaxReturnVehicle(row[134:138], row[138:147], row[renavam_start:renavam_start + 12],
                                     row[147:149], row[149:154], row[154:161], row[161],
                                     row[162] if licensing else None)


def _payment(group: list[str], form: str, confirmed: bool, generated: date | None) -> SantanderTaxReturnPayment:
    row, *complements = group
    if form == "21":
        validate_darj_complement_order(complements)
    b = [detail for detail in complements if detail[13] == "B"]
    if len(b) > 1:
        raise ValueError("Complemento B repetido no retorno de tributos Santander.")
    w = tuple(detail for detail in complements if detail[13] == "W")
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    auth = read_authentication(z, SantanderReturnAuthentication) if z else None
    payer, ours, name = (field.rstrip(" ") for field in (row[17:37], row[37:57], row[57:87]))
    payment_date, amount = _read_date(row[87:95]), _read_amount(row[95:110])
    revenue, kind, document = row[110:116], row[116:118], row[118:132]
    tax_type = form if form == "21" else row[132:134]
    codes = _occurrences(row)
    period = competence = reference = due = vehicle = gross_revenue = percentage = None
    amounts = ()
    darj = None
    identified = False
    if form == "21":
        darj = read_darj_return_guide(row)
        due = darj.due_date
        amounts = (
            darj.principal_amount, darj.monetary_update_amount, darj.mora_amount, darj.penalty_amount,
        )
    elif tax_type == "16":
        period, due = _read_date(row[134:142]), _read_date(row[204:212])
        reference = row[142:159]
        amounts = tuple(_read_amount(row[start:start + 15]) for start in (159, 174, 189))
        identified = (period is not None and due is not None and payment_date is not None
                      and FIRST_BRL_DAY <= period <= min(due, payment_date) and _positive_digits(reference)
                      and row[212:230] == " " * 18)
    elif tax_type == "17":
        competence = row[134:140]
        month = _read_date("01" + competence)
        amounts = tuple(_read_amount(row[start:start + 15]) for start in (140, 155, 170))
        identified = (month is not None and payment_date is not None and FIRST_BRL_DAY <= month <= payment_date
                      and row[185:230] == " " * 45)
    elif tax_type == "18":
        period = _read_date(row[134:142])
        gross_revenue, percentage = _read_amount(row[142:157]), _read_decimal(row[157:164], 2)
        amounts = tuple(_read_amount(row[start:start + 15]) for start in (164, 179, 194))
        identified = (period is not None and gross_revenue is not None and percentage is not None
                      and None not in amounts and row[209:230] == " " * 21)
    elif tax_type in _VEHICLE_FORMS:
        vehicle = _read_vehicle(row, tax_type)

    # N003 do Santander atribui 01 a CPF e 02 a CNPJ.
    taxpayer_valid = kind in ("01", "02") and valid_numeric_registration(document, cpf=kind == "01")
    settled = (confirmed and tax_type not in _MANUAL_ONLY_FORMS and tax_type == form and identified and not b and not w
               and row[14:17] == "000" and codes == ("00",) and aligned_identifier(payer) and aligned_identifier(ours)
               and aligned_identifier(name) and _positive_digits(revenue.rstrip(" ")) and taxpayer_valid
               and generated is not None and payment_date is not None and FIRST_BRL_DAY <= payment_date <= generated
               and None not in amounts and amounts[0] > 0 and amount == sum(amounts) and valid_receipt(auth, z))
    return SantanderTaxReturnPayment(
        sequence=int(row[8:13]), movement=row[14:17], payer_reference=payer, our_number=ours, taxpayer_name=name,
        payment_date=payment_date, payment_amount=amount, tax_type=tax_type, revenue_code=revenue,
        taxpayer_document_type=kind, taxpayer_document=document, tax_period=period, competence=competence,
        tax_reference=reference, due_date=due, tax_amounts=amounts, vehicle=vehicle, raw_tax_data=row[110:230],
        occurrences=codes, raw_b_complement=b[0] if b else None, raw_w_complements=w, authentication=auth, is_settled=settled,
        gross_revenue=gross_revenue, percentage=percentage, darj=darj,
        gare_sp=read_gare_sp_return_guide(row) if form in _GARE_FORMS and tax_type == form else None,
    )


def _segment(row: str) -> str:
    return "auxiliar" if row[13] in ("B", "W") else row[13]


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None) -> SantanderTaxReturnBatch:
    head, tail = rows[0], rows[-1]
    service, form, version = head[9:11], head[11:13], head[13:16]
    allowed = _FEDERAL_FORMS + _DARJ_FORMS + _GARE_FORMS + _VEHICLE_FORMS if service == "22" else _VEHICLE_FORMS if service == "14" else ()
    if (len(rows) < 3 or head[7:9] != "1C" or form not in allowed or version not in ("010", "030")
            or (form in _MANUAL_ONLY_FORMS and version != "030")
            or (form == "21" and head[222:224] != "  ")
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander de tributos sem código de barras.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = confirmed and service == "22" and version == "030" and batch_controls(head, tail, origin, head_codes, tail_codes)
    groups = _physical_groups(number, rows[1:-1], ("N", "auxiliar", "Z"), identify=_segment, repeatable=("auxiliar",))
    items = tuple(_payment(group, form, confirmed, generated) for group in groups)
    total = _read_amount(tail[23:41])
    return SantanderTaxReturnBatch(number, form, version, head[18:32], head[32:52], head[52:72], head_codes, tail_codes,
                                   total, service, tail[59:65], check_total(items, total))


def _federal_commitment(item: SantanderTaxReturnPayment):
    if item.tax_type in _FEDERAL_FORMS:
        return (item.tax_type, item.taxpayer_document_type, item.taxpayer_document, item.revenue_code,
                item.tax_period, item.competence, item.tax_reference)
    return None


def parse_santander_tax_return(content: bytes, *, production: bool = False) -> SantanderTaxReturn:
    """Lê tributos Santander sem barras; DARJ N8 060/C/22/21/030 fica em conferência."""
    version, sequence, generated, codes, batches = read_financial_return(
        content, production, _batch, "Esperado ao menos um lote de tributos sem código de barras Santander.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, lambda item: item.payer_reference.lstrip(" "))
    return SantanderTaxReturn(version, sequence, generated, codes, _check_duplicate_keys(batches, _federal_commitment))
