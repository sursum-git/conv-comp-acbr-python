"""Alegação do pagador Multipag Bradesco C/29/010, extensão pelo manual v6.

Esta operação depende de contratação e homologação; não comprova paridade ACBr.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from ._boleto_return import _valid_barcode_digit
from ._cnab240 import _InvalidField, _InvalidRecordWidth, _cents, _date_field, _digits, _record, _text
from ._cnab240_return import _occurrences, _read_lots
from .bradesco import _bradesco_payment_header, _company_fields
from .bradesco_account_return import _read_multipag_rows
from .diagnostics import Diagnostic, GenerationResult
from .models import Company, PaymentRemittance


_DATE_CODES = frozenset(f"03{i:02}" for i in range(1, 7))
_VALUE_CODES = frozenset(("0501", "0502"))
_TEXT_CODES = frozenset(("0409", "0617"))
_CODES = (frozenset(f"01{i:02}" for i in range(1, 10))
          | frozenset(f"02{i:02}" for i in range(1, 9)) | _DATE_CODES
          | frozenset(f"04{i:02}" for i in range(1, 10))
          | frozenset(f"05{i:02}" for i in range(1, 6))
          | frozenset(f"06{i:02}" for i in range(1, 18)))


@dataclass(frozen=True, slots=True)
class BradescoDdaClaim:
    """Alegação sobre boleto identificado por código de barras de 44 dígitos."""

    barcode: str
    code: str
    standard: str = "02"
    message: str = ""
    occurrence_date: date | None = None
    amount: Decimal | None = None


@dataclass(frozen=True, slots=True)
class BradescoDdaClaimReturnEntry:
    sequence: int
    barcode: str
    standard: str
    code: str
    complement: str
    occurrences: tuple[str, ...]
    raw: str


@dataclass(frozen=True, slots=True)
class BradescoDdaClaimReturnBatch:
    number: int
    company_registration_type: str
    company_registration_number: str
    agreement_code: str
    claims: tuple[BradescoDdaClaimReturnEntry, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class BradescoDdaClaimReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[BradescoDdaClaimReturnBatch, ...]


def _claim_line(claim: BradescoDdaClaim, sequence: int) -> str:
    if not isinstance(claim, BradescoDdaClaim):
        raise _InvalidField("claims", "Informe alegações BradescoDdaClaim.")
    barcode = _digits(claim.barcode, 44, "barcode", exact=True)
    if barcode[:3] == "000" or barcode[3] != "9" or not _valid_barcode_digit(barcode):
        raise _InvalidField("barcode", "Informe código de barras de boleto em reais com banco e DV válidos.")
    if not isinstance(claim.code, str) or claim.code not in _CODES:
        raise _InvalidField("code", "Informe um código de alegação A001 do manual Bradesco.")
    if claim.standard not in ("01", "02"):
        raise _InvalidField("standard", "Informe 01 para formato livre ou 02 para ocorrência estruturada.")
    if claim.standard == "01":
        if claim.occurrence_date is not None or claim.amount is not None:
            raise _InvalidField("standard", "O formato livre usa apenas a mensagem de ocorrência.")
        complement = _text(claim.message, 150, "message")
    else:
        needs_date, needs_amount, needs_text = claim.code in _DATE_CODES, claim.code in _VALUE_CODES, claim.code in _TEXT_CODES
        if (claim.occurrence_date is not None) != needs_date:
            raise _InvalidField("occurrence_date", "A data deve ser informada somente para códigos 0301 a 0306.")
        if (claim.amount is not None) != needs_amount:
            raise _InvalidField("amount", "O valor deve ser informado somente para códigos 0501 e 0502.")
        if not isinstance(claim.message, str) or bool(claim.message.strip()) != needs_text:
            raise _InvalidField("message", "Informe complemento somente para os códigos 0409 e 0617.")
        occurrence_date = _date_field(claim.occurrence_date, "occurrence_date") if needs_date else " " * 8
        amount = f"{_cents(claim.amount, 'amount'):015d}" if needs_amount else "0" * 15
        message = _text(claim.message, 127, "message") if needs_text else " " * 127
        complement = occurrence_date + amount + message
    return _record("23700013", f"{sequence:05d}", "Y 4002", barcode, claim.standard, claim.code,
                   complement, " " * 21)


def generate_bradesco_dda_claims(company: Company, sequence: int, generated_at: datetime,
                                  claims: tuple[BradescoDdaClaim, ...]) -> GenerationResult:
    """Gera arquivo de alegações DDA. Aceitação depende do convênio Bradesco."""
    try:
        if type(sequence) is not int or not 1 <= sequence <= 999999:
            raise _InvalidField("sequence", "Informe sequência de 1 a 999999.")
        if not isinstance(generated_at, datetime):
            raise _InvalidField("generated_at", "Informe data e hora de geração.")
        if not isinstance(claims, tuple) or not 1 <= len(claims) <= 99999:
            raise _InvalidField("claims", "Informe uma tupla com 1 a 99999 alegações.")
        company_fields = _company_fields(company)
        remittance = PaymentRemittance(company, sequence, generated_at, ())
        header = _bradesco_payment_header(remittance, company_fields)
        batch = _record("23700011C29  010 ", company_fields[:1], "0", company_fields[1:], " " * 137)
        details = [_claim_line(claim, index) for index, claim in enumerate(claims, 1)]
        trailer = _record("23700015", " " * 9, f"{len(details) + 2:06d}", " " * 217)
        file_trailer = _record("23799999", " " * 9, "000001", f"{len(details) + 4:06d}", "000000", " " * 205)
        content = ("\r\n".join((header, batch, *details, trailer, file_trailer)) + "\r\n").encode("ascii")
        return GenerationResult(content=content)
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def _return_batch(number: int, rows: list[str], _: bool) -> BradescoDdaClaimReturnBatch:
    head, tail = rows[0], rows[-1]
    if (len(rows) < 3 or head[7:17] != "1C29  010 " or head[103:] != " " * 137
            or tail[7] != "5" or tail[8:17] != " " * 9 or tail[17:23] != f"{len(rows):06d}"
            or tail[59:] != " " * 181):
        raise ValueError(f"Lote {number}: esperado retorno Bradesco C/29/010 com contagem válida.")
    entries = []
    for index, row in enumerate(rows[1:-1], 1):
        if (row[7:13] != f"3{index:05d}" or row[13:19] != "Y 4002" or row[219:230] != " " * 11
                or not row[19:63].isascii() or not row[19:63].isdigit() or row[63:65] not in ("01", "02")
                or not row[65:69].isascii() or not row[65:69].isdigit()):
            raise ValueError(f"Lote {number}: segmento Y-02 inválido na sequência {index}.")
        entries.append(BradescoDdaClaimReturnEntry(index, row[19:63], row[63:65], row[65:69], row[69:219],
                                                   _occurrences(row), row))
    return BradescoDdaClaimReturnBatch(number, head[17], head[18:33], head[33:53].rstrip(" "),
                                        tuple(entries), head, tail)


def parse_bradesco_dda_claim_return(content: bytes) -> BradescoDdaClaimReturn:
    """Lê a resposta de alegação sem presumir aceite pela ocorrência."""
    rows, version, sequence, generated, marker = _read_multipag_rows(content)
    if marker != "   ":
        raise ValueError("Retorno de alegação Bradesco não deve indicar arquivo Pix.")
    batches = _read_lots(rows, _return_batch, False, "Esperado lote de alegações Bradesco.")
    return BradescoDdaClaimReturn(version, sequence, generated, batches)
