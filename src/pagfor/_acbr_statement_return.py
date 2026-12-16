"""Leitura de extrato/conciliação CNAB-240 Segmento E baseada no núcleo ACBr."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial

from ._cnab240_return import _positive_digits, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class AcbrStatementProfile:
    """Perfil explícito de extrato; versões exigem fixture real para uso bancário."""

    bank_code: str
    bank_name: str
    file_versions: tuple[str, ...]
    batch_versions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AcbrStatementAccount:
    """Identidade textual de empresa e conta, sem eliminar zeros à esquerda."""

    registration_type: str
    registration_number: str
    agreement: str
    branch: str
    branch_digit: str
    number: str
    digit: str
    check_digit: str
    company_name: str


@dataclass(frozen=True, slots=True)
class AcbrStatementEntry:
    """Lançamento E de extrato, sem semântica de baixa de pagamento."""

    sequence: int
    nature: str
    complement_type: str
    complement: str
    cpmf: str
    accounting_date: date | None
    transaction_date: date | None
    amount: Decimal
    debit_credit: str
    category: int
    historical_code: str
    history: str
    document: str
    raw_fields: str


@dataclass(frozen=True, slots=True)
class AcbrStatementBatch:
    """Lote de extrato com saldos, bloqueios e lançamentos Segmento E."""

    number: int
    form: str
    version: str
    account: AcbrStatementAccount
    raw_header_reserved: str
    opening_date: date | None
    opening_balance: Decimal
    opening_balance_situation: str
    opening_balance_position: str
    currency: str
    statement_sequence: int
    entries: tuple[AcbrStatementEntry, ...]
    blocked_above_24_hours: Decimal
    credit_limit: Decimal
    blocked_up_to_24_hours: Decimal
    closing_date: date | None
    closing_balance: Decimal
    closing_balance_situation: str
    closing_balance_position: str
    record_count: int
    total_debits: Decimal
    total_credits: Decimal
    raw_trailer_reserved: str


@dataclass(frozen=True, slots=True)
class AcbrStatementReturn:
    """Arquivo CNAB-240 de extrato lido somente para conferência."""

    bank_code: str
    bank_name: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    generated_time: str
    batches: tuple[AcbrStatementBatch, ...]


def _amount(field: str, description: str) -> Decimal:
    value = _read_amount(field)
    if value is None:
        raise ValueError(f"{description}: valor monetário inválido.")
    return value


def _account(row: str) -> AcbrStatementAccount:
    return AcbrStatementAccount(
        row[17], row[18:32].rstrip(" "), row[32:52].rstrip(" "), row[52:57].rstrip(" "), row[57],
        row[58:70].rstrip(" "), row[70], row[71], row[72:102].rstrip(" "),
    )


def _entry(number: int, row: str) -> AcbrStatementEntry:
    nature = row[108:111]
    complement_type = row[111:113]
    cpmf = row[133]
    debit_credit = row[168]
    category = row[169:172]
    if (
        nature not in ("DPV", "SCR", "SSR", "CDS")
        or complement_type not in ("00", "01")
        or cpmf not in ("S", "N")
        or debit_credit not in ("D", "C")
        or not category.isascii()
        or not category.isdigit()
    ):
        raise ValueError(f"Lote {number}: domínio inválido no Segmento E.")
    return AcbrStatementEntry(
        int(row[8:13]), nature, complement_type, row[113:133].rstrip(" "), cpmf,
        _read_date(row[134:142]), _read_date(row[142:150]),
        _amount(row[150:168], f"Lote {number}"), debit_credit, int(category),
        row[172:176].rstrip(" "), row[176:201].rstrip(" "), row[201:240], row[17:240],
    )


def _batch(number: int, rows: list[str], _processing: bool, *, profile: AcbrStatementProfile) -> AcbrStatementBatch:
    if len(rows) < 2:
        raise ValueError(f"Lote {number}: extrato sem cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    version = header[13:16]
    if (
        header[7:11] != "1E04"
        or form != "40"
        or version not in profile.batch_versions
        or trailer[7] != "5"
    ):
        raise ValueError(
            f"Lote {number}: esperado extrato {profile.bank_name} E/04/40 na versão do perfil."
        )
    if trailer[17:72] != header[17:72]:
        raise ValueError(f"Lote {number}: identidade divergente entre cabeçalho e trailer de extrato.")
    if trailer[170:176] != f"{len(rows):06d}":
        raise ValueError(f"Lote {number}: quantidade física divergente no trailer de extrato.")

    entries = []
    for sequence, row in enumerate(rows[1:-1], 1):
        if row[7:13] != f"3{sequence:05d}" or row[13] != "E":
            raise ValueError(f"Lote {number}: esperado Segmento E sequencial {sequence}.")
        if row[17:102] != header[17:102]:
            raise ValueError(f"Lote {number}: identidade divergente no Segmento E.")
        entries.append(_entry(number, row))
    if not entries:
        raise ValueError(f"Lote {number}: esperado ao menos um Segmento E de extrato.")

    if (
        header[168] not in ("D", "C")
        or header[169] not in ("P", "F", "I")
        or trailer[168] not in ("D", "C")
        or trailer[169] not in ("P", "F", "I")
    ):
        raise ValueError(f"Lote {number}: situação ou posição de saldo inválida.")

    total_debits = _amount(trailer[176:194], f"Lote {number}")
    total_credits = _amount(trailer[194:212], f"Lote {number}")
    calculated_debits = sum((item.amount for item in entries if item.debit_credit == "D"), Decimal())
    calculated_credits = sum((item.amount for item in entries if item.debit_credit == "C"), Decimal())
    if (total_debits, total_credits) != (calculated_debits, calculated_credits):
        raise ValueError(f"Lote {number}: totais de débito ou crédito divergentes no trailer de extrato.")

    return AcbrStatementBatch(
        number, form, version, _account(header), header[102:142], _read_date(header[142:150]),
        _amount(header[150:168], f"Lote {number}"), header[168], header[169], header[170:173].rstrip(" "),
        int(header[173:178]), tuple(entries), _amount(trailer[88:106], f"Lote {number}"),
        _amount(trailer[106:124], f"Lote {number}"), _amount(trailer[124:142], f"Lote {number}"),
        _read_date(trailer[142:150]), _amount(trailer[150:168], f"Lote {number}"), trailer[168], trailer[169],
        int(trailer[170:176]), total_debits, total_credits, trailer[212:240],
    )


def parse_acbr_statement_return(content: bytes, *, profile: AcbrStatementProfile) -> AcbrStatementReturn:
    """Lê retorno E/04 estrito com um perfil explícito, apenas para conferência."""
    if not isinstance(profile, AcbrStatementProfile):
        raise TypeError("Informe um perfil AcbrStatementProfile para o retorno de extrato.")
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    if content.endswith(b"\x1a"):
        content = content[:-1]
    if b"\x1a" in content:
        raise ValueError("Ctrl-Z só pode aparecer como último byte do retorno de extrato.")
    rows = _read_rows(content, profile.bank_code.encode(), profile.bank_name)
    if len(rows) < 2:
        raise ValueError(f"Esperado retorno de extrato {profile.bank_name} com cabeçalho e trailer válidos.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    file_version = header[163:166]
    if (
        header[:8] != f"{profile.bank_code}00000"
        or trailer[:8] != f"{profile.bank_code}99999"
        or header[142] != "2"
        or file_version not in profile.file_versions
        or not _positive_digits(sequence)
    ):
        raise ValueError(f"Esperado retorno de extrato {profile.bank_name} nas versões do perfil.")
    batches = _read_lots(
        rows, partial(_batch, profile=profile), False,
        f"Esperado ao menos um lote de extrato {profile.bank_name}.",
    )
    if trailer[29:35] != f"{len(batches):06d}":
        raise ValueError("Quantidade de contas conciliadas divergente no trailer de arquivo.")
    return AcbrStatementReturn(
        profile.bank_code, profile.bank_name, file_version, int(sequence), _read_date(header[143:151]),
        header[151:157], batches,
    )
