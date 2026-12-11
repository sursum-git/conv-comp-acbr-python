"""Retorno Santander de boletos convencionais, segmentos J, J52, B e Z."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from operator import attrgetter
from re import fullmatch

from ._account_return import aligned_identifier, read_authentication, unique_account_identities
from ._boleto_return import FIRST_DUE_FACTOR_DAY, _barcode_matches, _boleto_segment, _matches_name
from ._cnab240_return import (
    _check_duplicate_keys, _document, _occurrences, _physical_groups, _positive_digits, _read_amount, _read_date, _read_lots,
)
from .santander_account_return import SantanderReturnAuthentication, _read_santander_file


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
    j52: SantanderBoletoReturnJ52
    raw_b_complement: str | None
    authentication: SantanderReturnAuthentication | None
    is_settled: bool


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


def _parties_match(j52: SantanderBoletoReturnJ52, raw: str, origin: str, name: str) -> bool:
    payer, receiver, guarantor = j52.payer, j52.beneficiary, j52.guarantor
    # G027 usa o cadastro do convênio quando o sacado é omitido; G028 obtém o nome do beneficiário em J.
    return (j52.instruction == "00" and j52.raw_reserved == " " * 53 and receiver._identified()
            and aligned_identifier(name) and (not receiver.name or _matches_name(receiver.name, name))
            and (_absent_party(raw[19:75]) or (payer._identified() and payer.registration_type == origin[17]
                 and payer.registration_number == "0" + origin[18:32]
                 and (not payer.name or _matches_name(payer.name, origin[72:102].rstrip(" ")))))
            and (guarantor is None or (guarantor._identified() and aligned_identifier(guarantor.name))))


def _notice_matches(b: str, receiver: SantanderBoletoReturnParty, due: date, nominal: Decimal) -> bool:
    return (b[14:17] == "   " and b[17] == receiver.registration_type and "0" + b[18:32] == receiver.registration_number
            and _read_date(b[127:135]) == due and _read_amount(b[135:150]) in (Decimal(0), nominal)
            and b[150:210] == "0" * 60 and b[210:214] in ("0000", "    ") and b[214:225] == " " * 11
            and b[225:229] in ("0000", "    ") and b[229:] == "0" + " " * 10)


def _payment(group: list[str], form: str, confirmed: bool, origin: str, generated: date | None):
    if len(group) < 2 or _boleto_segment(group[1]) != "J52":
        raise ValueError("Esperado J52 obrigatório após J de boleto Santander.")
    j, supplement, *rest = group
    j52 = _j52(supplement)
    b = next((row for row in rest if row[13] == "B"), None)
    z = next((row for row in rest if row[13] == "Z"), None)
    auth = read_authentication(z, SantanderReturnAuthentication) if z else None
    barcode, name = j[17:61], j[61:91].rstrip(" ")
    due, payment_date = _read_date(j[91:99]), _read_date(j[144:152])
    nominal, discount, addition, paid = (_read_amount(j[pos:pos + 15]) for pos in (99, 114, 129, 152))
    payer, ours, currency = j[182:202].rstrip(" "), j[202:222].rstrip(" "), j[222:224]
    codes = _occurrences(j)
    settled = (confirmed and j[14:17] == "000" and codes == ("00",) and due is not None
               and generated is not None and payment_date is not None and FIRST_DUE_FACTOR_DAY <= payment_date <= generated
               and nominal is not None and nominal > 0 and paid == nominal and discount == addition == 0
               and j[167:182] == "0" * 15 and currency in ("09", "  ") and j[224:230] == " " * 6
               and aligned_identifier(payer) and aligned_identifier(ours) and _positive_digits(barcode[19:])
               and _barcode_matches(barcode, form, due, nominal, own_bank="033")
               and _parties_match(j52, supplement, origin, name)
               and (b is None or _notice_matches(b, j52.beneficiary, due, nominal))
               and auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and z[103:230] == " " * 127 and auth.occurrences in ((), ("00",)))
    return SantanderBoletoReturnPayment(int(j[8:13]), j[14:17], barcode, name, due, nominal, discount, addition,
                                       payment_date, paid, payer, ours, currency, codes, j52, b, auth, settled)


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    if (len(rows) < 4 or head[7:11] != "1C20" or form not in ("30", "31") or head[13:16] != "030"
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Santander C/20 de boletos, versão 030 e contagem válida.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (confirmed and head[16] == " " and head[17:102] == origin[17:102] and head[222:230] == " " * 8
                 and tail[8:17] == " " * 9 and tail[41:59] == "0" * 18 and _positive_digits(tail[59:65])
                 and tail[65:230] == " " * 165 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",)))
    items = tuple(_payment(group, form, confirmed, origin, generated) for group in
                  _physical_groups(number, rows[1:-1], ("J", "J52", "B", "Z"), identify=_boleto_segment))
    total = _read_amount(tail[23:41])
    amounts = tuple(item.payment_amount for item in items)
    if None in amounts or total != sum(amounts):
        items = tuple(replace(item, is_settled=False) for item in items)
    return SantanderBoletoReturnBatch(number, form, head[18:32], head[32:52], head[52:72], tail[59:65],
                                      head_codes, tail_codes, total, items)


def _commitment(item: SantanderBoletoReturnPayment):
    party = item.j52.beneficiary
    return (item.payer_reference.lstrip(" "), party.registration_type, party.registration_number,
            item.payment_date, item.payment_amount)


def parse_santander_boleto_return(content: bytes, *, production: bool = False) -> SantanderBoletoReturn:
    """Lê boletos Santander 060/030. Informe produção somente para arquivo do canal de produção."""
    rows, version, sequence, generated, codes, confirmed = _read_santander_file(content, production)
    head = rows[0]
    confirmed = (confirmed and codes in ((), ("00",)) and sequence > 10 and head[8:17] == " " * 9
                 and head[52:57] == "0" + head[36:40] and fullmatch(r"[ A-Za-z0-9]", head[57]) is not None
                 and head[70] in "0123456789" and aligned_identifier(head[72:102])
                 and head[102:132].rstrip(" ").upper() in ("BANCO SANTANDER", "BANCO SANTANDER BRASIL S.A")
                 and head[132:142] == " " * 10 and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", head[151:157])
                 is not None and head[166:171] in ("01600", "06250", "00000", "     ")
                 and head[171:191] == " " * 20 and head[211:230] == " " * 19
                 and rows[-1][8:17] == " " * 9)
    batches = _read_lots(rows, partial(_batch, origin=head, generated=generated), confirmed,
                         "Esperado ao menos um lote de boletos Santander.")
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, attrgetter("barcode"))
    return SantanderBoletoReturn(version, sequence, generated, codes, _check_duplicate_keys(batches, _commitment))
