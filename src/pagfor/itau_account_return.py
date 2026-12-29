"""Conciliação do retorno Itaú SISPAG de fornecedores em conta, DOC e TED."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial
from itertools import groupby

from ._cnab240_return import _check_duplicate_keys, _occurrences, _read_amount, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class ItauReturnBeneficiary:
    registration_type: str
    registration_number: str
    street: str
    street_number: str
    address_complement: str
    neighborhood: str
    city: str
    postal_code: str
    state: str
    email: str
    raw_tail: str
    occurrences: tuple[str, ...] | None


@dataclass(frozen=True, slots=True)
class ItauReturnInvoice:
    reference: str
    due_date: date | None
    nominal_amount: Decimal | None
    csll: Decimal | None
    pis: Decimal | None
    income_tax: Decimal | None
    iss: Decimal | None
    cofins: Decimal | None
    discount: Decimal | None
    abatement: Decimal | None
    other_deductions: Decimal | None
    interest: Decimal | None
    fine: Decimal | None
    other_additions: Decimal | None
    occurrences: tuple[str, ...] | None = None

    def _unadjusted(self) -> bool:
        adjustments = (self.csll, self.pis, self.income_tax, self.iss, self.cofins, self.discount, self.abatement,
                       self.other_deductions, self.interest, self.fine, self.other_additions)
        return self.nominal_amount is not None and self.due_date is not None and all(v == 0 for v in adjustments)


@dataclass(frozen=True, slots=True)
class ItauReturnAuthentication:
    code: str
    payer_reference: str
    our_number: str


@dataclass(frozen=True, slots=True)
class ItauReturnRawComplement:
    """Complemento de retorno Itaú preservado sem interpretação posicional."""

    sequence: int
    segment: str
    raw_complement: str
    raw_record: str = ""


@dataclass(frozen=True, slots=True)
class ItauReturnPix:
    """Dados do B Pix recebidos, preservados para conferência."""

    initiation: str
    registration_type: str
    registration_number: str
    transaction_id: str
    message: str
    key: str
    occurrences: tuple[str, ...]
    raw_segment: str


@dataclass(frozen=True, slots=True)
class ItauReturnElectronicInvoice:
    """Dados de identificação da forma 32 preservados para conferência."""

    identification_type: str
    identification: str
    raw_segment: str


@dataclass(frozen=True, slots=True)
class ItauAccountReturnPayment:
    sequence: int
    movement: str
    clearing_house_code: str
    beneficiary_bank: str
    destination_account: str
    beneficiary_name: str
    payer_reference: str
    our_number: str
    payment_date: date | None
    payment_amount: Decimal | None
    currency: str
    effective_date: date | None
    effective_amount: Decimal | None
    bank_document: str
    registration_number: str
    occurrences: tuple[str, ...]
    beneficiary_information: ItauReturnBeneficiary | None
    invoices: tuple[ItauReturnInvoice, ...]
    authentication: ItauReturnAuthentication | None
    is_settled: bool
    raw_complements: tuple[ItauReturnRawComplement, ...] = ()
    pix: ItauReturnPix | None = None
    pix_transfer_type: str | None = None
    raw_pix_a: str | None = None
    electronic_invoice: ItauReturnElectronicInvoice | None = None
    raw_segment_a: str = field(default="", repr=False, compare=False, kw_only=True)
    payment_information: str | None = field(default=None, kw_only=True)
    doc_purpose: str | None = field(default=None, kw_only=True)
    employee_status: str | None = field(default=None, kw_only=True)
    ted_purpose: str | None = field(default=None, kw_only=True)
    beneficiary_notice: str | None = field(default=None, kw_only=True)


@dataclass(frozen=True, slots=True)
class ItauAccountReturnBatch:
    number: int
    form: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[ItauAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class ItauAccountReturn:
    file_version: str
    generated_on: date | None
    batches: tuple[ItauAccountReturnBatch, ...]


_INTERNAL = {"01", "05", "06"}
_EXTERNAL = {"03", "07", "41", "43"}
_ORDER_PAYMENT = {"02", "10", "11"}
_INCLUSIONS = {"000", "001", "002", "003"}


def _positive(value: str) -> bool:
    return value.isascii() and value.isdigit() and int(value) > 0


def _identified_origin(header: str) -> bool:
    return (header[17] in "12" and _positive(header[18:32]) and _positive(header[52:57])
            and _positive(header[58:70]) and header[71] in "0123456789")


def _matches_account(row: str, form: str) -> bool:
    bank = row[20:23]
    if row[17:20] != "000" or row[112:114] not in ("  ", "00") or not _positive(bank) or not row[43:73].strip():
        return False
    internal = bank in ("341", "409")
    if internal != (form in _INTERNAL) or row[28] != " " or not _positive(row[23:28]) or not _positive(row[29:41]):
        return False
    if internal:
        return row[23] == "0" and row[29:35] == "000000" and row[41] == " " and row[42] in "0123456789"
    digits = row[41:43].lstrip(" ")
    return bool(digits) and digits.isascii() and digits.isalnum()


def _invoice(row: str) -> ItauReturnInvoice:
    # Onze valores sucessivos em centavos, do nominal aos outros acréscimos.
    values = [_read_amount(row[start:start + 15]) for start in range(45, 210, 15)]
    return ItauReturnInvoice(row[210:230].rstrip(" "), _read_date(row[37:45]), values[0],
                             _read_amount(row[14:29]), *values[1:])


def _beneficiary(row: str, chamber: str) -> ItauReturnBeneficiary:
    # A nota 35 também usa estas posições para ISPB na câmara 888.
    codes = None if chamber == "888" else _occurrences(row)
    return ItauReturnBeneficiary(row[17], row[18:32], row[32:62].rstrip(" "), row[62:67], row[67:82].rstrip(" "),
                                 row[82:97].rstrip(" "), row[97:117].rstrip(" "), row[117:125], row[125:127],
                                 row[127:227].rstrip(" "), row[230:240], codes)


def _payment(sequence: int, rows: list[str], form: str, production: bool,
             generated_on: date | None, *, service: str = "20") -> ItauAccountReturnPayment:
    row = rows[0]
    if row[13] != "A":
        raise ValueError(f"Pagamento {sequence}: esperado segmento A.")
    codes = _occurrences(row)
    payer, ours = row[73:93].rstrip(" "), row[134:149].rstrip(" ")
    scheduled, effective = _read_date(row[93:101]), _read_date(row[154:162])
    amount, paid = _read_amount(row[119:134]), _read_amount(row[162:177])
    movement = row[14:17]
    identity_check = (movement == "000" or (movement in _INCLUSIONS and form in _INTERNAL and _positive(row[203:217])
                      and (movement != "001" or row[203:206] == "000")
                      and (movement != "003" or row[211:217] == "000000")))
    settled = (production and form not in _ORDER_PAYMENT and identity_check and set(codes) == {"00"}
               and row[101:104] in ("REA", "009")
               and bool(ours.strip(" 0")) and _matches_account(row, form) and scheduled is not None
               and effective is not None and generated_on is not None and scheduled <= effective <= generated_on
               and amount is not None and amount > 0 and amount == paid)
    document = row[203:217]
    if document.strip(" 0") and not (document.isascii() and document.isdigit()):
        # O retorno com inscrição alfanumérica exige conferência até homologação.
        settled = False
    beneficiary, invoices, authentication, settled = _read_complements(
        rows[1:], sequence, row[17:20], row[203:217], payer, ours, amount, settled,
    )
    electronic_invoice = (ItauReturnElectronicInvoice(row[217], row[177:191], row)
                          if form == "32" else None)
    return ItauAccountReturnPayment(
        sequence, row[14:17], row[17:20], row[20:23], row[23:43], row[43:73].rstrip(" "), payer, ours,
        scheduled, amount, row[101:104], effective, paid, row[197:203], row[203:217], codes,
        beneficiary, invoices, authentication, settled if form != "32" else False,
        electronic_invoice=electronic_invoice,
        raw_segment_a=row,
        payment_information=row[177:197].rstrip(" ") if form != "32" else None,
        doc_purpose=row[217:219] if service == "20" and form == "03" else None,
        employee_status=row[217:219] if service == "30" and form == "01" else None,
        ted_purpose=row[219:224] if service == "20" and form in ("41", "43") else None,
        beneficiary_notice=row[229] if form != "32" else None,
    )


def _authentication(detail: str, payer: str, ours: str) -> tuple[ItauReturnAuthentication, bool]:
    auth = ItauReturnAuthentication(detail[14:78].rstrip(" "), detail[78:98].rstrip(" "), detail[103:118].rstrip(" "))
    return auth, (bool(auth.code) and auth.payer_reference == payer and auth.our_number == ours
                  and detail[98:103] == " " * 5 and detail[118:240] == " " * 122)


def _read_complements(rows: list[str], sequence: int, chamber: str, document: str, payer: str, ours: str,
                      amount: Decimal | None, settled: bool, *, invoice_occurrences: bool = False):
    beneficiary = authentication = None
    invoices = []
    for detail in rows:
        segment = detail[13]
        if segment == "B" and beneficiary is None and not invoices and authentication is None and detail[14:17] == "   ":
            beneficiary = _beneficiary(detail, chamber)
            settled = (settled and beneficiary.occurrences is not None and set(beneficiary.occurrences) <= {"00"}
                       and beneficiary.registration_type in ("1", "2") and _positive(beneficiary.registration_number)
                       and (not _positive(document) or document == beneficiary.registration_number))
        elif segment == "C" and authentication is None:
            invoice = _invoice(detail)
            if invoice_occurrences:
                codes = _occurrences(detail)
                invoice = replace(invoice, occurrences=codes)
                settled = settled and set(codes) <= {"00"}
            else:
                settled = settled and detail[230:240] == " " * 10
            invoices.append(invoice)
            settled = settled and detail[29:37] == " " * 8
        elif segment == "Z" and authentication is None:
            authentication, valid = _authentication(detail, payer, ours)
            settled = settled and valid
        else:
            raise ValueError(f"Pagamento {sequence}: complemento {segment!r} duplicado, incompatível ou fora de ordem.")
    if invoices:
        # O quadro geral permite C após A. A seção do retorno de B prevê B sempre que houver C.
        settled = (settled and beneficiary is not None and all(i._unadjusted() for i in invoices)
                   and sum(i.nominal_amount for i in invoices) == amount)
    return beneficiary, tuple(invoices), authentication, settled


def _logical_groups(number: int, rows: list[str]):
    for sequence, (key, records) in enumerate(groupby(rows[1:-1], key=lambda r: r[7:13]), 1):
        if key != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado detalhe do pagamento {sequence}.")
        yield sequence, list(records)


def _pix_payment(sequence: int, rows: list[str], generated_on: date | None) -> ItauAccountReturnPayment:
    if not rows or rows[0][13] != "A":
        raise ValueError(f"Pagamento {sequence}: esperado segmento A Pix.")
    head, *complements = rows
    if head[17:20] != "009":
        raise ValueError(f"Pagamento {sequence}: esperado código de compensação Pix 009.")
    pix = None
    rest = []
    for detail in complements:
        if detail[13] == "B":
            if pix is not None or rest:
                raise ValueError(f"Pagamento {sequence}: segmento B Pix duplicado ou fora de ordem.")
            pix = ItauReturnPix(detail[14:16], detail[17], detail[18:32], detail[32:62].rstrip(" "),
                                detail[62:127].rstrip(" "), detail[127:227].rstrip(" "),
                                _occurrences(detail), detail[14:])
        else:
            rest.append(detail)
    payment = _payment(sequence, [head, *rest], "45", False, generated_on)
    return replace(payment, pix=pix, pix_transfer_type=head[112:114], raw_pix_a=head[14:], is_settled=False)


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None,
                 require_identification: bool = False) -> ItauAccountReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (header[7:11] != "1C20" or form not in _INTERNAL | _EXTERNAL | _ORDER_PAYMENT | {"32", "45"} or header[13:16] != "040"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: cabeçalho, forma ou trailer incompatível com o retorno em conta SISPAG.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    production = production and _identified_origin(header) and set(head_codes + tail_codes) <= {"00"}
    payments = [(_pix_payment(sequence, records, generated_on) if form == "45"
                 else _payment(sequence, records, form, production, generated_on))
                for sequence, records in _logical_groups(number, rows)]
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento em A.")
    if require_identification:
        checked = []
        for payment in payments:
            beneficiary = payment.beneficiary_information
            valid_b = (beneficiary is not None and beneficiary.registration_type in ("1", "2")
                       and _positive(beneficiary.registration_number)
                       and (beneficiary.registration_type != "1" or beneficiary.registration_number.startswith("000")))
            identified = (_positive(payment.registration_number) or valid_b) and (beneficiary is None or valid_b)
            checked.append(payment if identified else replace(payment, is_settled=False))
        payments = checked
    total = _read_amount(trailer[23:41])
    inclusions = [p.payment_amount for p in payments if p.movement in _INCLUSIONS]
    if None in inclusions or sum(inclusions) != total:
        payments = [replace(p, is_settled=False) for p in payments]
    return ItauAccountReturnBatch(number, form, header[18:32], header[52:72], head_codes, tail_codes, total,
                                  tuple(payments))


def parse_itau_account_return(content: bytes, *, production: bool = False,
                              require_identification: bool = False) -> ItauAccountReturn:
    """Lê C/20 em conta; opcionalmente exige inscrição numérica em A ou B para baixa."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    version, generated_on, batches = _read_itau_file(
        content, production, partial(_parse_batch, require_identification=require_identification), "pagamentos em conta")
    batches = _check_duplicate_keys(batches, lambda payment: (
        payment.authentication.code.lstrip(" ") or None if payment.authentication else None))
    batches = _check_duplicate_keys(batches, lambda payment: payment.our_number.lstrip(" ") or None)
    return ItauAccountReturn(version, generated_on, batches)


def _read_itau_rows(content: bytes) -> list[str]:
    """Lê o envelope físico comum dos retornos Itaú de 240 posições."""
    rows = _read_rows(content, b"341", "Itaú")
    if len(rows) < 2 or rows[0][:8] != "34100000" or rows[0][142] != "2" or rows[-1][:8] != "34199999":
        raise ValueError("Esperados cabeçalho de retorno Itaú e trailer de arquivo.")
    return rows


def _read_itau_file(content: bytes, production: bool, parse_batch, description: str, *, file_controls: bool = False):
    if not isinstance(production, bool):
        raise TypeError("Informe production como booleano.")
    rows = _read_itau_rows(content)
    header = rows[0]
    version = header[14:17]
    if version not in ("080", "081"):
        raise ValueError(f"Versão de arquivo SISPAG desconhecida: {version!r}.")
    generated_on = _read_date(header[143:151])
    parser_arguments = {"generated_on": generated_on}
    if file_controls:
        parser_arguments.update(file_header=header, file_trailer=rows[-1])
    batches = _read_lots(rows, partial(parse_batch, **parser_arguments),
                         production and version == "080" and _identified_origin(header),
                         f"Esperado ao menos um lote de {description} Itaú.")
    return version, generated_on, batches
