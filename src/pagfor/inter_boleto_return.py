"""Retorno Inter CNAB 240 de boletos convencionais e Pix QR."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._boleto_return import BoletoFields, BoletoReturnParty, BoletoReturnPaymentFields, _boleto_segment
from ._cnab240_return import _occurrences, _physical_groups, _read_amount
from ._inter_return import read_inter_return


@dataclass(frozen=True, slots=True)
class InterBoletoReturnParty(BoletoReturnParty):
    pass


@dataclass(frozen=True, slots=True)
class InterBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: InterBoletoReturnParty
    beneficiary: InterBoletoReturnParty
    raw_reserved: str
    company_document: str


@dataclass(frozen=True, slots=True)
class InterBoletoReturnPixJ52:
    sequence: int
    payer: InterBoletoReturnParty
    beneficiary: InterBoletoReturnParty
    pix_key: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class InterBoletoReturnPayment(BoletoReturnPaymentFields):
    j52: InterBoletoReturnJ52
    is_settled: bool
    pix_j52: InterBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class InterBoletoReturnBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal
    payments: tuple[InterBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class InterBoletoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[InterBoletoReturnBatch, ...]


def _party(field: str) -> InterBoletoReturnParty:
    return InterBoletoReturnParty._read(field)


def _conventional_j52(row: str) -> InterBoletoReturnJ52:
    if row[13:19] != "J 0052":
        raise ValueError("Esperado identificador J52 convencional no retorno Inter.")
    return InterBoletoReturnJ52(
        int(row[8:13]), row[15:17], _party(row[19:75]), _party(row[75:131]), row[131:187],
        row[187:240].rstrip(" "),
    )


def _pix_j52(row: str) -> InterBoletoReturnPixJ52:
    if row[13:19] != "J 0052":
        raise ValueError("Esperado identificador J52 Pix no retorno Inter.")
    return InterBoletoReturnPixJ52(
        int(row[8:13]), _party(row[19:75]), _party(row[75:131]),
        row[131:210].rstrip(" "), row[210:240].rstrip(" "),
    )


def _payment(group: list[str], form: str) -> InterBoletoReturnPayment:
    row, *j52_rows = group
    if form in ("30", "31"):
        if len(j52_rows) != 1:
            raise ValueError("O boleto Inter exige exatamente um J52 convencional após cada J.")
        supplement, pix_supplement = _conventional_j52(j52_rows[0]), None
    else:
        if len(j52_rows) != 2:
            raise ValueError("O boleto Pix Inter exige J52 convencional seguido de J52 Pix.")
        supplement, pix_supplement = _conventional_j52(j52_rows[0]), _pix_j52(j52_rows[1])
    # O arquivo Inter é periódico e não traz comprovante Z; mantenha toda baixa para conferência.
    return InterBoletoReturnPayment(*BoletoFields.read(row), supplement, False, pix_supplement)


def _batch(number: int, rows: list[str], _processing: bool, *, origin: str, generated: date | None):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (len(rows) < 4 or header[7:11] != "1C20" or form not in ("30", "31", "47")
            or header[13:16] != "046" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Inter C/20 de boletos, versão 046 e contagem válida.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    if "HA" in head_codes or "HA" in tail_codes:
        raise ValueError(f"Lote {number}: retorno Inter informa lote não aceito (HA).")
    groups = tuple(_physical_groups(number, rows[1:-1], ("J", "J52"), identify=_boleto_segment, repeatable=("J52",)))
    payments = tuple(_payment(group, form) for group in groups)
    total = _read_amount(trailer[23:41])
    if total is None:
        raise ValueError(f"Lote {number}: total financeiro inválido no trailer Inter.")
    amounts = [payment.payment_amount for payment in payments]
    if all(amount is not None for amount in amounts) and sum(amounts) != total:
        raise ValueError(f"Lote {number}: total financeiro divergente no trailer Inter.")
    return InterBoletoReturnBatch(
        number, form, "046", header[18:32], header[52:72], head_codes, tail_codes, total, payments,
    )


def parse_inter_boleto_return(content: bytes, *, production: bool = False) -> InterBoletoReturn:
    """Lê J/J52 Inter 077/107/046; a conciliação permanece manual, inclusive em produção."""
    sequence, generated, batches = read_inter_return(
        content, production=production, parse_batch=_batch,
        empty_message="Esperado ao menos um lote Inter de boletos.",
    )
    return InterBoletoReturn("107", sequence, generated, batches)
