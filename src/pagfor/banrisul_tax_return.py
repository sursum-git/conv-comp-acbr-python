"""Retorno BanriPag de tributos para conferência manual."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from ._account_return import AccountReturnBatch
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from ._darj_return import DarjReturnGuide, read_darj_return_guide
from ._tax_return import read_federal_tax_guide
from .banrisul_account_return import BanrisulReturnAuthentication, _read_authentication, _read_banripag_return


@dataclass(frozen=True, slots=True)
class BanrisulTaxReturnGuide:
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
class BanrisulTaxReturnComplement:
    sequence: int
    raw_fields: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BanrisulTaxReturnPayment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    guide: BanrisulTaxReturnGuide
    raw_guide: str
    occurrences: tuple[str, ...]
    raw_occurrences: str
    tax_complements: tuple[BanrisulTaxReturnComplement, ...]
    authentication: BanrisulReturnAuthentication | None
    raw_z_occurrences: str | None
    is_settled: bool
    darj: DarjReturnGuide | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class BanrisulTaxReturnBatch(AccountReturnBatch):
    payments: tuple[BanrisulTaxReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BanrisulTaxReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    bank_message: str
    header_occurrences: tuple[str, ...]
    batches: tuple[BanrisulTaxReturnBatch, ...]


def _payment(group: list[str], form: str) -> BanrisulTaxReturnPayment:
    row, *complements = group
    if form in ("16", "17", "18") and row[132:134] != form:
        raise ValueError("Forma tributária do registro N diverge do cabeçalho do lote.")
    z = next((detail for detail in complements if detail[13] == "Z"), None)
    tax_complements = tuple(
        BanrisulTaxReturnComplement(int(detail[8:13]), detail[14:], _occurrences(detail))
        for detail in complements if detail[13] == "W"
    )
    payer_reference, our_number, taxpayer_name = (
        row[start:end].rstrip(" ") for start, end in ((17, 37), (37, 57), (57, 87))
    )
    darj = read_darj_return_guide(row) if form == "21" else None
    if darj is None:
        guide = read_federal_tax_guide(row, form, BanrisulTaxReturnGuide)
        # O campo N1–N3 ocupa seis posições; mantenha a saída anterior quando
        # as duas últimas forem a reserva em branco das remessas existentes.
        if form in ("16", "17", "18") and row[114:116] != "  ":
            guide = replace(guide, revenue_code=row[110:116].rstrip(" "))
    else:
        guide = BanrisulTaxReturnGuide(
            darj.revenue_code, darj.registration_type, darj.registration_number, "21",
            darj.period_or_installment, darj.principal_amount, due_date=darj.due_date,
            penalty=darj.penalty_amount, interest=darj.mora_amount, monetary_update=darj.monetary_update_amount,
        )
    return BanrisulTaxReturnPayment(
        int(row[8:13]), row[14:17], payer_reference, our_number, taxpayer_name,
        _read_date(row[87:95]), _read_amount(row[95:110]),
        guide, row[110:230],
        _occurrences(row), row[230:], tax_complements, _read_authentication(z) if z else None,
        z[230:] if z else None, False, darj=darj,
    )


def _batch(number: int, rows: list[str], _confirmed: bool, *, origin: str,
           generated: date | None) -> BanrisulTaxReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    version = header[13:16]
    allowed = (form in ("16", "17", "18") and version == "012") or (form == "21" and version == "107")
    if (len(rows) < 3 or header[7:11] != "1C22" or not allowed
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno BanriPag C/22 de tributos 16/17/18 versão 012 ou DARJ 21 versão 107.")
    payments = tuple(_payment(group, form) for group in _physical_groups(number, rows[1:-1], "NWZ", repeatable=("W",)))
    return BanrisulTaxReturnBatch(
        number, form, version, header[18:32], header[32:38], header[52:72], _occurrences(header),
        _occurrences(trailer), _read_amount(trailer[23:41]), payments,
    )


def parse_banrisul_tax_return(content: bytes) -> BanrisulTaxReturn:
    """Lê N1/N2/N3 107/012 e N8 107/107 para conferência manual."""
    version, sequence, generated, message, codes, _confirmed, batches = _read_banripag_return(
        content, False, False, _batch,
    )
    return BanrisulTaxReturn(version, sequence, generated, message, codes, batches)
