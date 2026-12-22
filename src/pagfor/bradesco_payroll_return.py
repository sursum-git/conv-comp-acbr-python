"""Retorno Multipag Bradesco de folha salarial C/30/01/045."""

from ._cnab240_return import _occurrences, _physical_groups, _read_amount
from .bradesco_account_return import (
    BradescoAccountReturn,
    BradescoAccountReturnBatch,
    _account,
    _digits,
    _document,
    _identifier,
    _payment,
    _read_multipag_return,
)


def _payroll_origin(identity: str) -> bool:
    return (
        _document(identity[0], identity[1:15])
        and _identifier(identity[15:35])
        and _account(identity[35:55])
        and bool(identity[55:85].strip())
    )


def _payroll_batch(number: int, rows: list[str], _production: bool, *, file_header: str, generated_on):
    if len(rows) < 3:
        raise ValueError(f"Lote {number}: esperado header, segmento A e trailer de folha Bradesco.")
    header, trailer = rows[0], rows[-1]
    identity = file_header[17:102]
    if (
        header[7:16] != "1C3001045"
        or header[16] != " "
        or header[17:102] != identity
        or not _payroll_origin(identity)
        or header[222:230] != "01" + " " * 6
        or trailer[7] != "5"
        or trailer[8:17] != " " * 9
        or trailer[17:23] != f"{len(rows):06d}"
        or trailer[41:59] != "0" * 18
        or not _digits(trailer[59:65])
        or trailer[65:230] != " " * 165
    ):
        raise ValueError(f"Lote {number}: esperado retorno Bradesco C/30/01, versão 045 e controles válidos.")

    groups = tuple(_physical_groups(number, rows[1:-1], "ABC5Z"))
    payments = tuple(_payment(group, header, False, generated_on) for group in groups)
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento A de folha Bradesco.")

    total = _read_amount(trailer[23:41])
    total_cents = trailer[23:41]
    payment_cents = tuple(group[0][119:134] for group in groups)
    if (
        total is None
        or not total_cents.isascii()
        or not total_cents.isdigit()
        or any(not amount.isascii() or not amount.isdigit() for amount in payment_cents)
        or int(total_cents) != sum(int(amount) for amount in payment_cents)
    ):
        raise ValueError(f"Lote {number}: total financeiro divergente ou inválido no trailer de folha Bradesco.")

    return BradescoAccountReturnBatch(
        number,
        "01",
        header[18:32],
        header[32:52],
        header[52:72],
        trailer[59:65],
        _occurrences(header),
        _occurrences(trailer),
        total,
        payments,
    )


def parse_bradesco_payroll_return(content: bytes, *, production: bool = False) -> BradescoAccountReturn:
    """Lê folha Bradesco C/30 para conferência; baixa aguarda retorno homologado."""
    version, sequence, generated_on, marker, _candidate, batches = _read_multipag_return(
        content,
        production,
        _payroll_batch,
        "Esperado ao menos um lote de folha salarial Bradesco.",
    )
    if marker != "   ":
        raise ValueError("Esperado retorno de folha Bradesco sem marcador Pix.")
    return BradescoAccountReturn(version, sequence, generated_on, marker, batches)

