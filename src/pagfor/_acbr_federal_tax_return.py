"""Leitura de tributos herdada do leitor CNAB-240 base do ACBr, para conferência."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturnBatch
from ._cnab240_return import (
    _occurrences,
    _physical_groups,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_lots,
    _read_rows,
)
from ._darj_return import DarjReturnGuide, read_darj_return_guide
from ._gare_sp_return import GareSpReturnGuide, read_gare_sp_return_guide
from ._tax_return import read_acbr_vehicle_tax_guide, read_federal_tax_guide


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturnVehicle:
    """Dados do veículo nos complementos N5/N6/N7 de compatibilidade ACBr."""

    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    payment_option: str
    withdrawal_option: str | None
    new_renavam: str


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturnGuide:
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
    gross_revenue: Decimal | None = None
    percentage: Decimal | None = None
    vehicle: AcbrFederalTaxReturnVehicle | None = None


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturnComplement:
    """Complemento B, W ou Z mantido físico, sem interpretar semântica bancária."""

    sequence: int
    segment: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturnPayment:
    sequence: int
    movement_type: str
    movement_code: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    guide: AcbrFederalTaxReturnGuide
    raw_guide: str
    occurrences: tuple[str, ...]
    raw_occurrences: str
    complements: tuple[AcbrFederalTaxReturnComplement, ...]
    is_settled: bool
    darj: DarjReturnGuide | None = field(default=None, kw_only=True)
    gare_sp: GareSpReturnGuide | None = field(default=None, kw_only=True)

    @property
    def movement(self) -> str:
        """Tipo e código de movimento nas posições 15–17 do registro N."""
        return self.movement_type + self.movement_code


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturnBatch(AccountReturnBatch):
    payments: tuple[AcbrFederalTaxReturnPayment, ...]
    raw_header_occurrences: str
    raw_trailer_occurrences: str
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class AcbrFederalTaxReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    raw_header_occurrences: str
    trailer_occurrences: tuple[str, ...]
    raw_trailer_occurrences: str
    batches: tuple[AcbrFederalTaxReturnBatch, ...]


@dataclass(frozen=True, slots=True)
class _Profile:
    bank_code: str
    bank_name: str
    file_version: str
    batch_version: str
    forms: tuple[str, ...]


_FEDERAL_FORMS = ("16", "17", "18")
_VEHICLE_FORMS = ("25", "26", "27")
_GARE_FORMS = ("22", "23", "24")
_DARJ_FORMS = ("21",)
_FORMS = _FEDERAL_FORMS + _VEHICLE_FORMS + _DARJ_FORMS + _GARE_FORMS

_CECRED = _Profile("085", "CECRED/Ailos", "088", "045", _FORMS)
_CRESOL = _Profile("133", "Cresol", "087", "012", _FORMS)
_HSBC = _Profile("269", "HSBC", "020", "020", _FORMS)
_SAFRA = _Profile("422", "Safra", "103", "000", _FORMS)
_UNICRED = _Profile("136", "Unicred Cooperativa", "103", "042", _FORMS)
_INTER = _Profile("077", "Inter", "103", "000", _FORMS)
_SICOOB_EXTRA = _Profile("756", "Sicoob compatibilidade ACBr", "087", "012", _GARE_FORMS + _VEHICLE_FORMS)
_BANRISUL_EXTRA = _Profile("041", "Banrisul compatibilidade ACBr", "107", "107", _GARE_FORMS + _VEHICLE_FORMS)
_SICREDI_HISTORICAL = _Profile("748", "Sicredi histórico", "082", "042", _FEDERAL_FORMS + _DARJ_FORMS + _VEHICLE_FORMS)


def _guide(row: str, form: str, darj: DarjReturnGuide | None = None,
           gare_sp: GareSpReturnGuide | None = None) -> AcbrFederalTaxReturnGuide:
    if form in _DARJ_FORMS:
        darj = darj or read_darj_return_guide(row)
        return AcbrFederalTaxReturnGuide(
            darj.revenue_code, darj.registration_type, darj.registration_number, "21", darj.period_or_installment,
            darj.principal_amount, due_date=darj.due_date, penalty=darj.penalty_amount,
            interest=darj.mora_amount, monetary_update=darj.monetary_update_amount,
        )
    if form in _FEDERAL_FORMS:
        return read_federal_tax_guide(row, form, AcbrFederalTaxReturnGuide)
    if form in _GARE_FORMS:
        gare_sp = gare_sp or read_gare_sp_return_guide(row)
        return AcbrFederalTaxReturnGuide(
            gare_sp.revenue_code, gare_sp.registration_type, gare_sp.registration_number, form,
            gare_sp.reference, gare_sp.revenue_amount, due_date=gare_sp.due_date,
            penalty=gare_sp.penalty_amount, interest=gare_sp.interest_amount,
        )
    return read_acbr_vehicle_tax_guide(
        row, form, AcbrFederalTaxReturnGuide, AcbrFederalTaxReturnVehicle,
    )


def _payment(group: list[str], form: str) -> AcbrFederalTaxReturnPayment:
    row, *complement_rows = group
    if form not in _DARJ_FORMS and row[132:134] != form:
        raise ValueError("Forma tributária do registro N diverge do cabeçalho do lote.")
    payer_reference, our_number, taxpayer_name = (
        row[start:end].rstrip(" ") for start, end in ((17, 37), (37, 57), (57, 87))
    )
    complements = tuple(
        AcbrFederalTaxReturnComplement(
            int(detail[8:13]), detail[13], detail[14:230], _occurrences(detail), detail[230:],
        )
        for detail in complement_rows
    )
    darj = read_darj_return_guide(row) if form in _DARJ_FORMS else None
    gare_sp = read_gare_sp_return_guide(row) if form in _GARE_FORMS else None
    return AcbrFederalTaxReturnPayment(
        int(row[8:13]), row[14], row[15:17], payer_reference, our_number, taxpayer_name,
        _read_date(row[87:95]), _read_amount(row[95:110]),
        _guide(row, form, darj, gare_sp), row[110:230],
        _occurrences(row), row[230:], complements, False, darj=darj, gare_sp=gare_sp,
    )


def _batch(number: int, rows: list[str], _processing: bool, *, profile: _Profile) -> AcbrFederalTaxReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (
        len(rows) < 3
        or header[7:11] != "1C22"
        or form not in profile.forms
        or header[13:16] != profile.batch_version
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(
            f"Lote {number}: esperado retorno {profile.bank_name} C/22 de tributos, "
            f"formas {'/'.join(profile.forms)}, versão {profile.batch_version}."
        )
    payments = tuple(
        _payment(group, form)
        for group in _physical_groups(number, rows[1:-1], ("N", "B", "W", "Z"), repeatable=("B", "W", "Z"))
    )
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um registro N tributário.")
    return AcbrFederalTaxReturnBatch(
        number, form, profile.batch_version, header[18:32], header[32:52], header[52:72],
        _occurrences(header), _occurrences(trailer), _read_amount(trailer[23:41]), payments,
        header[230:], trailer[230:],
        raw_header=header,
    )


def _parse(content: bytes, profile: _Profile) -> AcbrFederalTaxReturn:
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, profile.bank_code.encode(), profile.bank_name)
    if len(rows) < 2:
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (
        header[:8] != f"{profile.bank_code}00000"
        or trailer[:8] != f"{profile.bank_code}99999"
        or header[142] != "2"
        or header[163:166] != profile.file_version
        or not _positive_digits(sequence)
    ):
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    batches = _read_lots(
        rows, partial(_batch, profile=profile), False,
        f"Esperado ao menos um lote tributário {profile.bank_name}.",
    )
    return AcbrFederalTaxReturn(
        profile.bank_code, profile.file_version, int(sequence), _read_date(header[143:151]),
        _occurrences(header), header[230:], _occurrences(trailer), trailer[230:], batches,
    )


def parse_cecred_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1--N8 CECRED/Ailos 088/045 apenas para conferência."""
    return _parse(content, _CECRED)


def parse_cresol_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1--N8 Cresol 087/012 apenas para conferência."""
    return _parse(content, _CRESOL)


def parse_hsbc_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1--N8 HSBC 020/020 apenas para conferência."""
    return _parse(content, _HSBC)


def parse_safra_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1--N8 Safra 103/000 apenas para conferência."""
    return _parse(content, _SAFRA)


def parse_unicred_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1--N8 Unicred Cooperativa 103/042 apenas para conferência."""
    return _parse(content, _UNICRED)


def parse_inter_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1–N8 Inter 103/000 apenas para conferência."""
    return _parse(content, _INTER)


def parse_sicoob_acbr_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N4--N7 Sicoob 087/012 de compatibilidade, somente para conferência."""
    return _parse(content, _SICOOB_EXTRA)


def parse_banrisul_acbr_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N4--N7 Banrisul 107/107 de compatibilidade, somente para conferência."""
    return _parse(content, _BANRISUL_EXTRA)


def parse_sicredi_historical_tax_return(content: bytes) -> AcbrFederalTaxReturn:
    """Lê N1/N2/N3/N5/N6/N7/N8 Sicredi 082/042 somente para conferência; sem baixa automática."""
    return _parse(content, _SICREDI_HISTORICAL)
