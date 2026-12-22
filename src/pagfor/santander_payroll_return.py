"""Leitura de retornos Santander de folha salarial 060/C/30."""

from dataclasses import replace
from functools import partial

from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_lots
from ._santander_account import _document, _positive_digits
from .santander_account_return import (
    SantanderAccountReturn, SantanderAccountReturnBatch, _payment, _read_santander_file,
)


_PAYROLL_FORMS = frozenset(("01", "05"))


def _payroll_origin(record: str) -> bool:
    """Valida o cadastro próprio de folha: conta de 11 posições e DV separado."""
    return (
        _document(record[17], record[18:32])
        and record[32:36] == "0033"
        and _positive_digits(record[36:40])
        and _positive_digits(record[40:52])
        and _positive_digits(record[52:57])
        and record[57] == " "
        and _positive_digits(record[58:69])
        and record[69].isascii() and record[69].isalnum()
        and record[70:72] == "  "
    )


def _payroll_file_controls(header: str, trailer: str) -> bool:
    return (
        header[8:17] == " " * 9
        and header[102:132] == "BANCO SANTANDER".ljust(30)
        and header[132:142] == " " * 10
        and header[166:171] == "00000"
        and _payroll_origin(header)
        and trailer[8:17] == " " * 9
        and trailer[29:] == " " * 211
    )


def _payroll_payment(rows: list[str], form: str, generated_on):
    if len(rows) != 2 or rows[1][13] != "B":
        raise ValueError("Retorno Santander C/30 exige exatamente um segmento B após cada A.")
    return _payment(rows, "30", form, False, generated_on)


def _parse_payroll_batch(number: int, rows: list[str], _production: bool, *, generated_on, identity: str,
                         file_controls: bool):
    if len(rows) < 4:
        raise ValueError(f"Lote {number}: esperado header, A/B e trailer de folha Santander.")
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (
        header[7:9] != "1C"
        or header[9:11] != "30"
        or form not in _PAYROLL_FORMS
        or header[13:16] != "031"
        or header[16] != " "
        or header[17:102] != identity
        or not file_controls
        or not _payroll_origin(header)
        or trailer[7] != "5"
        or trailer[8:17] != " " * 9
        or trailer[17:23] != f"{len(rows):06d}"
        or trailer[41:59] != "0" * 18
        or trailer[65:230] != " " * 165
    ):
        raise ValueError(f"Lote {number}: esperado retorno Santander C/30/01 ou C/30/05, versão 031 e controles válidos.")
    groups = tuple(_physical_groups(number, rows[1:-1], "AB"))
    payments = tuple(_payroll_payment(group, form, generated_on) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = tuple(payment.scheduled_amount for payment in payments)
    if total is None or None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SantanderAccountReturnBatch(
        number, form, header[18:32], header[32:52], header[52:72], trailer[59:65],
        _occurrences(header), _occurrences(trailer), total, payments, "30",
    )


def parse_santander_payroll_return(content: bytes, *, production: bool = False) -> SantanderAccountReturn:
    """Lê folha Santander C/30 para conferência; baixa aguarda retorno homologado."""
    rows, version, sequence, generated_on, codes, _confirmed = _read_santander_file(content, production)
    header, trailer = rows[0], rows[-1]
    if not _payroll_file_controls(header, trailer):
        raise ValueError("Esperado retorno Santander de folha com cadastro e controles CNAB válidos.")
    batches = _read_lots(
        rows,
        partial(_parse_payroll_batch, generated_on=generated_on, identity=header[17:102], file_controls=True),
        False,
        "Esperado ao menos um lote de folha salarial Santander.",
    )
    return SantanderAccountReturn(version, sequence, generated_on, codes, batches)
