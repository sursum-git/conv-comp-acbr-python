"""Retorno Sicredi de boletos e Pix QR. O serviço 03 da remessa retorna como 01."""

from dataclasses import dataclass, replace
from datetime import date
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, read_authentication, unique_account_identities
from ._boleto_return import BoletoFields, BoletoReturnParty, BoletoReturnPaymentFields, _boleto_segment, _matches_name
from ._cnab240_return import (
    _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _raw_occurrences_are_confirmed,
    _read_amount,
)
from ._tax_return import valid_numeric_registration
from .sicredi_account_return import SicrediReturnAuthentication, _read_sicredi_return


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturnParty(BoletoReturnParty):
    def _identified(self) -> bool:
        return (self.registration_number[0] == "0" and self.registration_type in ("1", "2")
                and valid_numeric_registration(self.registration_number[1:], cpf=self.registration_type == "1")
                and aligned_identifier(self.name))


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: SicrediBoletoReturnParty
    beneficiary: SicrediBoletoReturnParty
    guarantor: SicrediBoletoReturnParty | None
    raw_reserved: str

    @classmethod
    def _read(cls, row: str):
        party = SicrediBoletoReturnParty._read
        guarantor = None if row[131:187] == "0" * 16 + " " * 40 else party(row[131:187])
        return cls(int(row[8:13]), row[15:17], party(row[19:75]), party(row[75:131]), guarantor, row[187:])

    def _matches(self, identity: str, beneficiary_name: str) -> bool:
        return (self.instruction == "00" and self.raw_reserved == " " * 53 and self.payer._identified()
                and self.payer.registration_type == identity[0] and self.payer.registration_number == "0" + identity[1:15]
                and _matches_name(self.payer.name, identity[55:].rstrip(" ")) and self.beneficiary._identified()
                and aligned_identifier(beneficiary_name) and _matches_name(self.beneficiary.name, beneficiary_name)
                and (self.guarantor is None or self.guarantor._identified()))


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturnPixJ52:
    sequence: int
    instruction: str
    payer: SicrediBoletoReturnParty
    beneficiary: SicrediBoletoReturnParty
    pix_location: str
    pix_txid: str

    @classmethod
    def _read(cls, row: str):
        party = SicrediBoletoReturnParty._read
        return cls(int(row[8:13]), row[15:17], party(row[19:75]), party(row[75:131]),
                   row[131:210].rstrip(" "), row[210:240].rstrip(" "))


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturnPayment(BoletoReturnPaymentFields):
    j52: SicrediBoletoReturnJ52 | None
    raw_j52: str | None
    authentication: SicrediReturnAuthentication | None
    is_settled: bool
    raw_occurrences: str = ""
    pix_j52: SicrediBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturnBatch(AccountReturnBatch):
    payments: tuple[SicrediBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class SicrediBoletoReturn(AccountReturn):
    batches: tuple[SicrediBoletoReturnBatch, ...]


def _payment(group: list[str], form: str, confirmed: bool, identity: str, generated_on: date | None):
    row, *rest = group
    complements = {_boleto_segment(line): line for line in rest}
    raw, z = complements.get("J52"), complements.get("Z")
    if form == "47" and raw is None:
        raise ValueError("O retorno Sicredi Pix QR exige J52 após J.")
    supplement = SicrediBoletoReturnJ52._read(raw) if raw and form != "47" else None
    pix_supplement = SicrediBoletoReturnPixJ52._read(raw) if raw and form == "47" else None
    authentication = read_authentication(z, SicrediReturnAuthentication) if z else None
    fields = BoletoFields.read(row)
    raw_occurrences = row[230:240]
    settled = (form != "47" and confirmed and _raw_occurrences_are_confirmed(raw_occurrences)
               and fields.confirmed_in_reais(row, form, generated_on, own_bank="748", blank_bank_reference=True)
               and _positive_digits(fields.barcode[19:]) and supplement is not None
               and supplement._matches(identity, fields.beneficiary_name)
               and authentication is not None and aligned_identifier(authentication.code)
               and aligned_identifier(authentication.protocol) and authentication.occurrences in ((), ("00",))
               and z[103:230] == " " * 127)
    return SicrediBoletoReturnPayment(*fields, supplement, raw[14:] if raw else None, authentication, settled,
                                      raw_occurrences, pix_supplement)


def _batch(number: int, rows: list[str], production: bool, *, identity: str, generated_on: date | None):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    if (len(rows) < 3 or head[7:11] != "1C01" or form not in ("30", "31", "47") or head[13:16] != "040"
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno Sicredi de boletos C/01, formas 30/31/47, versão 040.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (production and head[16] == " " and head[17:102] == identity
                 and (head[57] == " " or (head[57].isascii() and head[57].isalnum()))
                 and aligned_identifier(identity[15:19]) and aligned_identifier(identity[55:])
                 and head[222:224] in ("01", "  ") and head[224:230] == " " * 6
                 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",))
                 and tail[8:17] == " " * 9 and tail[41:230] == "0" * 18 + " " * 171)
    groups = _physical_groups(number, rows[1:-1], ("J", "J52", "Z"), identify=_boleto_segment)
    payments = tuple(_payment(group, form, confirmed, identity, generated_on) for group in groups)
    total = _read_amount(tail[23:41])
    amounts = [p.payment_amount for p in payments]
    if None in amounts or sum(amounts) != total:
        payments = tuple(replace(p, is_settled=False) for p in payments)
    return SicrediBoletoReturnBatch(number, form, "040", head[18:32], head[32:36], head[52:72],
                                   head_codes, tail_codes, total, payments)


def parse_sicredi_boleto_return(content: bytes, *, production: bool = False) -> SicrediBoletoReturn:
    """Lê J/J52/Z do serviço de retorno 01. Informe produção para conciliar boletos identificados."""
    version, sequence, generated, confirmed, batches = _read_sicredi_return(
        content, production, _batch, "Esperado ao menos um lote de boletos Sicredi.",
    )
    if confirmed:
        batches = unique_account_identities(batches, normalize=lambda value: value.lstrip(" ") or None)
        batches = _check_duplicate_keys(batches, attrgetter("barcode"))
        batches = _check_duplicate_keys(batches, lambda p: p.payer_reference.lstrip(" ") or None)
    return SicrediBoletoReturn(version, sequence, generated, batches)
