"""Retorno Sicoob 087/040 de títulos de cobrança com segmentos J/J52/Z."""

from dataclasses import dataclass, replace
from datetime import date
from operator import attrgetter

from ._account_return import (
    AccountReturn, AccountReturnBatch, aligned_identifier, identifiable_text, read_authentication, unique_account_identities,
)
from ._boleto_return import BoletoFields, BoletoReturnParty, BoletoReturnPaymentFields, _boleto_segment, _matches_name
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount
from .sicoob_account_return import SicoobReturnAuthentication, _read_sicoob_return


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturnParty(BoletoReturnParty):
    def _identified(self) -> bool:
        return self.registration_number.isdigit() and BoletoReturnParty._identified(self)


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: SicoobBoletoReturnParty
    beneficiary: SicoobBoletoReturnParty
    guarantor: SicoobBoletoReturnParty | None
    raw_reserved: str

    @classmethod
    def _read(cls, row: str):
        party = SicoobBoletoReturnParty._read
        guarantor = None if not row[131:147].strip(" 0") and row[147:187] == " " * 40 else party(row[131:187])
        return cls(int(row[8:13]), row[15:17], party(row[19:75]), party(row[75:131]), guarantor, row[187:])

    def _matches(self, origin: str, beneficiary_name: str) -> bool:
        return (self.instruction == "01" and self.raw_reserved == " " * 53 and self.payer._identified()
                and self.payer.registration_type == origin[0] and self.payer.registration_number == "0" + origin[1:15]
                and _matches_name(self.payer.name, origin[55:].rstrip(" ")) and self.beneficiary._identified()
                and identifiable_text(beneficiary_name) and _matches_name(self.beneficiary.name, beneficiary_name)
                and (self.guarantor is None or self.guarantor._identified()))


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturnPixJ52:
    """J52 Pix da forma 47, disponível somente para conferência manual."""

    sequence: int
    payer: SicoobBoletoReturnParty
    beneficiary: SicoobBoletoReturnParty
    pix_key: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturnPayment(BoletoReturnPaymentFields):
    j52: SicoobBoletoReturnJ52 | None
    raw_j52: str | None
    raw_j53: str | None
    authentication: SicoobReturnAuthentication | None
    is_settled: bool
    pix_j52: SicoobBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturnBatch(AccountReturnBatch):
    payments: tuple[SicoobBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SicoobBoletoReturn(AccountReturn):
    batches: tuple[SicoobBoletoReturnBatch, ...]


def _pix_j52(row: str) -> SicoobBoletoReturnPixJ52:
    party = SicoobBoletoReturnParty._read
    return SicoobBoletoReturnPixJ52(
        int(row[8:13]), party(row[19:75]), party(row[75:131]),
        row[131:210].rstrip(" "), row[210:240].rstrip(" "),
    )


def _payment(group: list[str], form: str, confirmed: bool, origin: str, generated: date | None):
    row, *extra = group
    complements = {_boleto_segment(record): record for record in extra}
    j52, j53, z = (complements.get(segment) for segment in ("J52", "J53", "Z"))
    supplement = SicoobBoletoReturnJ52._read(j52) if j52 and form != "47" else None
    pix_supplement = _pix_j52(j52) if j52 and form == "47" else None
    auth = read_authentication(z, SicoobReturnAuthentication) if z else None
    fields = BoletoFields.read(row)
    settled = (form != "47" and confirmed and fields.confirmed_in_reais(row, form, generated, own_bank="756")
               and _positive_digits(fields.barcode[19:]) and supplement is not None
               and supplement._matches(origin, fields.beneficiary_name) and j53 is None
               and z is not None and auth is not None and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
               and z[103:230] == " " * 127 and auth.occurrences in ((), ("00",)))
    return SicoobBoletoReturnPayment(*fields, supplement, j52[14:] if j52 else None, j53[14:] if j53 else None,
                                     auth, settled, pix_supplement)


def _batch(number: int, rows: list[str], production: bool, *, origin: str, generated_on: date | None):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    if (len(rows) < 3 or head[7:11] != "1C20" or form not in ("30", "31", "47") or head[13:16] != "040"
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicoob C/20 de títulos, versão 040 e contagem válida.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    notice = tail[59:65]
    confirmed = (production and head[16] == " " and head[17:72] == origin[:55]
                 and head[72:102] in (origin[55:], " " * 30) and head[222:230] == " " * 8
                 and tail[8:17] == " " * 9 and tail[41:59] == "0" * 18
                 and (notice == " " * 6 or (notice.isascii() and notice.isdigit()))
                 and tail[65:230] == " " * 165 and set(head_codes + tail_codes) <= {"00"})
    groups = _physical_groups(number, rows[1:-1], ("J", "J52", "J53", "Z"), identify=_boleto_segment)
    payments = tuple(_payment(group, form, confirmed, origin, generated_on) for group in groups)
    amounts = [p.payment_amount for p in payments]
    total = _read_amount(tail[23:41])
    if None in amounts or sum(amounts) != total:
        payments = tuple(replace(p, is_settled=False) for p in payments)
    return SicoobBoletoReturnBatch(number, form, "040", head[18:32], head[32:52].rstrip(" "), head[52:72],
                                   head_codes, tail_codes, total, payments)


def _commitment(item: SicoobBoletoReturnPayment):
    if item.j52 is None:
        return None
    party = item.j52.beneficiary
    return (item.payer_reference.lstrip(" "), party.registration_type, party.registration_number,
            item.payment_date, item.payment_amount)


def parse_sicoob_boleto_return(content: bytes, *, production: bool = False) -> SicoobBoletoReturn:
    """Lê títulos Sicoob; a baixa automática requer arquivo de produção e comprovante Z."""
    sequence, generated, batches = _read_sicoob_return(content, production, _batch, "Esperado um lote de títulos Sicoob.",
                                                      valid_company_name=identifiable_text)
    batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
    batches = _check_duplicate_keys(batches, attrgetter("barcode"))
    return SicoobBoletoReturn("087", sequence, generated, _check_duplicate_keys(batches, _commitment))
