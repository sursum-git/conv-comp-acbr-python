"""Captura DDA Itaú (retorno 084, lote I/03/022)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _physical_groups, _read_amount, _read_dda_date, _read_decimal, _read_lots
from .itau_account_return import _read_itau_rows


@dataclass(frozen=True, slots=True)
class ItauDdaReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class ItauDdaReturnH:
    sequence: int
    movement: str
    guarantor: ItauDdaReturnParty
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
    instruction_one: str
    instruction_two: str


@dataclass(frozen=True, slots=True)
class ItauDdaReturnTitle:
    sequence: int
    movement: str
    barcode: str
    creditor: ItauDdaReturnParty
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
    interest_code: str
    h: ItauDdaReturnH
    raw_segments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ItauDdaReturnBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    company_name: str
    total_amount_raw: str
    total_amount: Decimal
    total_currency_quantity_raw: str
    total_currency_quantity: Decimal
    titles: tuple[ItauDdaReturnTitle, ...]


@dataclass(frozen=True, slots=True)
class ItauDdaReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[ItauDdaReturnBatch, ...]


def _party(record: str, start: int, name_size: int) -> ItauDdaReturnParty:
    return ItauDdaReturnParty(record[start], record[start + 1:start + 16],
                              record[start + 16:start + 16 + name_size].rstrip(" "))


def _h(record: str) -> ItauDdaReturnH:
    if record[14] != " ":
        raise ValueError("Segmento H DDA Itaú com preenchimento inválido na posição 15.")
    discount_two_raw, discount_three_raw = record[82:97], record[106:121]
    fine_raw, allowance_raw = record[130:145], record[145:160]
    discount_two_date_raw, discount_three_date_raw, fine_date_raw = record[74:82], record[98:106], record[122:130]
    return ItauDdaReturnH(
        int(record[8:13]), record[15:17], _party(record, 17, 40), record[73], discount_two_date_raw,
        _read_dda_date(discount_two_date_raw), discount_two_raw, _read_amount(discount_two_raw), record[97],
        discount_three_date_raw, _read_dda_date(discount_three_date_raw), discount_three_raw,
        _read_amount(discount_three_raw), record[121], fine_date_raw, _read_dda_date(fine_date_raw), fine_raw,
        _read_amount(fine_raw), allowance_raw, _read_amount(allowance_raw), record[160:200].rstrip(" "),
        record[200:240].rstrip(" "),
    )


def _title(group: list[str]) -> ItauDdaReturnTitle:
    if len(group) != 2:
        raise ValueError("Título DDA Itaú exige o par obrigatório de segmentos G/H.")
    g, h = group
    if (g[14] != " " or g[168:178] != " " * 10 or g[239] not in "12345" or h[14] != " "
            or h[15:17] != g[15:17]):
        raise ValueError("Segmento DDA Itaú com campos reservados ou movimento incompatíveis.")
    due_raw, issued_raw = g[107:115], g[181:189]
    discount_raw, deadline_raw = g[205:213], g[231:239]
    nominal_raw, quantity_raw, interest_raw, discount_amount_raw = g[115:130], g[130:145], g[189:204], g[213:228]
    return ItauDdaReturnTitle(
        int(g[8:13]), g[15:17], g[17:61], _party(g, 61, 30), due_raw, _read_dda_date(due_raw), nominal_raw,
        _read_amount(nominal_raw), quantity_raw, _read_decimal(quantity_raw, 5), g[145:147],
        g[147:162].rstrip(" "), g[162:167], g[167], g[178], g[179:181], issued_raw, _read_dda_date(issued_raw),
        interest_raw, _read_amount(interest_raw), g[204], discount_raw, _read_dda_date(discount_raw),
        discount_amount_raw, _read_amount(discount_amount_raw), g[228], g[229:231], deadline_raw,
        _read_dda_date(deadline_raw), g[239], _h(h), tuple(group),
    )


def _parse_batch(number: int, rows: list[str], _: bool) -> ItauDdaReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 4 or header[7:16] != "1I0300022" or header[16] != " " or header[33:53] != " " * 20
            or header[53:58] != "00000" or header[58] != " " or header[59:71] != "0" * 12
            or header[71:73] != " " * 2 or header[103:] != " " * 137 or trailer[7] != "5"
            or trailer[8:17] != " " * 9 or trailer[17:23] != f"{len(rows):06d}" or trailer[59:] != " " * 181):
        raise ValueError(f"Lote {number}: esperado retorno DDA Itaú I/03/022 com contagem válida.")
    total_raw, quantity_raw = trailer[23:41], trailer[41:59]
    total, quantity = _read_amount(total_raw), _read_decimal(quantity_raw, 5)
    if total is None or quantity is None:
        raise ValueError(f"Lote {number}: total DDA Itaú inválido.")
    titles = tuple(_title(group) for group in _physical_groups(number, rows[1:-1], ("G", "H")))
    amounts = tuple(title.nominal_amount for title in titles)
    quantities = tuple(title.currency_quantity for title in titles)
    if None in amounts or total != sum(amounts):
        raise ValueError(f"Lote {number}: total DDA Itaú divergente.")
    if None in quantities or quantity != sum(quantities):
        raise ValueError(f"Lote {number}: quantidade de moeda DDA Itaú divergente.")
    return ItauDdaReturnBatch(
        number, header[17], header[18:33], header[73:103].rstrip(" "), total_raw, total, quantity_raw, quantity,
        titles,
    )


def parse_itau_dda_return(content: bytes) -> ItauDdaReturn:
    """Lê a captura DDA Itaú para conferência, sem agendar ou baixar títulos."""
    rows = _read_itau_rows(content)
    header, trailer = rows[0], rows[-1]
    version, sequence = header[163:166], header[157:163]
    if (version != "084" or not sequence.isascii() or not sequence.isdigit() or int(sequence) == 0
            or header[8:17] != " " * 9 or header[32:52] != " " * 20 or header[52:57] != "00000"
            or header[57] != " " or header[58:70] != "0" * 12 or header[70:72] != " " * 2
            or header[102:132].rstrip(" ") != "BANCO ITAU SA" or header[132:142] != " " * 10
            or header[166:] != " " * 74 or trailer[8:17] != " " * 9 or trailer[29:] != " " * 211):
        raise ValueError("Esperado arquivo retorno DDA Itaú 084 com preenchimentos de controle válidos.")
    batches = _read_lots(rows, _parse_batch, False, "Esperado ao menos um lote de captura DDA Itaú.")
    return ItauDdaReturn(version, int(sequence), _read_dda_date(header[143:151]), batches)
