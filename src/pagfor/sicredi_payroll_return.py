"""Leitura de retornos Sicredi de folha salarial 082/C/30/01/042."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturn, AccountReturnBatch, AccountReturnPayment, ReturnAuthentication, read_authentication
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class SicrediPayrollReturnAuthentication(ReturnAuthentication):
    pass


@dataclass(frozen=True, slots=True)
class SicrediPayrollReturnPayment(AccountReturnPayment):
    authentication: SicrediPayrollReturnAuthentication | None
    is_settled: bool
    message: str = ""


@dataclass(frozen=True, slots=True)
class SicrediPayrollReturnBatch(AccountReturnBatch):
    payments: tuple[SicrediPayrollReturnPayment, ...]
    message: str = ""


@dataclass(frozen=True, slots=True)
class SicrediPayrollReturn(AccountReturn):
    batches: tuple[SicrediPayrollReturnBatch, ...]


def _positive_digits(value: str) -> bool:
    return value.isascii() and value.isdigit() and bool(value.strip("0"))


def _payment(rows: list[str]) -> SicrediPayrollReturnPayment:
    if len(rows) not in (2, 3) or rows[1][13] != "B" or (len(rows) == 3 and rows[2][13] != "Z"):
        raise ValueError("Esperado segmento B obrigatório e Z opcional após A no retorno de folha Sicredi.")
    a, b, *extra = rows
    z = extra[0] if extra else None
    authentication = None if z is None else read_authentication(z, SicrediPayrollReturnAuthentication)
    scheduled, effective = _read_date(a[93:101]), _read_date(a[154:162])
    amount, paid = _read_amount(a[119:134]), _read_amount(a[162:177])
    return SicrediPayrollReturnPayment(
        int(a[8:13]), a[14], a[15:17], a[17:20], a[20:23], a[23:43], a[43:73].rstrip(" "),
        a[73:93].rstrip(" "), a[134:154].rstrip(" "), scheduled, amount, effective, paid, a[219:224],
        _occurrences(a), b[17], b[18:32], b[14:], authentication, False, a[177:217].rstrip(" "),
    )


def _parse_batch(number: int, rows: list[str], _production: bool, *, identity: str) -> SicrediPayrollReturnBatch:
    if len(rows) < 4:
        raise ValueError(f"Lote {number}: esperado header, A/B e trailer de folha Sicredi.")
    header, trailer = rows[0], rows[-1]
    if (header[7:16] != "1C3001042" or header[16] != " " or header[17:102] != identity
            or trailer[7] != "5" or trailer[8:17] != " " * 9
            or trailer[17:23] != f"{len(rows):06d}" or trailer[41:59] != "0" * 18
            or trailer[59:65] != " " * 6 or trailer[65:230] != " " * 165):
        raise ValueError(f"Lote {number}: esperado retorno Sicredi C/30/01, versão 042 e controles válidos.")
    groups = tuple(_physical_groups(number, rows[1:-1], "ABZ"))
    payments = tuple(_payment(group) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = tuple(payment.scheduled_amount for payment in payments)
    if total is None or None in amounts or total != sum(amounts):
        raise ValueError(f"Lote {number}: total financeiro divergente ou inválido no trailer de folha Sicredi.")
    return SicrediPayrollReturnBatch(
        number, "01", "042", header[18:32], header[32:39].rstrip(" "), header[52:72],
        _occurrences(header), _occurrences(trailer), total, payments, header[102:142].rstrip(" "),
    )


def parse_sicredi_payroll_return(content: bytes, *, production: bool = False) -> SicrediPayrollReturn:
    """Lê folha Sicredi 082/042 para conferência; baixa automática aguarda homologação real."""
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_rows(content, b"748", "Sicredi")
    if len(rows) < 2 or rows[0][:8] != "74800000" or rows[-1][:8] != "74899999":
        raise ValueError("Esperado arquivo de retorno de folha Sicredi com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (header[8:17] != " " * 9 or header[102:132] != "SICREDI".ljust(30) or header[132:142] != " " * 10
            or header[142] != "2" or header[151:157] != " " * 6 or header[163:166] != "082"
            or header[166:171] not in ("01600", "06250") or header[171:191] != " " * 20
            or header[211:240] != " " * 29 or not _positive_digits(sequence)
            or trailer[8:17] != " " * 9 or trailer[29:35] != "000000" or trailer[35:] != " " * 205):
        raise ValueError("Esperado retorno Sicredi de folha versão 082 e controles de arquivo válidos.")
    batches = _read_lots(
        rows, partial(_parse_batch, identity=header[17:102]), production,
        "Esperado ao menos um lote de folha salarial Sicredi.",
    )
    if len(batches) > 70:
        raise ValueError("O retorno de folha Sicredi excede 70 lotes.")
    return SicrediPayrollReturn("082", int(sequence), _read_date(header[143:151]), batches)
