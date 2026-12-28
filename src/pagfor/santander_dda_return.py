"""Captura DDA Santander (retorno I/03/020, segmentos G, H e Y53)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _physical_groups, _read_amount, _read_decimal, _read_lots
from ._dda_shared import dda_g_fields, dda_h_fields
from .santander_account_return import _read_santander_file


@dataclass(frozen=True, slots=True)
class SantanderDdaReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class SantanderDdaReturnH:
    sequence: int
    movement: str
    guarantor: SantanderDdaReturnParty
    discount_two_code: str
    discount_two_date_raw: str
    discount_two_date: date | None
    discount_two_amount_raw: str
    discount_two_amount: Decimal | None
    discount_three_code: str
    discount_three_date_raw: str
    discount_three_date: date | None
    discount_three_amount_raw: str
    discount_three_amount: Decimal | None
    fine_code: str
    fine_starts_on_raw: str
    fine_starts_on: date | None
    fine_amount_raw: str
    fine_amount: Decimal | None
    allowance_amount_raw: str
    allowance_amount: Decimal | None
    message_one: str
    message_two: str


@dataclass(frozen=True, slots=True)
class SantanderDdaReturnY53:
    sequence: int
    movement: str
    payment_type: str
    payment_count_raw: str
    payment_count: int | None
    maximum_value_type: str
    maximum_value_raw: str
    maximum_value: Decimal | None
    minimum_value_type: str
    minimum_value_raw: str
    minimum_value: Decimal | None


@dataclass(frozen=True, slots=True)
class SantanderDdaReturnTitle:
    sequence: int
    movement: str
    barcode: str
    creditor: SantanderDdaReturnParty
    due_date_raw: str
    due_date: date | None
    nominal_amount_raw: str
    nominal_amount: Decimal | None
    currency_quantity_raw: str
    currency_quantity: Decimal | None
    currency_code: str
    document_number: str
    collecting_branch: str
    collecting_branch_digit: str
    collection_city: str
    wallet_code: str
    title_species: str
    issued_on_raw: str
    issued_on: date | None
    daily_interest_raw: str
    daily_interest: Decimal | None
    discount_one_code: str
    discount_one_date_raw: str
    discount_one_date: date | None
    discount_one_amount_raw: str
    discount_one_amount: Decimal | None
    protest_code: str
    protest_days: str
    deadline_date_raw: str
    deadline_date: date | None
    title_type: str
    h: SantanderDdaReturnH | None
    y53: SantanderDdaReturnY53 | None
    raw_segments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SantanderDdaReturnBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    debit_branch: str
    debit_branch_digit: str
    debit_account: str
    debit_account_digit: str
    company_name: str
    total_amount: Decimal
    titles: tuple[SantanderDdaReturnTitle, ...]


@dataclass(frozen=True, slots=True)
class SantanderDdaReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderDdaReturnBatch, ...]


def _h(record: str) -> SantanderDdaReturnH:
    if record[14] != " ":
        raise ValueError("Segmento H DDA Santander com preenchimento inválido na posição 15.")
    return SantanderDdaReturnH(**dda_h_fields(record, SantanderDdaReturnParty))


def _value_by_type(kind: str, raw: str) -> Decimal | None:
    if kind == "1":
        return _read_decimal(raw, 5)
    if kind == "2":
        return _read_decimal(raw, 2)
    return None


def _y53(record: str) -> SantanderDdaReturnY53:
    if record[14] != " " or record[17:19] != "53" or record[55:] != "0" * 185:
        raise ValueError("Segmento Y53 DDA Santander inválido.")
    count_raw = record[21:23]
    maximum_type, maximum_raw = record[23], record[24:39]
    minimum_type, minimum_raw = record[39], record[40:55]
    return SantanderDdaReturnY53(
        int(record[8:13]), record[15:17], record[19:21], count_raw,
        int(count_raw) if count_raw.isascii() and count_raw.isdigit() else None,
        maximum_type, maximum_raw, _value_by_type(maximum_type, maximum_raw),
        minimum_type, minimum_raw, _value_by_type(minimum_type, minimum_raw),
    )


def _title(group: list[str]) -> SantanderDdaReturnTitle:
    g, *supplements = group
    if g[14] != " ":
        raise ValueError("Segmento G DDA Santander com preenchimento inválido na posição 15.")
    h_row = next((row for row in supplements if row[13] == "H"), None)
    y_row = next((row for row in supplements if row[13] == "Y"), None)
    return SantanderDdaReturnTitle(
        **dda_g_fields(g, SantanderDdaReturnParty, variable_currency_scale=True), title_type=g[239],
        h=_h(h_row) if h_row else None, y53=_y53(y_row) if y_row else None, raw_segments=tuple(group),
    )


def _parse_batch(number: int, rows: list[str], _: bool) -> SantanderDdaReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1I03  020" or header[16] != " " or header[103:] != " " * 137
            or trailer[7] != "5" or trailer[8:17] != " " * 9 or trailer[17:23] != f"{len(rows):06d}"
            or trailer[41:59] != "0" * 18 or trailer[59:] != " " * 181):
        raise ValueError(f"Lote {number}: esperado retorno Santander DDA I/03/020 com contagem válida.")
    total = _read_amount(trailer[23:41])
    if total is None:
        raise ValueError(f"Lote {number}: total DDA Santander inválido.")
    titles = tuple(_title(group) for group in _physical_groups(number, rows[1:-1], ("G", "H", "Y")))
    real_amounts = tuple(title.nominal_amount for title in titles)
    if all(title.currency_code == "09" for title in titles) and None not in real_amounts and total != sum(real_amounts):
        raise ValueError(f"Lote {number}: total DDA Santander divergente.")
    return SantanderDdaReturnBatch(
        number, header[17], header[18:33], header[33:53].rstrip(" "), header[53:58], header[58],
        header[59:71], header[71], header[73:103].rstrip(" "), total, titles,
    )


def parse_santander_dda_return(content: bytes) -> SantanderDdaReturn:
    """Lê a captura DDA Santander para conferência, sem agendar ou baixar títulos."""
    rows, version, sequence, generated_on, occurrences, _ = _read_santander_file(content, False)
    header, trailer = rows[0], rows[-1]
    if (header[8:17] != " " * 9 or header[132:142] != " " * 10 or header[171:191] != " " * 20
            or header[211:230] != " " * 19 or trailer[8:17] != " " * 9 or trailer[29:] != " " * 211):
        raise ValueError("Esperado arquivo retorno DDA Santander com preenchimentos de controle válidos.")
    batches = _read_lots(rows, _parse_batch, False, "Esperado ao menos um lote de captura DDA Santander.")
    return SantanderDdaReturn(version, sequence, generated_on, occurrences, batches)
