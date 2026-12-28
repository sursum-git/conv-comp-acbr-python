"""Retorno SISPAG de boletos (J/J52) e guias de tributos (N)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Generic, TypeVar

from ._cnab240_return import _occurrences, _read_amount, _read_date
from ._itau_return_tax_data import _tax_data
from .itau_account_return import (
    ItauReturnAuthentication, ItauReturnBeneficiary, ItauReturnInvoice, _INCLUSIONS, _authentication,
    _identified_origin, _logical_groups, _positive, _read_complements, _read_itau_file,
)


@dataclass(frozen=True, slots=True)
class ItauReturnParty:
    registration_type: str
    registration_number: str
    name: str

    def _identified(self) -> bool:
        doc = self.registration_number
        return (_positive(doc) and doc.startswith("0") and self.registration_type in ("1", "2")
                and (self.registration_type != "1" or doc.startswith("0000")))


@dataclass(frozen=True, slots=True)
class ItauBoletoReturnJ52:
    payer: ItauReturnParty
    beneficiary: ItauReturnParty
    sacador_avalista: ItauReturnParty | None
    pix_key: str | None
    pix_txid: str | None
    raw_complement: str


@dataclass(frozen=True, slots=True, kw_only=True)
class _Payment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    occurrences: tuple[str, ...]
    payment_date: date | None
    payment_amount: Decimal | None
    authentication: ItauReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ItauBoletoReturnPayment(_Payment):
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    j52: ItauBoletoReturnJ52 | None
    beneficiary_information: ItauReturnBeneficiary | None
    invoices: tuple[ItauReturnInvoice, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ItauTaxReturnPayment(_Payment):
    tax_type: str
    taxpayer_document: str | None
    revenue_code: str | None
    raw_tax_data: str
    tax_totals: tuple[Decimal | None, ...]
    raw_b_complement: str | None
    raw_b_complements: tuple[str, ...] = ()
    raw_w_complements: tuple[str, ...] = ()


_Item = TypeVar("_Item", bound=_Payment)


@dataclass(frozen=True, slots=True)
class ItauPaymentReturnBatch(Generic[_Item]):
    number: int
    form: str
    company_tax_id: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    totals: tuple[Decimal | None, ...]
    payments: tuple[_Item, ...]
    trailer_profile: str = field(default="sispag", kw_only=True)


@dataclass(frozen=True, slots=True)
class ItauPaymentReturn(Generic[_Item]):
    file_version: str
    generated_on: date | None
    batches: tuple[ItauPaymentReturnBatch[_Item], ...]


def _eligible(row: str, generated_on: date | None, day: date | None, amount: Decimal | None) -> bool:
    return (row[14:17] == "000" and bool(row[215:230].strip(" 0")) and set(_occurrences(row)) == {"00"}
            and day is not None and generated_on is not None and day <= generated_on and amount is not None and amount > 0)


def _party(field: str) -> ItauReturnParty:
    return ItauReturnParty(field[0], field[1:16], field[16:56].rstrip(" "))


def _j52(row: str, form: str, batch_has_cnpj: bool) -> tuple[ItauBoletoReturnJ52, bool]:
    payer, beneficiary = _party(row[19:75]), _party(row[75:131])
    raw = row[131:240]
    guarantor = None
    key = txid = None
    if form == "47":
        key, txid = raw[:77].rstrip(" "), raw[77:].rstrip(" ")
        # O J de QR pode ter código de barras zerado: não é uma identidade de título.
        conventional = False
    else:
        candidate = _party(raw)
        absent = raw[:16] == "0" * 16 and raw[16:] == " " * 93
        if candidate._identified() and candidate.name:
            guarantor = candidate
        conventional = absent or (guarantor is not None and raw[56:] == " " * 53)
    payer_default = (batch_has_cnpj and payer.registration_number in (" " * 15, "0" * 15)
                     and payer.registration_type in (" ", "0", "2"))
    valid = conventional and beneficiary._identified() and (payer._identified() or payer_default)
    return ItauBoletoReturnJ52(payer, beneficiary, guarantor, key, txid, raw), valid


def _valid_barcode(barcode: str, form: str, nominal: Decimal | None) -> bool:
    if (not barcode.isascii() or not barcode.isdigit() or barcode[:3] == "000" or barcode[3] != "9"
            or (barcode[:3] == "341") != (form == "30")):
        return False
    digits = barcode[:4] + barcode[5:]
    weighted = sum(int(digit) * (2 + i % 8) for i, digit in enumerate(reversed(digits)))
    check = 11 - weighted % 11
    # Fator abaixo de 1000 integra o campo de valor (anexo A).
    encoded = _read_amount(barcode[9:19] if int(barcode[5:9]) >= 1000 else barcode[5:19])
    return int(barcode[4]) == (1 if check >= 10 else check) and encoded in (0, nominal)


def _boleto(rows: list[str], sequence: int, form: str, production: bool, generated_on: date | None, *, batch_has_cnpj: bool):
    row = rows[0]
    barcode = row[17:61]
    if row[13] != "J" or (barcode.startswith("52") and not barcode.isdigit()):
        raise ValueError(f"Pagamento {sequence}: esperado J principal antes do J52.")
    day, paid = _read_date(row[144:152]), _read_amount(row[152:167])
    nominal, discount, addition = (_read_amount(row[pos:pos+15]) for pos in (99, 114, 129))
    due = _read_date(row[91:99])
    payer, ours = row[182:202].rstrip(" "), row[215:230].rstrip(" ")
    supplement = None
    confirmed = False
    start = 1
    if len(rows) > 1 and rows[1][13] == "J":
        detail = rows[1]
        if detail[17:19] != "52" or detail[14:17] != row[14:17] or detail[17:61].isdigit():
            raise ValueError(f"Pagamento {sequence}: esperado J52 com o movimento do J.")
        supplement, confirmed = _j52(detail, form, batch_has_cnpj)
        start = 2
    eligible = (production and confirmed and _eligible(row, generated_on, day, paid) and due is not None
                and None not in (nominal, discount, addition) and nominal > 0 and nominal - discount + addition == paid
                and _valid_barcode(barcode, form, nominal) and row[167:182] == "0" * 15 and row[202:215] == " " * 13)
    document = supplement.beneficiary.registration_number[-14:] if supplement else ""
    beneficiary, invoices, auth, settled = _read_complements(
        rows[start:], sequence, "", document, payer, ours, paid, eligible, invoice_occurrences=True,
    )
    if supplement is not None and beneficiary is not None:
        settled = settled and supplement.beneficiary.registration_type == beneficiary.registration_type
    return ItauBoletoReturnPayment(
        sequence=sequence, movement=row[14:17], payer_reference=payer, our_number=ours, payment_date=day,
        payment_amount=paid, occurrences=_occurrences(row), barcode=barcode, beneficiary_name=row[61:91].rstrip(" "),
        due_date=due, title_amount=nominal, discount=discount, addition=addition, j52=supplement,
        beneficiary_information=beneficiary, invoices=invoices, authentication=auth, is_settled=settled,
    )


def _tax(rows: list[str], sequence: int, form: str, production: bool, generated_on: date | None, *, acbr_w_compatibility: bool = False):
    row = rows[0]
    if row[13] != "N":
        raise ValueError(f"Pagamento {sequence}: esperado segmento N.")
    guide = _tax_data(row, form)
    payer, ours = row[195:215].rstrip(" "), row[215:230].rstrip(" ")
    paid = guide.totals[3]
    settled = production and guide.identified and _eligible(row, generated_on, guide.payment_date, paid)
    raw_b = auth = None
    all_b, all_w = [], []
    for detail in rows[1:]:
        if detail[13] == "B" and auth is None and not all_w:
            all_b.append(detail[14:])
            if raw_b is None:
                raw_b = detail[14:]
            # Adicionais e honorários da GARE exigem conciliação com a guia.
            settled = (settled and len(all_b) == 1 and form in ("17", "22") and raw_b[:18] == " " * 18
                       and detail[138:166] == "0" * 28 and detail[166:] == " " * 74)
        elif detail[13] == "W" and auth is None and acbr_w_compatibility:
            all_w.append(detail)
            settled = False
        elif detail[13] == "Z" and auth is None:
            auth, valid = _authentication(detail, payer, ours)
            settled = settled and valid
        else:
            raise ValueError(f"Pagamento {sequence}: complemento tributário inesperado.")
    return ItauTaxReturnPayment(
        sequence=sequence, movement=row[14:17], payer_reference=payer, our_number=ours, payment_date=guide.payment_date,
        payment_amount=paid, occurrences=_occurrences(row), tax_type=row[17:19], taxpayer_document=guide.document,
        revenue_code=guide.revenue, raw_tax_data=row[17:195], tax_totals=guide.totals, raw_b_complement=raw_b,
        raw_b_complements=tuple(all_b),
        raw_w_complements=tuple(all_w),
        authentication=auth, is_settled=settled,
    )


def _parse_batch(number: int, rows: list[str], production: bool, *, generated_on: date | None, tax: bool,
                 require_identification: bool = False, acbr_w_compatibility: bool = False):
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    allowed = ("16", "17", "18", "21", "22", "25", "26", "27", "35") if tax else ("30", "31", "47")
    if (header[7:11] != ("1C22" if tax else "1C20") or form not in allowed or header[13:16] != "030"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: cabeçalho, forma ou trailer incompatível com retorno SISPAG.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    production = production and _identified_origin(header) and set(head_codes + tail_codes) <= {"00"}
    read = partial(_tax, acbr_w_compatibility=acbr_w_compatibility) if tax else partial(_boleto, batch_has_cnpj=header[17] == "2")
    payments = [read(group, sequence, form, production, generated_on) for sequence, group in _logical_groups(number, rows)]
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento.")
    if not tax and require_identification:
        payments = [replace(p, is_settled=False) if p.j52 is None or not p.j52.payer._identified() else p
                    for p in payments]
    included = [p for p in payments if p.movement in _INCLUSIONS]
    trailer_profile = "sispag"
    if tax and form == "21" and trailer[23:41].isdigit() and trailer[41:59] == "0" * 18 and trailer[59:230] == " " * 171:
        # O writer ACBr de DARJ usa o trailer comum de 18 posições; o manual
        # SISPAG documenta quatro acumuladores para guias. Não inferir os três ausentes.
        totals = (None, None, None, _read_amount(trailer[23:41]))
        payments = [replace(p, is_settled=False) for p in payments]
        trailer_profile = "acbr_darj_18"
        reserved = True
        amounts = [(p.payment_amount,) for p in included]
        totals_to_check = (totals[-1],)
    elif tax:
        totals = tuple(_read_amount(trailer[pos:pos+14]) for pos in (23, 37, 51, 65))
        amounts = [p.tax_totals for p in included]
        reserved = trailer[79:230] == " " * 151
        totals_to_check = totals
    else:
        totals = (_read_amount(trailer[23:41]),)
        amounts = [(p.payment_amount,) for p in included]
        reserved = trailer[41:59] == "0" * 18 and trailer[59:230] == " " * 171
        totals_to_check = totals
    if (not reserved or any(None in a for a in amounts)
            or any(total != sum(a[index] for a in amounts) for index, total in enumerate(totals_to_check))):
        payments = [replace(p, is_settled=False) for p in payments]
    return ItauPaymentReturnBatch(number, form, header[18:32], header[52:72], head_codes, tail_codes,
                                  totals[-1], totals, tuple(payments), trailer_profile=trailer_profile)


def parse_itau_boleto_return(content: bytes, *, production: bool = False,
                             require_identification: bool = False) -> ItauPaymentReturn[ItauBoletoReturnPayment]:
    """Lê boletos SISPAG; opcionalmente exige pagador numérico no J52 para baixa."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    return ItauPaymentReturn(*_read_itau_file(
        content, production, partial(_parse_batch, tax=False, require_identification=require_identification), "boletos"))


def parse_itau_tax_return(content: bytes, *, production: bool = False,
                          acbr_w_compatibility: bool = False) -> ItauPaymentReturn[ItauTaxReturnPayment]:
    """Lê lotes N do SISPAG e verifica os quatro acumuladores do trailer tributário."""
    if not isinstance(acbr_w_compatibility, bool):
        raise TypeError("Informe acbr_w_compatibility como booleano.")
    return ItauPaymentReturn(*_read_itau_file(content, production,
        partial(_parse_batch, tax=True, acbr_w_compatibility=acbr_w_compatibility), "tributos"))
