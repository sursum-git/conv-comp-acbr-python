"""Leitura de títulos do arquivo DDA Sacado Eletrônico do Banrisul."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Context, Decimal, DivisionByZero, InvalidOperation, Overflow, localcontext

from ._cnab240_return import (
    _physical_groups, _read_amount, _read_date, _read_dda_date, _read_decimal, _read_lots, _read_rows,
)


@dataclass(frozen=True, slots=True)
class BanrisulDdaReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class BanrisulDdaReturnPayer:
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
class BanrisulDdaReturnH:
    sequence: int
    movement: str
    guarantor: BanrisulDdaReturnParty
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
class BanrisulDdaReturnY03:
    sequence: int
    movement: str
    payer: BanrisulDdaReturnPayer


@dataclass(frozen=True, slots=True)
class BanrisulDdaReturnTitle:
    sequence: int
    movement: str
    barcode: str
    beneficiary: BanrisulDdaReturnParty
    due_date_raw: str
    due_date: date | None
    nominal_amount_raw: str
    nominal_amount: Decimal
    currency_quantity_raw: str
    currency_quantity: Decimal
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
    h: BanrisulDdaReturnH
    y03: BanrisulDdaReturnY03
    raw_segments: tuple[str, str, str]


@dataclass(frozen=True, slots=True)
class BanrisulDdaReturnBatch:
    number: int
    version: str
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    debit_branch: str
    debit_account: str
    company_name: str
    total_amount_raw: str
    total_amount: Decimal
    total_currency_quantity_raw: str
    total_currency_quantity: Decimal
    titles: tuple[BanrisulDdaReturnTitle, ...]


@dataclass(frozen=True, slots=True)
class BanrisulDdaReturn:
    file_version: str
    file_sequence: int
    generated_on_raw: str
    generated_on: date | None
    batches: tuple[BanrisulDdaReturnBatch, ...]


def _digits(value: str) -> bool:
    return value.isascii() and value.isdigit()


def _valid_agreement(field: str) -> bool:
    return _digits(field[:6]) and field[6:] == " " * 14


def _read_h(row: str) -> BanrisulDdaReturnH:
    discount_two_date, discount_three_date, fine_date = row[74:82], row[98:106], row[122:130]
    discount_two, discount_three, fine, allowance = row[82:97], row[106:121], row[130:145], row[145:160]
    return BanrisulDdaReturnH(
        sequence=int(row[8:13]), movement=row[15:17],
        guarantor=BanrisulDdaReturnParty(row[17], row[18:33], row[33:73].rstrip(" ")),
        discount_two_code=row[73], discount_two_date_raw=discount_two_date, discount_two_date=_read_dda_date(discount_two_date),
        discount_two_amount_raw=discount_two, discount_two_amount=_read_amount(discount_two),
        discount_three_code=row[97], discount_three_date_raw=discount_three_date,
        discount_three_date=_read_dda_date(discount_three_date), discount_three_amount_raw=discount_three,
        discount_three_amount=_read_amount(discount_three), fine_code=row[121], fine_starts_on_raw=fine_date,
        fine_starts_on=_read_dda_date(fine_date), fine_amount_raw=fine, fine_amount=_read_amount(fine),
        allowance_amount_raw=allowance, allowance_amount=_read_amount(allowance),
        message_one=row[160:200].rstrip(" "), message_two=row[200:240].rstrip(" "),
    )


def _read_y03(row: str) -> BanrisulDdaReturnY03:
    if row[17:19] != "03" or row[155:] != " " * 85:
        raise ValueError("Segmento Y-03 DDA Banrisul com identificação ou reserva inválida.")
    payer = BanrisulDdaReturnPayer(
        row[19], row[20:35], row[35:75].rstrip(" "), row[75:115].rstrip(" "), row[115:130].rstrip(" "),
        row[130:135], row[135:138], row[138:153].rstrip(" "), row[153:155],
    )
    return BanrisulDdaReturnY03(int(row[8:13]), row[15:17], payer)


def _read_title(group: list[str]) -> BanrisulDdaReturnTitle:
    # _physical_groups já verificou a sequência e a ordem G, H, Y.
    if len(group) != 3:
        raise ValueError("Cada título DDA Banrisul exige G, H e Y-03.")
    g, h, y = group
    movement = g[15:17]
    if movement not in ("01", "02", "31") or h[15:17] != movement or y[15:17] != movement:
        raise ValueError("Movimento DDA Banrisul inválido ou divergente entre G, H e Y-03.")
    if movement != "31" and "7" in (g[204], h[73], h[97]):
        raise ValueError("O cancelamento de desconto DDA Banrisul exige o movimento 31.")
    if g[228] != "0":
        raise ValueError("O código para protesto em G.229 deve ser zero no DDA Banrisul.")
    if any(row[14] != " " for row in group) or g[167] != " " or g[239] != " ":
        raise ValueError("Preenchimento inválido nos detalhes DDA Banrisul.")
    nominal_raw, quantity_raw, currency = g[115:130], g[130:145], g[145:147]
    nominal, quantity = _read_amount(nominal_raw), _read_decimal(quantity_raw, 5)
    if nominal is None or quantity is None or not _digits(currency):
        raise ValueError("Valor nominal, quantidade ou código de moeda DDA Banrisul inválido.")
    if currency != "09" and nominal != 0:
        raise ValueError("Moeda variável DDA Banrisul exige valor nominal zerado.")
    if currency == "09" and quantity != 0:
        raise ValueError("Título em reais DDA Banrisul exige quantidade de moeda zerada.")
    return BanrisulDdaReturnTitle(
        sequence=int(g[8:13]), movement=movement, barcode=g[17:61],
        beneficiary=BanrisulDdaReturnParty(g[61], g[62:77], g[77:107].rstrip(" ")),
        due_date_raw=g[107:115], due_date=_read_dda_date(g[107:115]), nominal_amount_raw=nominal_raw,
        nominal_amount=nominal, currency_quantity_raw=quantity_raw, currency_quantity=quantity, currency_code=currency,
        document_number=g[147:162].rstrip(" "), collecting_branch=g[162:167], collecting_branch_digit=g[167],
        collection_city=g[168:178].rstrip(" "), wallet_code=g[178], title_species=g[179:181],
        issued_on_raw=g[181:189], issued_on=_read_dda_date(g[181:189]), daily_interest_raw=g[189:204],
        daily_interest=_read_amount(g[189:204]), discount_one_code=g[204], discount_one_date_raw=g[205:213],
        discount_one_date=_read_dda_date(g[205:213]), discount_one_amount_raw=g[213:228],
        discount_one_amount=_read_amount(g[213:228]), protest_code=g[228], protest_days=g[229:231],
        deadline_date_raw=g[231:239], deadline_date=_read_dda_date(g[231:239]),
        h=_read_h(h), y03=_read_y03(y), raw_segments=(g, h, y),
    )


def _parse_batch(number: int, rows: list[str], _: bool) -> BanrisulDdaReturnBatch:
    header, trailer = rows[0], rows[-1]
    version = header[13:16]
    if (len(rows) < 5 or header[7:13] != "1I03  " or not _digits(version) or version < "022"
            or header[16] != " " or header[103:] != " " * 137):
        raise ValueError(f"Lote {number}: esperado header de captura DDA Banrisul I/03 versão 022 ou superior.")
    if (not _valid_agreement(header[33:53]) or header[53] != "0" or not _digits(header[53:58])
            or header[58] != " " or not _digits(header[59:71]) or header[71:73] != " 0"):
        raise ValueError(f"Lote {number}: convênio, agência ou conta DDA Banrisul inválida.")
    if trailer[7:23] != f"5         {len(rows):06d}" or trailer[59:] != " " * 181:
        raise ValueError(f"Lote {number}: trailer DDA Banrisul com contagem ou preenchimento inválido.")
    titles = tuple(_read_title(group) for group in _physical_groups(number, rows[1:-1], ("G", "H", "Y")))
    total_raw, quantity_raw = trailer[23:41], trailer[41:59]
    total, quantity = _read_amount(total_raw), _read_decimal(quantity_raw, 5)
    if total is None or total != sum(title.nominal_amount for title in titles):
        raise ValueError(f"Lote {number}: soma dos valores nominais DDA Banrisul inválida.")
    if quantity is None or quantity != sum(title.currency_quantity for title in titles):
        raise ValueError(f"Lote {number}: soma das quantidades de moeda DDA Banrisul inválida.")
    return BanrisulDdaReturnBatch(
        number, version, header[17], header[18:33], header[33:39], header[53:58], header[59:71],
        header[73:103].rstrip(" "), total_raw, total, quantity_raw, quantity, titles,
    )


def parse_banrisul_dda_return(content: bytes) -> BanrisulDdaReturn:
    """Lê títulos e movimentos de captura DDA Banrisul para conferência."""
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo DDA Banrisul em bytes.")
    if not content.endswith(b"\r\n\x1a") or content.count(b"\x1a") != 1:
        raise ValueError("O arquivo DDA Banrisul deve terminar em CRLF seguido de um único 0x1A.")
    if content.count(b"\n") != content.count(b"\r\n"):
        raise ValueError("Cada registro DDA Banrisul deve terminar em CRLF.")
    rows = _read_rows(content[:-1], b"041", "DDA Banrisul")
    header, trailer = rows[0], rows[-1]
    version, sequence = header[163:166], header[157:163]
    if (header[3:17] != "00000" + " " * 9 or not _valid_agreement(header[32:52])
            or header[132:143] != " " * 10 + "2" or not _digits(version) or version < "084"
            or not _digits(sequence) or header[171:191] != " " * 20 or header[211:] != " " * 29):
        raise ValueError("Esperado arquivo de retorno DDA Banrisul versão 084 ou superior com header válido.")
    if trailer[3:17] != "99999" + " " * 9 or trailer[29:] != "000000" + " " * 205:
        raise ValueError("Trailer de arquivo DDA Banrisul inválido.")
    # Cada parcela tem 15 dígitos e a sequência física do lote tem 5.
    context = Context(prec=20, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999, capitals=1,
                      clamp=0, flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])
    with localcontext(context):
        batches = _read_lots(rows, _parse_batch, False, "Esperado ao menos um lote de captura DDA Banrisul.")
    return BanrisulDdaReturn(version, int(sequence), header[143:151], _read_date(header[143:151]), batches)
