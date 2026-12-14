"""Captura DDA Bradesco (retorno Multipag I/03/022)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date, _read_decimal, _read_lots
from .bradesco_account_return import _read_multipag_rows


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnPayer:
    registration_type: str
    registration_number: str
    name: str
    address: str
    neighborhood: str
    postal_code: str
    postal_suffix: str
    city: str
    state: str


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnH:
    sequence: int
    movement: str
    guarantor: BradescoDdaReturnParty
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
    our_number: str
    reserved_bank: str
    message: str


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnY03:
    sequence: int
    movement: str
    payer: BradescoDdaReturnPayer


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnTitle:
    sequence: int
    movement: str
    barcode: str
    beneficiary: BradescoDdaReturnParty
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
    h: BradescoDdaReturnH | None
    y03: BradescoDdaReturnY03 | None
    raw_segments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BradescoDdaReturnBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    debit_branch: str
    debit_branch_digit: str
    debit_account: str
    debit_account_digit: str
    company_name: str
    total_amount_raw: str
    total_amount: Decimal
    total_currency_quantity_raw: str
    total_currency_quantity: Decimal
    debit_notice: str
    occurrences: tuple[str, ...]
    titles: tuple[BradescoDdaReturnTitle, ...]


@dataclass(frozen=True, slots=True)
class BradescoDdaReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[BradescoDdaReturnBatch, ...]


def _party(record: str, start: int, name_size: int) -> BradescoDdaReturnParty:
    return BradescoDdaReturnParty(record[start], record[start + 1:start + 16],
                                  record[start + 16:start + 16 + name_size].rstrip(" "))


def _dda_date(raw: str) -> date | None:
    """Mantém as sentinelas DDA (à vista e contra-apresentação) fora do calendário."""
    return None if raw in ("11111111", "99999999") else _read_date(raw)


def _h(record: str) -> BradescoDdaReturnH:
    if record[14] != " ":
        raise ValueError("Segmento H DDA Bradesco com preenchimento inválido na posição 15.")
    discount_two_raw, discount_three_raw = record[82:97], record[106:121]
    fine_raw, allowance_raw = record[130:145], record[145:160]
    discount_two_date_raw, discount_three_date_raw, fine_date_raw = record[74:82], record[98:106], record[122:130]
    return BradescoDdaReturnH(
        int(record[8:13]), record[15:17], _party(record, 17, 40), record[73], discount_two_date_raw,
        _dda_date(discount_two_date_raw), discount_two_raw, _read_amount(discount_two_raw), record[97],
        discount_three_date_raw, _dda_date(discount_three_date_raw), discount_three_raw,
        _read_amount(discount_three_raw), record[121], fine_date_raw, _dda_date(fine_date_raw), fine_raw,
        _read_amount(fine_raw), allowance_raw, _read_amount(allowance_raw), record[160:180].rstrip(" "),
        record[180:200].rstrip(" "), record[200:240].rstrip(" "),
    )


def _y03(record: str) -> BradescoDdaReturnY03:
    if record[14] != " " or record[15:17] != "01" or record[17:19] != "03" or record[155:] != " " * 85:
        raise ValueError("Segmento Y-03 DDA Bradesco inválido.")
    return BradescoDdaReturnY03(
        int(record[8:13]), record[15:17], BradescoDdaReturnPayer(
            record[19], record[20:35], record[35:75].rstrip(" "), record[75:115].rstrip(" "),
            record[115:130].rstrip(" "), record[130:135], record[135:138], record[138:153].rstrip(" "),
            record[153:155],
        ),
    )


def _title(group: list[str]) -> BradescoDdaReturnTitle:
    g, *supplements = group
    if g[14] != " " or g[239] != " ":
        raise ValueError("Segmento G DDA Bradesco com preenchimento reservado inválido.")
    h_row = next((row for row in supplements if row[13] == "H"), None)
    y_row = next((row for row in supplements if row[13] == "Y"), None)
    due_raw, issued_raw = g[107:115], g[181:189]
    discount_raw, deadline_raw = g[205:213], g[231:239]
    nominal_raw, quantity_raw, interest_raw, discount_amount_raw = g[115:130], g[130:145], g[189:204], g[213:228]
    return BradescoDdaReturnTitle(
        int(g[8:13]), g[15:17], g[17:61], _party(g, 61, 30), due_raw, _dda_date(due_raw), nominal_raw,
        _read_amount(nominal_raw), quantity_raw, _read_decimal(quantity_raw, 5), g[145:147],
        g[147:162].rstrip(" "), g[162:167], g[167], g[168:178].rstrip(" "), g[178], g[179:181], issued_raw,
        _dda_date(issued_raw), interest_raw, _read_amount(interest_raw), g[204], discount_raw,
        _dda_date(discount_raw), discount_amount_raw, _read_amount(discount_amount_raw), g[228], g[229:231],
        deadline_raw, _dda_date(deadline_raw), _h(h_row) if h_row else None, _y03(y_row) if y_row else None,
        tuple(group),
    )


def _parse_batch(number: int, rows: list[str], _: bool) -> BradescoDdaReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1I03  022" or header[16] != " " or header[102:] != " " * 138
            or trailer[7] != "5" or trailer[8:17] != " " * 9 or trailer[17:23] != f"{len(rows):06d}"
            or trailer[65:230] != " " * 165):
        raise ValueError(f"Lote {number}: esperado retorno Bradesco DDA I/03/022 com contagem válida.")
    total_raw, quantity_raw = trailer[23:41], trailer[41:59]
    total, quantity = _read_amount(total_raw), _read_decimal(quantity_raw, 5)
    if total is None or quantity is None:
        raise ValueError(f"Lote {number}: total DDA Bradesco inválido.")
    titles = tuple(_title(group) for group in _physical_groups(number, rows[1:-1], ("G", "H", "Y")))
    real_amounts = tuple(title.nominal_amount for title in titles)
    if all(title.currency_code == "09" for title in titles) and None not in real_amounts and total != sum(real_amounts):
        raise ValueError(f"Lote {number}: total DDA Bradesco divergente.")
    currency_quantities = tuple(title.currency_quantity for title in titles)
    if None not in currency_quantities and quantity != sum(currency_quantities):
        raise ValueError(f"Lote {number}: quantidade de moeda DDA Bradesco divergente.")
    return BradescoDdaReturnBatch(
        number, header[17], header[18:32], header[32:52].rstrip(" "), header[52:57], header[57],
        header[58:70], header[70], header[72:102].rstrip(" "), total_raw, total, quantity_raw, quantity,
        trailer[59:65], _occurrences(trailer), titles,
    )


def parse_bradesco_dda_return(content: bytes) -> BradescoDdaReturn:
    """Lê a captura DDA Bradesco para conferência, sem agendar ou baixar títulos."""
    rows, version, sequence, generated_on, marker = _read_multipag_rows(content)
    header, trailer = rows[0], rows[-1]
    if (header[8:17] != " " * 9 or header[132:142] != " " * 10 or marker != "   "
            or header[211:240] != " " * 29 or trailer[8:17] != " " * 9
            or trailer[29:] != "000000" + " " * 205):
        raise ValueError("Esperado arquivo retorno DDA Bradesco com preenchimentos de controle válidos.")
    batches = _read_lots(rows, _parse_batch, False, "Esperado ao menos um lote de captura DDA Bradesco.")
    return BradescoDdaReturn(version, sequence, generated_on, batches)
