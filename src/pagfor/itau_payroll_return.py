"""Leitura de retornos Itaú SISPAG de folha C/30 para conferência."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._cnab240_return import _occurrences, _read_amount
from .itau_account_return import (
    _INCLUSIONS,
    _logical_groups,
    _payment,
    _read_itau_file,
    ItauAccountReturnPayment,
    ItauReturnRawComplement,
)


_FORMS = frozenset(("01", "60"))
_SEGMENTS = "ABCDEFZ"


@dataclass(frozen=True, slots=True)
class ItauPayrollReturnBatch:
    """Lote Itaú exclusivo de folha salarial."""

    number: int
    form: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal
    trailer_profile: str
    payments: tuple[ItauAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class ItauPayrollReturn:
    """Arquivo de retorno SISPAG de folha salarial Itaú."""

    file_version: str
    generated_on: date | None
    batches: tuple[ItauPayrollReturnBatch, ...]


def _trailer(trailer: str) -> tuple[str, Decimal | None]:
    if trailer[23:41].isdigit() and trailer[41:59] == "0" * 18 and trailer[59:230] == " " * 171:
        return "sispag_standard_18v2", _read_amount(trailer[23:41])
    if trailer[23:37].isdigit() and trailer[37:79] == "0" * 42 and trailer[79:230] == " " * 151:
        return "acbr_salary_4x14", _read_amount(trailer[23:37])
    raise ValueError("Trailer de folha Itaú incompatível com os perfis SISPAG ou ACBr.")


def _payroll_payment(sequence: int, rows: list[str], form: str, generated_on: date | None) -> ItauAccountReturnPayment:
    parsed_rows = []
    raw_complements = []
    previous = -1
    for index, row in enumerate(rows):
        segment = row[13]
        if segment not in _SEGMENTS or (index == 0 and segment != "A"):
            raise ValueError(f"Pagamento {sequence}: esperado segmento A e complementos B/C/D/E/F/Z.")
        position = _SEGMENTS.index(segment)
        if position < previous or (position == previous and segment != "C"):
            raise ValueError(f"Pagamento {sequence}: complemento {segment!r} duplicado ou fora de ordem.")
        previous = position
        if segment in "DEF":
            raw_complements.append(ItauReturnRawComplement(sequence, segment, row[14:]))
        else:
            parsed_rows.append(row)
    payment = _payment(sequence, parsed_rows, form, False, generated_on)
    return replace(payment, raw_complements=tuple(raw_complements), is_settled=False)


def _parse_batch(number: int, rows: list[str], _production: bool, *, generated_on: date | None,
                 file_header: str, file_trailer: str) -> ItauPayrollReturnBatch:
    if len(rows) < 3:
        raise ValueError(f"Lote {number}: esperado cabeçalho, segmento A e trailer de folha Itaú.")
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (
        header[7:11] != "1C30"
        or form not in _FORMS
        or header[13:16] != "040"
        or header[16] != " "
        or header[17:102] != file_header[17:102]
        or file_trailer[29:] != " " * 211
        or trailer[7] != "5"
        or trailer[8:17] != " " * 9
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(f"Lote {number}: esperado retorno de folha Itaú C/30/01 ou C/30/60, versão 040 e controles válidos.")
    trailer_profile, total = _trailer(trailer)
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    payments = tuple(
        _payroll_payment(sequence, records, form, generated_on)
        for sequence, records in _logical_groups(number, rows)
    )
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento de folha em A.")
    amounts = tuple(payment.payment_amount for payment in payments if payment.movement in _INCLUSIONS)
    if total is None or None in amounts or total != sum(amounts, Decimal("0")):
        raise ValueError(f"Lote {number}: total financeiro divergente ou inválido no retorno de folha Itaú.")
    return ItauPayrollReturnBatch(
        number, form, header[18:32], header[52:72], header_codes, trailer_codes, total, trailer_profile, payments,
    )


def parse_itau_payroll_return(content: bytes, *, production: bool = False) -> ItauPayrollReturn:
    """Lê C/30/01 e C/30/60 para conferência; a baixa automática aguarda homologação."""
    return ItauPayrollReturn(*_read_itau_file(
        content, production, _parse_batch, "folha salarial", file_controls=True,
    ))
