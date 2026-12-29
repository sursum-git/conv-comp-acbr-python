"""Leitura de retornos Caixa de folha salarial 080/C/30/01/041."""

from ._account_return import identifiable_text
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from .caixa_account_return import (
    CaixaAccountReturn,
    CaixaAccountReturnBatch,
    _account,
    _digits,
    _document,
    _file_matches_payment_profile,
    _payment,
    _positive,
    _read_caixa_return,
)


_PAYROLL_COMMITMENTS = frozenset(("02", "06"))


def _valid_time(value: str) -> bool:
    return (
        value.isascii()
        and value.isdigit()
        and value[:2] < "24"
        and value[2:4] < "60"
        and value[4:6] < "60"
    )


def _payroll_file_controls(header: str, trailer: str) -> bool:
    return (
        _file_matches_payment_profile(header)
        and _document(header[17:32])
        and _positive(header[32:38])
        and _digits(header[38:40])
        and header[40] in ("P", "T")
        and _account(header[52:72])
        and identifiable_text(header[72:102])
        and _read_date(header[143:151]) is not None
        and _valid_time(header[151:157])
        and header[171:225] == " " * 54
        and trailer[8:17] == " " * 9
        and trailer[29:] == "000000" + " " * 205
    )


def _payroll_batch_controls(header: str, trailer: str, file_header: str) -> bool:
    return (
        header[16] == " "
        and header[17:38] == file_header[17:38]
        and header[38:40] in _PAYROLL_COMMITMENTS
        and _digits(header[40:44])
        and header[44:46] == file_header[38:40]
        and header[46:52] == " " * 6
        and header[52:72] == file_header[52:72]
        and header[72:102] == file_header[72:102]
        and header[102:172] == " " * 70
        and header[172:177] == "00000"
        and header[177:212] == " " * 35
        and header[212:220] == "0" * 8
        and header[220:230] == " " * 10
        and trailer[8:17] == " " * 9
        and trailer[41:65] == "0" * 24
        and trailer[65:230] == " " * 165
    )


def _payroll_payment(rows: list[str], generated_on):
    if (
        len(rows) not in (2, 3)
        or rows[1][13] != "B"
        or (len(rows) == 3 and rows[2][13] != "Z")
    ):
        raise ValueError("Retorno Caixa C/30 exige segmento B e aceita Z somente após cada A.")
    return _payment(rows, "01", False, generated_on)


def _payroll_batch(number: int, rows: list[str], _production: bool, *, generated_on, file_header: str):
    if len(rows) < 4:
        raise ValueError(f"Lote {number}: esperado header, A/B e trailer de folha Caixa.")
    header, trailer = rows[0], rows[-1]
    if (
        header[7:16] != "1C3001041"
        or not _payroll_batch_controls(header, trailer, file_header)
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(
            f"Lote {number}: esperado retorno Caixa C/30/01, compromisso 02 ou 06, versão 041 e controles válidos."
        )
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    groups = tuple(_physical_groups(number, rows[1:-1], "ABZ"))
    payments = tuple(_payroll_payment(group, generated_on) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = [payment.scheduled_amount for payment in payments if payment.movement == "0"]
    all_amounts = [payment.scheduled_amount for payment in payments]
    # A Caixa informa que devolve o trailer recebido. Na exclusão, a própria
    # remessa de folha pode levar o total dos salários em vez de zero.
    valid_total = None not in amounts and total == sum(amounts)
    if None not in all_amounts:
        valid_total = valid_total or total == sum(all_amounts)
    if (
        total is None
        or not valid_total
        or any(payment.movement not in ("0", "9") for payment in payments)
    ):
        raise ValueError(f"Lote {number}: total financeiro ou movimento inválido no retorno de folha Caixa.")
    return CaixaAccountReturnBatch(
        number,
        "01",
        header[18:32],
        header[32:44],
        header[52:72],
        header_codes,
        trailer_codes,
        total,
        payments,
    )


def parse_caixa_payroll_return(content: bytes, *, production: bool = False) -> CaixaAccountReturn:
    """Lê folha Caixa C/30 para conferência; baixa aguarda retorno homologado."""
    version, sequence, generated_on, environment, _candidate, batches = _read_caixa_return(
        content,
        production,
        _payroll_batch,
        "Esperado ao menos um lote de folha salarial Caixa.",
        file_controls=_payroll_file_controls,
    )
    return CaixaAccountReturn(version, sequence, generated_on, environment, batches)
