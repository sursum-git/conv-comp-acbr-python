"""Retorno Caixa CNAB 240 de Ordem de Pagamento à disposição (A/B/Z)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from .caixa_account_return import CaixaReturnAuthentication, _read_authentication, _read_caixa_return


@dataclass(frozen=True, slots=True)
class CaixaOrderReturnPayment:
    sequence: int
    movement: str
    instruction: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    payer_reference: str
    our_number: str
    account_type: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    installments: str
    installment: str
    effective_date: date | None
    effective_amount: Decimal | None
    information: str
    doc_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str
    beneficiary_document: str
    beneficiary_document_code: str
    raw_b_complement: str
    authentication: CaixaReturnAuthentication | None
    is_settled: bool
    beneficiary_notice: str = "0"
    installment_block_indicator: str = ""
    installment_frequency: str = ""
    installment_day_or_period: str = ""


@dataclass(frozen=True, slots=True)
class CaixaOrderReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal
    payments: tuple[CaixaOrderReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class CaixaOrderReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaOrderReturnBatch, ...]


def _payment(rows: list[str]) -> CaixaOrderReturnPayment:
    row, *complements = rows
    if row[17:20] != "700":
        raise ValueError("A Ordem de Pagamento Caixa exige câmara 700 no segmento A.")
    if not complements or complements[0][13] != "B" or len(complements) > 2:
        raise ValueError("A Ordem de Pagamento Caixa exige B e aceita somente Z opcional após A/B.")
    b = complements[0]
    z = complements[1] if len(complements) == 2 else None
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    return CaixaOrderReturnPayment(
        int(row[8:13]), row[14], row[15:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "),
        row[73:79], row[134:143].rstrip(" "), row[92], scheduled, amount, row[146:148], row[152:154], effective,
        paid, row[177:217], row[217:219], _occurrences(row), b[17], b[18:32], b[210:225].rstrip(" "), b[14:],
        _read_authentication(z) if z is not None else None, False, beneficiary_notice=row[229],
        installment_block_indicator=row[148], installment_frequency=row[149], installment_day_or_period=row[150:152],
    )


def _batch(number: int, rows: list[str], _candidate: bool, *, generated_on: date | None,
           file_header: str) -> CaixaOrderReturnBatch:
    header, trailer = rows[0], rows[-1]
    if (len(rows) < 4 or header[7:16] != "1C2010041" or header[38:40] != "01" or trailer[7] != "5"
            or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(
            f"Lote {number}: esperado retorno Caixa C/20/10 de Ordem de Pagamento, versão 041 e compromisso 01."
        )
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    groups = tuple(_physical_groups(number, rows[1:-1], "ABZ"))
    payments = tuple(_payment(group) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = [payment.scheduled_amount for payment in payments if payment.movement == "0"]
    if total is None or any(amount is None for amount in amounts) or total != sum(amounts):
        raise ValueError(f"Lote {number}: total financeiro divergente ou inválido no trailer Caixa.")
    if any(payment.movement not in ("0", "9") for payment in payments):
        raise ValueError(f"Lote {number}: movimento de Ordem de Pagamento Caixa inválido.")
    return CaixaOrderReturnBatch(
        number, "10", header[18:32], header[32:44], header[52:72], header_codes, trailer_codes, total, payments,
    )


def parse_caixa_order_return(content: bytes, *, production: bool = False) -> CaixaOrderReturn:
    """Lê A/B/Z Caixa 080/041 de OP; a conciliação permanece manual, inclusive em produção."""
    version, sequence, generated_on, environment, _candidate, batches = _read_caixa_return(
        content, production, _batch, "Esperado ao menos um lote Caixa de Ordem de Pagamento.",
    )
    return CaixaOrderReturn(version, sequence, generated_on, environment, batches)
