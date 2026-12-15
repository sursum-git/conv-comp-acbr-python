"""Captura DDA Caixa (retorno 104/080, lote I/03/041)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import (
    _occurrences,
    _physical_groups,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_dda_date,
    _read_decimal,
    _read_lots,
    _read_rows,
)


@dataclass(frozen=True, slots=True)
class CaixaDdaReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class CaixaDdaReturnPayer:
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
class CaixaDdaReturnH:
    sequence: int
    movement: str
    guarantor: CaixaDdaReturnParty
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
class CaixaDdaReturnY03:
    sequence: int
    movement: str
    payer: CaixaDdaReturnPayer


@dataclass(frozen=True, slots=True)
class CaixaDdaReturnTitle:
    sequence: int
    movement: str
    barcode: str
    beneficiary: CaixaDdaReturnParty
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
    h: CaixaDdaReturnH | None
    y03: CaixaDdaReturnY03 | None
    raw_segments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CaixaDdaReturnBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    commitment_type: str
    commitment_code: str
    transmission_parameter: str
    debit_branch: str
    debit_branch_digit: str
    debit_account: str
    debit_account_digit: str
    combined_digit: str
    company_name: str
    total_amount_raw: str
    total_amount: Decimal
    total_currency_quantity_raw: str
    total_currency_quantity: Decimal
    debit_notice: str
    occurrences: tuple[str, ...]
    titles: tuple[CaixaDdaReturnTitle, ...]


@dataclass(frozen=True, slots=True)
class CaixaDdaReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaDdaReturnBatch, ...]


def _party(record: str, start: int, name_size: int) -> CaixaDdaReturnParty:
    return CaixaDdaReturnParty(record[start], record[start + 1:start + 16],
                               record[start + 16:start + 16 + name_size].rstrip(" "))


def _h(record: str) -> CaixaDdaReturnH:
    if record[14] != " ":
        raise ValueError("Segmento H DDA Caixa com preenchimento inválido na posição 15.")
    discount_two_raw, discount_three_raw = record[82:97], record[106:121]
    fine_raw, allowance_raw = record[130:145], record[145:160]
    discount_two_date_raw, discount_three_date_raw, fine_date_raw = record[74:82], record[98:106], record[122:130]
    return CaixaDdaReturnH(
        int(record[8:13]), record[15:17], _party(record, 17, 40), record[73], discount_two_date_raw,
        _read_dda_date(discount_two_date_raw), discount_two_raw, _read_amount(discount_two_raw), record[97],
        discount_three_date_raw, _read_dda_date(discount_three_date_raw), discount_three_raw,
        _read_amount(discount_three_raw), record[121], fine_date_raw, _read_dda_date(fine_date_raw), fine_raw,
        _read_amount(fine_raw), allowance_raw, _read_amount(allowance_raw), record[160:200].rstrip(" "),
        record[200:240].rstrip(" "),
    )


def _y03(record: str) -> CaixaDdaReturnY03:
    if record[14] != " " or record[15:17] != "01" or record[17:19] != "03" or record[155:] != " " * 85:
        raise ValueError("Segmento Y-03 DDA Caixa inválido.")
    return CaixaDdaReturnY03(
        int(record[8:13]), record[15:17], CaixaDdaReturnPayer(
            record[19], record[20:35], record[35:75].rstrip(" "), record[75:115].rstrip(" "),
            record[115:130].rstrip(" "), record[130:135], record[135:138], record[138:153].rstrip(" "),
            record[153:155],
        ),
    )


def _title(group: list[str]) -> CaixaDdaReturnTitle:
    g, *supplements = group
    if g[14] != " " or g[239] != " ":
        raise ValueError("Segmento G DDA Caixa com preenchimento reservado inválido.")
    h_row = next((row for row in supplements if row[13] == "H"), None)
    y_row = next((row for row in supplements if row[13] == "Y"), None)
    due_raw, issued_raw = g[107:115], g[181:189]
    discount_raw, deadline_raw = g[205:213], g[231:239]
    nominal_raw, quantity_raw, interest_raw, discount_amount_raw = g[115:130], g[130:145], g[189:204], g[213:228]
    currency = g[145:147]
    return CaixaDdaReturnTitle(
        int(g[8:13]), g[15:17], g[17:61], _party(g, 61, 30), due_raw, _read_dda_date(due_raw), nominal_raw,
        _read_decimal(nominal_raw, 2 if currency == "09" else 5), quantity_raw, _read_decimal(quantity_raw, 5),
        currency, g[147:162].rstrip(" "), g[162:167], g[167], g[168:178].rstrip(" "), g[178], g[179:181],
        issued_raw, _read_dda_date(issued_raw), interest_raw, _read_amount(interest_raw), g[204], discount_raw,
        _read_dda_date(discount_raw), discount_amount_raw, _read_amount(discount_amount_raw), g[228], g[229:231],
        deadline_raw, _read_dda_date(deadline_raw), _h(h_row) if h_row else None, _y03(y_row) if y_row else None,
        tuple(group),
    )


def _parse_batch(number: int, rows: list[str], _: bool) -> CaixaDdaReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1I03  041" or header[16] != " " or header[47:53] != " " * 6
            or header[72] != " " or trailer[7] != "5" or trailer[8:17] != " " * 9
            or trailer[17:23] != f"{len(rows):06d}" or trailer[65:230] != " " * 165):
        raise ValueError(f"Lote {number}: esperado retorno Caixa DDA I/03/__/041 com contagem válida.")
    total_raw, quantity_raw = trailer[23:41], trailer[41:59]
    total, quantity = _read_amount(total_raw), _read_decimal(quantity_raw, 5)
    if total is None or quantity is None or not trailer[59:65].isascii() or not trailer[59:65].isdigit():
        raise ValueError(f"Lote {number}: total DDA Caixa inválido.")
    titles = tuple(_title(group) for group in _physical_groups(number, rows[1:-1], ("G", "H", "Y")))
    return CaixaDdaReturnBatch(
        number, header[17], header[18:33], header[33:39], header[39:41], header[41:45], header[45:47],
        header[53:58], header[58], header[59:71], header[71], header[72], header[73:103].rstrip(" "),
        total_raw, total, quantity_raw, quantity, trailer[59:65], _occurrences(trailer), titles,
    )


def parse_caixa_dda_return(content: bytes) -> CaixaDdaReturn:
    """Lê a captura DDA Caixa para conferência, sem agendar ou baixar títulos."""
    rows = _read_rows(content, b"104", "Caixa")
    if len(rows) < 2 or rows[0][:8] != "10400000" or rows[-1][:8] != "10499999" or rows[0][142] != "2":
        raise ValueError("Esperados cabeçalho de retorno Caixa e trailer de arquivo.")
    header, trailer = rows[0], rows[-1]
    version, sequence = header[163:166], header[157:163]
    if (version != "080" or not _positive_digits(sequence) or header[171:174] == "PIX"
            or trailer[8:17] != " " * 9 or trailer[29:] != "000000" + " " * 205):
        raise ValueError("Esperado retorno Caixa DDA 080 com preenchimentos de controle válidos.")
    batches = _read_lots(rows, _parse_batch, False, "Esperado ao menos um lote de captura DDA Caixa.")
    return CaixaDdaReturn(version, int(sequence), _read_date(header[143:151]), header[40], batches)
