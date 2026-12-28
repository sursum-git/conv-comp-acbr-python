"""Leitura de títulos capturados BB no perfil histórico CNAB 030/010."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _physical_groups, _read_amount, _read_date, _read_lots, _read_rows
from ._dda_shared import dda_g_fields, dda_h_fields


@dataclass(frozen=True, slots=True)
class BbCapturedParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class BbCapturedH:
    sequence: int
    movement: str
    guarantor: BbCapturedParty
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
class BbCapturedTitle:
    sequence: int
    movement: str
    barcode: str
    creditor: BbCapturedParty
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
    h: BbCapturedH | None
    raw_segments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BbCapturedBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    account: str
    company_name: str
    total_amount_raw: str
    total_amount: Decimal | None
    total_matches: bool | None
    titles: tuple[BbCapturedTitle, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class BbCapturedTitlesFile:
    file_version: str
    file_kind: str
    file_sequence: int
    generated_on_raw: str
    generated_on: date | None
    batches: tuple[BbCapturedBatch, ...]
    raw_header: str
    raw_trailer: str


def _title(group: list[str]) -> BbCapturedTitle:
    g = group[0]
    h = group[1] if len(group) == 2 else None
    if g[14] != " " or (h is not None and h[14] != " "):
        raise ValueError("Segmento G/H de captura BB com reserva inválida na posição 15.")
    return BbCapturedTitle(
        **dda_g_fields(g, BbCapturedParty, variable_currency_scale=False),
        h=BbCapturedH(**dda_h_fields(h, BbCapturedParty)) if h else None,
        raw_segments=tuple(group),
    )


def _batch(number: int, rows: list[str], _: bool) -> BbCapturedBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 3 or header[7:16] != "1I0300010" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado lote histórico BB I/03/00/010 com contagem válida.")
    titles = tuple(_title(group) for group in _physical_groups(number, rows[1:-1], "GH"))
    if not titles:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento G.")
    raw_total = trailer[23:41]
    total = _read_amount(raw_total)
    amounts = tuple(title.nominal_amount for title in titles)
    matches = (None if total is None or None in amounts or any(title.currency_code != "09" for title in titles)
               else total == sum(amounts, Decimal(0)))
    return BbCapturedBatch(
        number, header[17], header[18:33], header[33:53], header[53:73], header[73:103].rstrip(" "),
        raw_total, total, matches, titles, header, trailer,
    )


def parse_bb_captured_titles_file(content: bytes) -> BbCapturedTitlesFile:
    """Lê G/H do perfil BB histórico 030/010 para conferência, sem agendar ou baixar títulos.

    O manual de 2004 descreve bloqueto eletrônico enviado pelo banco, não comprova o leiaute DDA atual.
    Os campos originais são preservados; dados e aceite precisam de confirmação com o convênio.
    """
    rows = _read_rows(content, b"001", "captura BB")
    if (len(rows) < 2 or rows[0][3:8] != "00000" or rows[-1][3:8] != "99999"
            or rows[0][142] != "1" or rows[0][163:166] != "030"
            or not rows[0][157:163].isascii() or not rows[0][157:163].isdigit()):
        raise ValueError("Esperado arquivo histórico BB 030 de captura de títulos.")
    batches = _read_lots(rows, _batch, False, "Esperado ao menos um lote BB de títulos capturados.")
    return BbCapturedTitlesFile(
        "030", rows[0][142], int(rows[0][157:163]), rows[0][143:151], _read_date(rows[0][143:151]),
        batches, rows[0], rows[-1],
    )
