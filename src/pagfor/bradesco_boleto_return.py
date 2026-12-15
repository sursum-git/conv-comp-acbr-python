"""Retorno Multipag Bradesco 089/040 de boletos (J, J52 e Z)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from ._account_return import aligned_identifier, unique_account_identities
from ._boleto_return import BoletoFields, _boleto_segment, _matches_name
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _read_amount
from .bradesco_account_return import (
    BradescoReturnAuthentication, BradescoReturnDebitList, _document,
    _read_authentication, _read_debit_list, _read_multipag_return, _valid_financial_controls,
)


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: BradescoBoletoReturnParty
    beneficiary: BradescoBoletoReturnParty
    guarantor: BradescoBoletoReturnParty | None
    raw_reserved: str


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturnPixJ52:
    sequence: int
    payer: BradescoBoletoReturnParty
    beneficiary: BradescoBoletoReturnParty
    pix_key: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturnPayment:
    sequence: int
    movement: str
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    currency_code: str
    occurrences: tuple[str, ...]
    j52: BradescoBoletoReturnJ52 | None
    raw_j52: str | None
    raw_j53: str | None
    debit_list: BradescoReturnDebitList | None
    authentication: BradescoReturnAuthentication | None
    is_settled: bool
    pix_j52: BradescoBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    debit_notice: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[BradescoBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BradescoBoletoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    pix_marker: str
    batches: tuple[BradescoBoletoReturnBatch, ...]


def _party(field: str) -> BradescoBoletoReturnParty:
    return BradescoBoletoReturnParty(field[0], field[1:16], field[16:56].rstrip(" "))


def _party_is_identified(party: BradescoBoletoReturnParty) -> bool:
    return (party.registration_number.startswith("0")
            and _document(party.registration_type, party.registration_number[1:])
            and bool(party.name) and not party.name.startswith(" ") and party.name.isprintable())


def _j52(row: str) -> BradescoBoletoReturnJ52:
    guarantor = row[131:187]
    return BradescoBoletoReturnJ52(int(row[8:13]), row[15:17], _party(row[19:75]), _party(row[75:131]),
                                  _party(guarantor) if guarantor.strip(" 0") else None, row[187:])


def _pix_j52(row: str) -> BradescoBoletoReturnPixJ52:
    return BradescoBoletoReturnPixJ52(
        int(row[8:13]), _party(row[19:75]), _party(row[75:131]), row[131:210].rstrip(" "), row[210:240].rstrip(" "),
    )


def _parties_match(detail: BradescoBoletoReturnJ52, beneficiary_name: str, header: str) -> bool:
    payer, beneficiary, guarantor = detail.payer, detail.beneficiary, detail.guarantor
    return (detail.instruction == "01" and detail.raw_reserved == " " * 53
            and _party_is_identified(payer) and payer.registration_type == header[17]
            and payer.registration_number == "0" + header[18:32] and _matches_name(payer.name, header[72:102].rstrip(" "))
            and _party_is_identified(beneficiary) and _matches_name(beneficiary.name, beneficiary_name)
            and (guarantor is None or _party_is_identified(guarantor)))


def _payment(rows: list[str], form: str, candidate: bool, generated_on: date | None,
             file_header: str) -> BradescoBoletoReturnPayment:
    row, *complements = rows
    details = {_boleto_segment(detail): detail for detail in complements}
    raw_j52, raw_j53, five, z = (details.get(segment) for segment in ("J52", "J53", "5", "Z"))
    supplement = _j52(raw_j52) if raw_j52 and form != "47" else None
    pix_supplement = _pix_j52(raw_j52) if raw_j52 and form == "47" else None
    debit = _read_debit_list(five) if five else None
    auth = _read_authentication(z) if z else None
    fields = BoletoFields.read(row)
    settled = (candidate and fields.confirmed_in_reais(row, form, generated_on, own_bank="237")
               and raw_j53 is None and debit is None and supplement is not None
               and _parties_match(supplement, fields.beneficiary_name, file_header)
               and z is not None and auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and z[103:230] == " " * 127 and auth.occurrences in ((), ("00",)))
    return BradescoBoletoReturnPayment(
        *fields, supplement, raw_j52[14:] if raw_j52 else None, raw_j53[14:] if raw_j53 else None,
        debit, auth, settled, pix_supplement,
    )


def _batch(number: int, rows: list[str], production: bool, *, file_header: str,
           generated_on: date | None) -> BradescoBoletoReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    if (len(rows) < 3 or header[7:11] != "1C20" or form not in ("30", "31", "47") or header[13:16] != "040"
            or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Multipag C/20 de boletos, versão 040.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    candidate = production and _valid_financial_controls(header, trailer, file_header, head_codes + tail_codes, "  ")
    groups = _physical_groups(number, rows[1:-1], ("J", "J52", "J53", "5", "Z"), identify=_boleto_segment)
    payments = tuple(_payment(group, form, candidate, generated_on, file_header) for group in groups)
    total = _read_amount(trailer[23:41])
    amounts = [payment.payment_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return BradescoBoletoReturnBatch(number, form, header[18:32], header[32:52].rstrip(" "), header[52:72], trailer[59:65],
                                    head_codes, tail_codes, total, payments)


def parse_bradesco_boleto_return(content: bytes, *, production: bool = False) -> BradescoBoletoReturn:
    """Lê títulos Multipag 089/040. As formas Pix e grupos sem identidade ficam para conferência."""
    version, sequence, generated_on, marker, candidate, batches = _read_multipag_return(
        content, production, _batch, "Esperado ao menos um lote de boletos Bradesco.",
    )
    if candidate:
        batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
        batches = _check_duplicate_keys(batches, lambda payment: payment.barcode)
        if any(batch.form == "47" for batch in batches):
            batches = tuple(replace(batch, payments=tuple(replace(payment, is_settled=False) for payment in batch.payments))
                            for batch in batches)
    return BradescoBoletoReturn(version, sequence, generated_on, marker, batches)
