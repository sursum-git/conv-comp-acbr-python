"""Retorno Caixa CNAB 240 de boletos convencionais (J/J52/Z)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._boleto_return import FIRST_DUE_FACTOR_DAY, _barcode_matches, _boleto_segment, _matches_name
from ._cnab240_return import _occurrences, _physical_groups, _read_amount, _read_date
from .caixa_account_return import (
    CaixaReturnAuthentication, _document, _file_matches_payment_profile, _positive, _read_authentication,
    _read_caixa_return, _valid_authentication, _valid_batch_controls, _without_duplicate_receipts,
)


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturnJ52:
    sequence: int
    payer: CaixaBoletoReturnParty
    beneficiary: CaixaBoletoReturnParty
    guarantor: CaixaBoletoReturnParty | None
    raw_reserved: str


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturnPixJ52:
    sequence: int
    payer: CaixaBoletoReturnParty
    beneficiary: CaixaBoletoReturnParty
    pix_location: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturnPayment:
    sequence: int
    movement: str
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    payment_date: date | None
    raw_payment_date: str
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    public_funds_document: str
    currency_code: str
    occurrences: tuple[str, ...]
    j52: CaixaBoletoReturnJ52 | None
    authentication: CaixaReturnAuthentication | None
    is_settled: bool
    pix_j52: CaixaBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[CaixaBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class CaixaBoletoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaBoletoReturnBatch, ...]


def _party(field: str) -> CaixaBoletoReturnParty:
    return CaixaBoletoReturnParty(field[0], field[1:16], field[16:56].rstrip(" "))


def _party_is_identified(party: CaixaBoletoReturnParty) -> bool:
    return (party.registration_number.startswith("0")
            and _document(party.registration_type + party.registration_number[1:]) and bool(party.name.strip()))


def _j52(row: str) -> CaixaBoletoReturnJ52:
    guarantor = row[131:187]
    absent = not guarantor.strip(" 0")
    return CaixaBoletoReturnJ52(int(row[8:13]), _party(row[19:75]), _party(row[75:131]),
                              None if absent else _party(guarantor), row[187:])


def _pix_j52(row: str) -> CaixaBoletoReturnPixJ52:
    return CaixaBoletoReturnPixJ52(int(row[8:13]), _party(row[19:75]), _party(row[75:131]),
                                   row[131:210].rstrip(" "), row[210:240].rstrip(" "))


def _parties_match(detail: str, supplement: CaixaBoletoReturnJ52, name: str, header: str) -> bool:
    payer, beneficiary, guarantor = supplement.payer, supplement.beneficiary, supplement.guarantor
    payer_name = header[72:102].rstrip(" ")
    return (detail[14:19] == "   52" and supplement.raw_reserved == " " * 53
            and _party_is_identified(payer) and payer.registration_type == header[17]
            and payer.registration_number == "0" + header[18:32] and _matches_name(payer.name, payer_name)
            and _party_is_identified(beneficiary) and _matches_name(beneficiary.name, name)
            and (guarantor is None or _party_is_identified(guarantor)))


def _payment(rows: list[str], form: str, candidate: bool, generated_on: date | None,
             file_header: str) -> CaixaBoletoReturnPayment:
    row, *complements = rows
    details = {_boleto_segment(detail): detail for detail in complements}
    j52_row, z = details.get("J52"), details.get("Z")
    supplement = _j52(j52_row) if j52_row and form in ("30", "31") else None
    pix_supplement = _pix_j52(j52_row) if j52_row and form == "47" else None
    auth = _read_authentication(z) if z else None
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    due, raw_payment_date = _read_date(row[91:99]), row[144:152]
    payment_date = None if raw_payment_date == "01010001" else _read_date(raw_payment_date)
    nominal, discount, addition, paid = (_read_amount(row[position:position + 15]) for position in (99, 114, 129, 152))
    reference, ours, currency = row[182:188], row[202:211].rstrip(" "), row[222:224]
    codes = _occurrences(row)
    settled = (form != "47" and candidate and row[14:17] == "000" and codes == ("00",)
               and _positive(reference) and row[188:222] == " " * 34 and currency == "09" and row[224:230] == " " * 6
               and due is not None and payment_date is not None and generated_on is not None
               and FIRST_DUE_FACTOR_DAY <= payment_date <= generated_on
               and nominal is not None and nominal > 0 and nominal == paid and discount == addition == 0
               and row[167:182] == "0" * 15 and _barcode_matches(barcode, form, due, nominal, own_bank="104")
               and j52_row is not None and supplement is not None and _parties_match(j52_row, supplement, name, file_header)
               and auth is not None and _valid_authentication(auth))
    return CaixaBoletoReturnPayment(int(row[8:13]), row[14:17], barcode, name, due, nominal, discount, addition,
                                     payment_date, raw_payment_date, paid, reference, ours, row[188:202].rstrip(" "), currency, codes,
                                     supplement, auth, settled, pix_supplement)


def _batch(number: int, rows: list[str], candidate: bool, *, generated_on: date | None,
           file_header: str) -> CaixaBoletoReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    commitment = header[38:40]
    if (len(rows) < 3 or header[7:11] != "1C20" or form not in ("30", "31", "47") or header[13:16] != "041"
            or (form == "47" and file_header[171:174] != "PIX")
            or (form in ("30", "31") and file_header[171:174] == "PIX")
            or (commitment != "01" and (commitment != "03" or form not in ("30", "31")))
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Caixa C/20 de boletos 30/31/47, versão 041.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    candidate = (commitment == "01" and form != "47" and candidate and _file_matches_payment_profile(file_header)
                 and _valid_batch_controls(header, trailer, file_header, header_codes + trailer_codes))
    groups = tuple(_physical_groups(number, rows[1:-1], ("J", "J52", "Z"), identify=_boleto_segment))
    if form == "47" and any(not any(_boleto_segment(row) == "J52" for row in group[1:]) for group in groups):
        raise ValueError(f"Lote {number}: forma 47 exige complemento J52 Pix.")
    payments = tuple(_payment(group, form, candidate, generated_on, file_header) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = [payment.payment_amount for payment in payments if payment.movement == "000"]
    if None in amounts or total != sum(amounts) or any(payment.movement not in ("000", "999") for payment in payments):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return CaixaBoletoReturnBatch(number, form, header[18:32], header[32:44], header[52:72], header_codes,
                                   trailer_codes, total, payments)


def _reference_key(batch: CaixaBoletoReturnBatch, payment: CaixaBoletoReturnPayment):
    return batch.agreement_code, payment.payer_reference, payment.payment_date


def parse_caixa_boleto_return(content: bytes, *, production: bool = False) -> CaixaBoletoReturn:
    """Lê J/J52/Z Caixa 080/041 para boletos 30/31 e Pix QR 47, sem baixa do Pix."""
    version, sequence, generated_on, environment, candidate, batches = _read_caixa_return(
        content, production, _batch, "Esperado ao menos um lote de boletos Caixa.",
    )
    if candidate:
        batches = _without_duplicate_receipts(batches, _reference_key)
    return CaixaBoletoReturn(version, sequence, generated_on, environment, batches)
