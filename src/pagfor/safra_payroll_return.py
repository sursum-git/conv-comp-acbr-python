"""Leitura de retorno da folha Safra Produto 590 (422/103/C/30/01/046)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import (
    AccountReturn,
    AccountReturnBatch,
    AccountReturnPayment,
    ReturnAuthentication,
    identifiable_text,
    read_authentication,
    unique_account_identities,
)
from ._cnab240_return import (
    _document,
    _occurrences,
    _physical_groups,
    _positive_digits,
    _raw_occurrences_are_blank_or_confirmed,
    _read_amount,
    _read_date,
    _read_lots,
    _read_rows,
)


_BANK = "422"
_FILE_VERSION = "103"
_BATCH_VERSION = "046"
_BANK_NAME = "BANCO SAFRA S/A".ljust(30)


@dataclass(frozen=True, slots=True)
class SafraPayrollReturnEmployee:
    """Dados do segmento B; o campo final não é interpretado como ocorrências."""

    sequence: int
    registration_type: str
    registration_number: str
    employee_registration: str
    email: str
    mobile_phone: str
    ispb: str
    raw_b_complement: str
    occurrences: tuple[str, ...]
    raw_occurrences: str
    raw_segment_b: str = field(default="", repr=False, kw_only=True)


@dataclass(frozen=True, slots=True)
class SafraPayrollReturnAuthentication(ReturnAuthentication):
    """Autenticação e protocolo do segmento Z Safra."""


@dataclass(frozen=True, slots=True)
class SafraPayrollReturnPayment(AccountReturnPayment):
    """Pagamento de folha Safra, incluindo empregado e comprovante Z."""

    employee: SafraPayrollReturnEmployee
    authentication: SafraPayrollReturnAuthentication | None
    payment_information: str
    employee_status: str
    portability: str
    is_settled: bool


@dataclass(frozen=True, slots=True)
class SafraPayrollReturnBatch(AccountReturnBatch):
    """Lote exclusivo de folha salarial Safra."""

    payments: tuple[SafraPayrollReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SafraPayrollReturn(AccountReturn):
    """Arquivo de retorno de folha Safra Produto 590."""

    batches: tuple[SafraPayrollReturnBatch, ...]
    header_occurrences: tuple[str, ...] = field(default=(), kw_only=True)
    trailer_occurrences: tuple[str, ...] = field(default=(), kw_only=True)
    raw_header_occurrences: str = field(default="", kw_only=True)
    raw_trailer_occurrences: str = field(default="", kw_only=True)


def _employee(row: str) -> SafraPayrollReturnEmployee:
    if (
        row[14:17] != " " * 3
        or not _document(row[17], row[18:32])
        or row[137:147] != " " * 10
        or row[197:207] != " " * 10
        or row[218:225] != "0" * 7
        or row[226:232] != "0" * 6
        or not (row[232:240] == " " * 8 or (row[232:240].isascii() and row[232:240].isdigit()))
    ):
        raise ValueError("Segmento B de folha Safra inválido.")
    return SafraPayrollReturnEmployee(
        int(row[8:13]), row[17], row[18:32], row[127:137].rstrip(" "), row[147:197].rstrip(" "),
        row[207:218].rstrip(" "), row[232:240].rstrip(" "), row[14:230], (), row[230:],
        raw_segment_b=row,
    )


def _payment(rows: list[str], *, production: bool) -> SafraPayrollReturnPayment:
    if len(rows) not in (2, 3) or rows[1][13] != "B" or (len(rows) == 3 and rows[2][13] != "Z"):
        raise ValueError("Esperado segmento B obrigatório e Z opcional após A no retorno de folha Safra.")
    a, b, *extra = rows
    if (
        a[101:104] != "BRL"
        or not (a[104:119].isascii() and a[104:119].isdigit())
        or a[211:217] != " " * 6
        or a[224:226] != " " * 2
    ):
        raise ValueError("Segmento A de folha Safra inválido.")
    employee = _employee(b)
    z = extra[0] if extra else None
    if z is not None and z[103:230] != " " * 127:
        raise ValueError("Segmento Z de folha Safra inválido.")
    authentication = None if z is None else read_authentication(z, SafraPayrollReturnAuthentication)
    scheduled_date, effective_date = _read_date(a[93:101]), _read_date(a[154:162])
    scheduled_amount, effective_amount = _read_amount(a[119:134]), _read_amount(a[162:177])
    occurrences = _occurrences(a)
    portability = a[226:229].rstrip(" ")
    settled = (
        production
        and a[14:17] == "000"
        and occurrences == ("00",)
        and identifiable_text(a[134:154].rstrip(" "))
        and scheduled_date is not None
        and effective_date is not None
        and scheduled_date <= effective_date
        and scheduled_amount is not None
        and scheduled_amount > Decimal("0")
        and effective_amount == scheduled_amount
        and authentication is not None
        and _raw_occurrences_are_blank_or_confirmed(z[230:])
        and identifiable_text(authentication.code)
        and identifiable_text(authentication.protocol)
        and portability == "NAO"
    )
    return SafraPayrollReturnPayment(
        sequence=int(a[8:13]),
        movement=a[14],
        instruction=a[15:17],
        clearing_house=a[17:20],
        beneficiary_bank=a[20:23],
        beneficiary_account=a[23:43],
        beneficiary_name=a[43:73].rstrip(" "),
        payer_reference=a[73:93].rstrip(" "),
        our_number=a[134:154].rstrip(" "),
        scheduled_date=scheduled_date,
        scheduled_amount=scheduled_amount,
        effective_date=effective_date,
        effective_amount=effective_amount,
        ted_purpose=a[219:224],
        occurrences=occurrences,
        beneficiary_document_type=employee.registration_type,
        beneficiary_document=employee.registration_number,
        raw_b_complement=b[14:230],
        employee=employee,
        authentication=authentication,
        payment_information=a[177:211].rstrip(" "),
        employee_status=a[217:219],
        portability=portability,
        is_settled=settled,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, identity: str) -> SafraPayrollReturnBatch:
    if len(rows) < 4:
        raise ValueError(f"Lote {number}: esperado header, A/B e trailer de folha Safra.")
    header, trailer = rows[0], rows[-1]
    if (
        header[7:16] != "1C3001046"
        or header[16] != " "
        or header[17:102] != identity
        or header[102:106] != "HD01"
        or header[106:142] != " " * 36
        or header[222:224] != "01"
        or header[224:230] != " " * 6
        or trailer[7] != "5"
        or trailer[8:17] != " " * 9
        or trailer[17:23] != f"{len(rows):06d}"
        or trailer[41:230] != " " * 189
    ):
        raise ValueError(f"Lote {number}: esperado retorno Safra C/30/01/046 e controles válidos.")
    groups = tuple(_physical_groups(number, rows[1:-1], "ABZ"))
    payments = tuple(_payment(group, production=production) for group in groups)
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento de folha Safra.")
    total = _read_amount(trailer[23:41])
    amounts = tuple(payment.scheduled_amount for payment in payments)
    if (total is None or None in amounts or total != sum(amounts)
            or not _raw_occurrences_are_blank_or_confirmed(header[230:])
            or not _raw_occurrences_are_blank_or_confirmed(trailer[230:])):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return SafraPayrollReturnBatch(
        number, "01", _BATCH_VERSION, header[18:32], header[32:52].rstrip(" "), header[52:72],
        _occurrences(header), _occurrences(trailer), total, payments,
    )


def _valid_time(value: str) -> bool:
    return (
        value.isascii()
        and value.isdigit()
        and int(value[:2]) < 24
        and int(value[2:4]) < 60
        and int(value[4:]) < 60
    )


def _company_identity(identity: str) -> bool:
    return (
        _document(identity[0], identity[1:15])
        and identifiable_text(identity[15:35].rstrip(" "))
        and identity[35:40].isascii() and identity[35:40].isdigit()
        and identity[40] == " "
        and identity[41:53].isascii() and identity[41:53].isdigit()
        and identity[53].isascii() and identity[53].isalnum()
        and identity[54] == " "
        and identifiable_text(identity[55:85].rstrip(" "))
    )


def _file_controls(header: str, trailer: str) -> bool:
    return (
        header[8:17] == " " * 9
        and _company_identity(header[17:102])
        and header[102:132] == _BANK_NAME
        and header[132:142] == " " * 10
        and header[142] == "2"
        and _read_date(header[143:151]) is not None
        and _valid_time(header[151:157])
        and header[163:166] == _FILE_VERSION
        and header[166:171] == "00000"
        and header[211:230] == " " * 19
        and trailer[8:17] == " " * 9
        and trailer[29:35] == "000000"
        and trailer[35:230] == " " * 195
    )


def parse_safra_payroll_return(content: bytes, *, production: bool = False) -> SafraPayrollReturn:
    """Lê o retorno Produto 590 e só sinaliza baixa sob controles homologáveis."""
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    if not content.endswith(b"\r\n\x1a"):
        raise ValueError("O retorno de folha Safra deve terminar com CRLF e Ctrl-Z.")
    body = content[:-1]
    if b"\n" in body.replace(b"\r\n", b""):
        raise ValueError("O retorno de folha Safra deve usar CRLF em todos os registros.")
    rows = _read_rows(body, _BANK.encode(), "Safra")
    if len(rows) < 2 or rows[0][:8] != "42200000" or rows[-1][:8] != "42299999":
        raise ValueError("Esperado retorno de folha Safra com cabeçalho e trailer válidos.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    header_occurrences = _occurrences(header)
    trailer_occurrences = _occurrences(trailer)
    if not _positive_digits(sequence) or not _file_controls(header, trailer):
        raise ValueError("Esperado retorno Safra Produto 590 versão 103 e controles de arquivo válidos.")
    batches = _read_lots(
        rows,
        partial(_parse_batch, identity=header[17:102]),
        production,
        "Esperado ao menos um lote de folha salarial Safra.",
    )
    batches = unique_account_identities(batches, normalize=lambda value: value or None)
    if not (_raw_occurrences_are_blank_or_confirmed(header[230:])
            and _raw_occurrences_are_blank_or_confirmed(trailer[230:])):
        batches = tuple(replace(batch, payments=tuple(replace(payment, is_settled=False)
                                                    for payment in batch.payments)) for batch in batches)
    return SafraPayrollReturn(
        _FILE_VERSION, int(sequence), _read_date(header[143:151]), batches,
        header_occurrences=header_occurrences, trailer_occurrences=trailer_occurrences,
        raw_header_occurrences=header[230:], raw_trailer_occurrences=trailer[230:],
    )
