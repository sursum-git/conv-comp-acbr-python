"""Retorno Santander de boletos convencionais e Pix QR."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import aligned_identifier, read_authentication, unique_account_identities
from ._boleto_return import FIRST_DUE_FACTOR_DAY, _barcode_matches, _boleto_segment, _matches_name
from ._cnab240_return import (
    _check_duplicate_keys, _document, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date,
)
from ._santander_financial_return import batch_controls, check_total, read_financial_return, valid_receipt
from .santander_account_return import SantanderReturnAuthentication


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturnParty:
    registration_type: str
    registration_number: str
    name: str

    @classmethod
    def _read(cls, field: str):
        return cls(field[0], field[1:16], field[16:].rstrip(" "))

    def _identified(self):
        return self.registration_number.startswith("0") and _document(self.registration_type, self.registration_number[1:])


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: SantanderBoletoReturnParty
    beneficiary: SantanderBoletoReturnParty
    guarantor: SantanderBoletoReturnParty | None
    raw_reserved: str


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturnPixJ52:
    sequence: int
    payer: SantanderBoletoReturnParty
    beneficiary: SantanderBoletoReturnParty
    pix_key: str
    raw_reserved: str


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturnPayment:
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
    j52: SantanderBoletoReturnJ52 | None
    raw_b_complement: str | None
    authentication: SantanderReturnAuthentication | None
    is_settled: bool
    pix_txid: str | None = None
    pix_j52: SantanderBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturnBatch:
    number: int
    form: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    debit_notice: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None
    payments: tuple[SantanderBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SantanderBoletoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    batches: tuple[SantanderBoletoReturnBatch, ...]


def _absent_party(field: str) -> bool:
    return not field[:16].strip(" 0") and field[16:] == " " * 40


def _j52(row: str) -> SantanderBoletoReturnJ52:
    read = SantanderBoletoReturnParty._read
    return SantanderBoletoReturnJ52(int(row[8:13]), row[15:17], read(row[19:75]), read(row[75:131]),
                                    None if _absent_party(row[131:187]) else read(row[131:187]), row[187:])


def _pix_j52(row: str) -> SantanderBoletoReturnPixJ52:
    read = SantanderBoletoReturnParty._read
    return SantanderBoletoReturnPixJ52(int(row[8:13]), read(row[19:75]), read(row[75:131]),
                                       row[131:210].rstrip(" "), row[210:])


def _parties_match(j52: SantanderBoletoReturnJ52, raw: str, origin: str, name: str) -> bool:
    payer, receiver, guarantor = j52.payer, j52.beneficiary, j52.guarantor
    # G027 usa o cadastro do convênio quando o sacado é omitido; G028 obtém o nome do beneficiário em J.
    return (j52.instruction == "00" and j52.raw_reserved == " " * 53 and receiver.registration_number.isdigit() and receiver._identified()
            and aligned_identifier(name) and (not receiver.name or _matches_name(receiver.name, name))
            and (_absent_party(raw[19:75]) or (payer.registration_number.isdigit() and payer._identified() and payer.registration_type == origin[17]
                 and payer.registration_number == "0" + origin[18:32]
                 and (not payer.name or _matches_name(payer.name, origin[72:102].rstrip(" ")))))
            and (guarantor is None or (guarantor.registration_number.isdigit() and guarantor._identified() and aligned_identifier(guarantor.name))))


def _notice_matches(b: str, receiver: SantanderBoletoReturnParty, due: date, nominal: Decimal) -> bool:
    return (b[14:17] == "   " and b[17] == receiver.registration_type and "0" + b[18:32] == receiver.registration_number
            and _read_date(b[127:135]) == due and _read_amount(b[135:150]) in (Decimal(0), nominal)
            and b[150:210] == "0" * 60 and b[210:214] in ("0000", "    ") and b[214:225] == " " * 11
            and b[225:229] in ("0000", "    ") and b[229:] == "0" + " " * 10)


def _payment(group: list[str], form: str, confirmed: bool, origin: str, generated: date | None):
    if len(group) < 2 or _boleto_segment(group[1]) != "J52":
        raise ValueError("Esperado J52 obrigatório após J de boleto Santander.")
    j, supplement, *rest = group
    pix = form == "47"
    j52 = None if pix else _j52(supplement)
    b = next((row for row in rest if row[13] == "B"), None)
    z = next((row for row in rest if row[13] == "Z"), None)
    auth = read_authentication(z, SantanderReturnAuthentication) if z else None
    barcode = "" if pix else j[17:61]
    name = j[61:91].rstrip(" ")
    due, payment_date = _read_date(j[91:99]), _read_date(j[144:152])
    nominal, discount, addition, paid = (_read_amount(j[pos:pos + 15]) for pos in (99, 114, 129, 152))
    payer, ours, currency = j[182:202].rstrip(" "), j[202:222].rstrip(" "), j[222:224]
    codes = _occurrences(j)
    settled = (confirmed and j52 is not None and j[14:17] == "000" and codes == ("00",) and due is not None
               and generated is not None and payment_date is not None and FIRST_DUE_FACTOR_DAY <= payment_date <= generated
               and nominal is not None and nominal > 0 and paid == nominal and discount == addition == 0
               and j[167:182] == "0" * 15 and currency in ("09", "  ") and j[224:230] == " " * 6
               and aligned_identifier(payer) and aligned_identifier(ours) and _positive_digits(barcode[19:])
               and _barcode_matches(barcode, form, due, nominal, own_bank="033")
               and _parties_match(j52, supplement, origin, name)
               and (b is None or _notice_matches(b, j52.beneficiary, due, nominal))
               and valid_receipt(auth, z))
    return SantanderBoletoReturnPayment(int(j[8:13]), j[14:17], barcode, name, due, nominal, discount, addition,
                                       payment_date, paid, payer, ours, currency, codes, j52, b, auth, settled,
                                       pix_txid=j[17:61].rstrip(" ") if pix else None,
                                       pix_j52=_pix_j52(supplement) if pix else None)


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None,
           require_identification: bool = False):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    pix = form == "47"
    # O cabeçalho Pix do manual informa 031, enquanto a nota G031 indica 030 para segmentos diferentes de A.
    versions = ("030", "031") if pix else ("030",)
    if (len(rows) < 4 or head[7:11] != "1C20" or form not in ("30", "31", "47") or head[13:16] not in versions
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        expected_version = " ou ".join(versions)
        raise ValueError(
            f"Lote {number}: esperado retorno Santander C/20 de boletos, versão {expected_version} e contagem válida."
        )
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = confirmed and head[18:32].isdigit() and batch_controls(head, tail, origin, head_codes, tail_codes)
    segments = ("J", "J52", "Z") if pix else ("J", "J52", "B", "Z")
    items = tuple(_payment(group, form, confirmed, origin, generated) for group in
                  _physical_groups(number, rows[1:-1], segments, identify=_boleto_segment))
    if require_identification:
        items = tuple(replace(p, is_settled=False) if p.j52 is None or not p.j52.payer._identified() else p
                      for p in items)
    total = _read_amount(tail[23:41])
    return SantanderBoletoReturnBatch(number, form, head[18:32], head[32:52], head[52:72], tail[59:65],
                                      head_codes, tail_codes, total, check_total(items, total))


def _commitment(item: SantanderBoletoReturnPayment):
    if item.j52 is None:
        return None
    party = item.j52.beneficiary
    return (item.payer_reference.lstrip(" "), party.registration_type, party.registration_number,
            item.payment_date, item.payment_amount)


def parse_santander_boleto_return(content: bytes, *, production: bool = False,
                                  require_identification: bool = False) -> SantanderBoletoReturn:
    """Lê boletos Santander 060 e mantém o Pix QR disponível para conferência manual.

    Informe produção somente para arquivo do canal de produção.
    """
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    version, sequence, generated, codes, batches = read_financial_return(
        content, production, partial(_batch, require_identification=require_identification), "Esperado ao menos um lote de boletos Santander.",
    )
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, lambda item: item.barcode or None)
    return SantanderBoletoReturn(version, sequence, generated, codes, _check_duplicate_keys(batches, _commitment))
