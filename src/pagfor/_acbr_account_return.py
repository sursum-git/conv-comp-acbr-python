"""Leitura A/B/C/D/5/Z herdada do leitor CNAB-240 base do ACBr, para conferência."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturnBatch
from ._cnab240_return import (
    _occurrences,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_decimal,
    _read_lots,
    _read_rows,
)


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnComplement:
    """Complemento físico de A preservado sem semântica específica de banco."""

    sequence: int
    kind: str
    raw_fields: str
    occurrences: tuple[str, ...] | None
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class CecredAccountReturnInformationB:
    """Leitura estrutural opt-in do B da remessa ACBr; não confirma o leiaute de retorno."""

    sequence: int
    registration_type: str
    registration_number: str
    information_10: str
    information_11: str
    information_12: str
    government_unit_code: str
    ispb: str
    raw_record: str


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnBeneficiary:
    """Campos do B convencional que o leitor-base do ACBr reconhece."""

    sequence: int
    registration_type: str
    registration_number: str
    street: str
    address_number: str
    address_complement: str
    district: str
    city: str
    postal_code: str
    state: str
    due_date: date | None
    nominal_amount: Decimal | None
    rebate_amount: Decimal | None
    discount_amount: Decimal | None
    interest_amount: Decimal | None
    penalty_amount: Decimal | None
    document_code: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnRetention:
    """Campos do C de retenções e conta substituta lidos pelo leitor-base."""

    sequence: int
    income_tax: Decimal | None
    service_tax: Decimal | None
    iof: Decimal | None
    deductions: Decimal | None
    additions: Decimal | None
    replacement_branch: str
    replacement_branch_digit: str
    replacement_account_number: str
    replacement_account_digit: str
    replacement_account_check_digit: str
    social_security: Decimal | None
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str

    @property
    def replacement_account(self) -> str:
        """Número da conta substituta, sem agência e dígitos."""
        return self.replacement_account_number

    @property
    def credited_payment_account(self) -> str:
        """C.128–147 do formato genérico ACBr; confirme o significado com o banco."""
        return self.raw_fields[113:133].rstrip(" ")


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnAuthentication:
    sequence: int
    code: str
    reference: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnPayment:
    sequence: int
    movement: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    payer_reference: str
    scheduled_date: date | None
    currency_code: str
    currency_quantity: Decimal | None
    scheduled_amount: Decimal | None
    our_number: str
    effective_date: date | None
    effective_amount: Decimal | None
    additional_information: str
    document_purpose: str
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_a: str
    raw_occurrences: str
    complements: tuple[AcbrAccountReturnComplement, ...]
    beneficiaries: tuple[AcbrAccountReturnBeneficiary, ...]
    retentions: tuple[AcbrAccountReturnRetention, ...]
    authentications: tuple[AcbrAccountReturnAuthentication, ...]
    is_settled: bool
    cecred_information_b: tuple[CecredAccountReturnInformationB, ...] = ()


@dataclass(frozen=True, slots=True)
class AcbrAccountReturnBatch(AccountReturnBatch):
    payments: tuple[AcbrAccountReturnPayment, ...]
    raw_header_occurrences: str
    raw_trailer_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrAccountReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    raw_header_occurrences: str
    trailer_occurrences: tuple[str, ...]
    raw_trailer_occurrences: str
    batches: tuple[AcbrAccountReturnBatch, ...]


@dataclass(frozen=True, slots=True)
class _Profile:
    bank_code: str
    bank_name: str
    file_version: str
    forms: tuple[str, ...]
    batch_version: str
    beneficiary_name_length: int = 20
    b_has_occurrences: bool = True
    b_information_layout: bool = False


_CECRED = _Profile("085", "CECRED/Ailos", "088", ("01", "03", "41", "45"), "045")
_CRESOL = _Profile("133", "Cresol", "087", ("01", "03", "41"), "045")
_SAFRA = _Profile("422", "Safra", "103", ("01", "03"), "000")
_INTER_LEGACY = _Profile("077", "Inter legado", "103", ("01", "03"), "000")
_SICREDI_LEGACY = _Profile("748", "Sicredi legado", "082", ("01", "03", "10", "41", "45"), "042", 30, False)
_COMPLEMENTS = frozenset(("B", "C", "D", "5", "Z"))


def _groups(number: int, details: list[str]):
    """Agrupa A e complementos na ordem física permissiva do leitor-base ACBr."""
    group: list[str] = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        kind = row[13]
        if kind == "A":
            if group:
                yield group
            group = [row]
        elif group and kind in _COMPLEMENTS:
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {kind!r} sem A principal ou não suportado.")
    if group:
        yield group


def _complement(row: str, profile: _Profile, *, information_b: bool = False) -> AcbrAccountReturnComplement:
    return AcbrAccountReturnComplement(
        int(row[8:13]), row[13], row[14:230],
        (None if information_b else ()) if row[13] == "B" and (information_b or not profile.b_has_occurrences)
        else _occurrences(row), row[230:],
    )


def _beneficiary(row: str, profile: _Profile) -> AcbrAccountReturnBeneficiary | None:
    """O leitor Delphi ignora B quando há iniciação Pix nas posições 15–16."""
    if row[14:16].strip():
        return None
    return _read_conventional_b(row, b_has_occurrences=profile.b_has_occurrences)


def _read_conventional_b(row: str, *, b_has_occurrences: bool) -> AcbrAccountReturnBeneficiary:
    """Lê campos comuns do B convencional sem assumir semântica dos últimos bytes."""
    return AcbrAccountReturnBeneficiary(
        int(row[8:13]), row[17], row[18:32].rstrip(" "), row[32:62].rstrip(" "),
        row[62:67].rstrip(" "), row[67:82].rstrip(" "), row[82:97].rstrip(" "),
        row[97:117].rstrip(" "), row[117:125], row[125:127].rstrip(" "), _read_date(row[127:135]),
        _read_amount(row[135:150]), _read_amount(row[150:165]), _read_amount(row[165:180]),
        _read_amount(row[180:195]), _read_amount(row[195:210]), row[210:225].rstrip(" "),
        row[14:230], _occurrences(row) if b_has_occurrences else (), row[230:],
    )


def _retention(row: str) -> AcbrAccountReturnRetention:
    return AcbrAccountReturnRetention(
        int(row[8:13]), _read_amount(row[17:32]), _read_amount(row[32:47]), _read_amount(row[47:62]),
        _read_amount(row[62:77]), _read_amount(row[77:92]), row[92:97], row[97], row[98:110], row[110],
        row[111], _read_amount(row[112:127]), row[14:230], _occurrences(row), row[230:],
    )


def _authentication(row: str) -> AcbrAccountReturnAuthentication:
    return AcbrAccountReturnAuthentication(
        int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "), row[103:230],
        _occurrences(row), row[230:],
    )


def _information_b(row: str) -> CecredAccountReturnInformationB:
    return CecredAccountReturnInformationB(
        int(row[8:13]), row[17], row[18:32], row[32:67].rstrip(" "), row[67:127].rstrip(" "),
        row[127:226].rstrip(" "), row[226:232], row[232:240], row,
    )


def _payment(group: list[str], profile: _Profile, form: str) -> AcbrAccountReturnPayment:
    row, *detail_rows = group
    information_b = profile.b_information_layout and form in ("01", "03", "41")
    complements = tuple(_complement(detail, profile, information_b=information_b) for detail in detail_rows)
    beneficiaries = tuple(
        beneficiary for detail in detail_rows if detail[13] == "B" and not information_b
        if (beneficiary := _beneficiary(detail, profile)) is not None
    )
    retentions = tuple(_retention(detail) for detail in detail_rows if detail[13] == "C")
    authentications = tuple(_authentication(detail) for detail in detail_rows if detail[13] == "Z")
    return AcbrAccountReturnPayment(
        int(row[8:13]), row[14:17], row[17:20], row[20:23], row[23:43],
        row[43:43 + profile.beneficiary_name_length].rstrip(" "),
        row[73:93].rstrip(" "), _read_date(row[93:101]), row[101:104].rstrip(" "),
        _read_decimal(row[104:119], 5), _read_amount(row[119:134]), row[134:154].rstrip(" "),
        _read_date(row[154:162]), _read_amount(row[162:177]), row[177:217].rstrip(" "), row[217:219],
        row[219:230], _occurrences(row), row[17:230], row[230:], complements,
        beneficiaries, retentions, authentications, False,
        tuple(_information_b(detail) for detail in detail_rows if detail[13] == "B") if information_b else (),
    )


def _batch(number: int, rows: list[str], _processing: bool, *, profile: _Profile) -> AcbrAccountReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (
        len(rows) < 3
        or header[7:11] != "1C20"
        or form not in profile.forms
        or header[13:16] != profile.batch_version
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(
            f"Lote {number}: esperado retorno {profile.bank_name} C/20 de pagamentos em conta "
            "nas formas e versões compatíveis."
        )
    payments = tuple(_payment(group, profile, form) for group in _groups(number, rows[1:-1]))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento A de pagamento em conta.")
    return AcbrAccountReturnBatch(
        number, form, profile.batch_version, header[18:32], header[32:52], header[52:72],
        _occurrences(header), _occurrences(trailer), _read_amount(trailer[23:41]), payments,
        header[230:], trailer[230:],
    )


def _parse(content: bytes, profile: _Profile) -> AcbrAccountReturn:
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
        f"Esperado ao menos um lote de pagamentos em conta {profile.bank_name}.",
    )
    return AcbrAccountReturn(
        profile.bank_code, profile.file_version, int(sequence), _read_date(header[143:151]),
        _occurrences(header), header[230:], _occurrences(trailer), trailer[230:], batches,
    )


def parse_cecred_account_return(content: bytes, *, b_layout: str = "conventional") -> AcbrAccountReturn:
    """Lê retornos 088/045 para conferência; B ACBr informativo exige opção explícita."""
    if b_layout not in ("conventional", "acbr_information"):
        raise ValueError("Informe b_layout como conventional ou acbr_information.")
    return _parse(content, replace(_CECRED, b_information_layout=b_layout == "acbr_information"))


def parse_cresol_account_return(content: bytes) -> AcbrAccountReturn:
    """Lê A/B/C/D/5/Z Cresol 087/045 apenas para conferência."""
    return _parse(content, _CRESOL)


def parse_safra_account_return(content: bytes) -> AcbrAccountReturn:
    """Lê A/B/C/D/5/Z Safra 103/000 apenas para conferência."""
    return _parse(content, _SAFRA)


def parse_inter_legacy_account_return(content: bytes) -> AcbrAccountReturn:
    """Lê A/B/C/D/5/Z Inter legado 103/000 para conferência, sem baixa."""
    return _parse(content, _INTER_LEGACY)


def parse_sicredi_legacy_account_return(content: bytes) -> AcbrAccountReturn:
    """Lê A/B/C/Z Sicredi 082/042 estruturalmente, sem determinar baixa."""
    return _parse(content, _SICREDI_LEGACY)
