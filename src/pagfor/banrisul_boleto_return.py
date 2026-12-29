"""Retorno BanriPag de boletos. Arquivo e lote 107, serviço de fornecedores."""

from dataclasses import dataclass, replace
from datetime import date
from operator import attrgetter
from re import fullmatch

from ._account_return import AccountReturnBatch, identifiable_text
from ._boleto_return import BoletoFields, BoletoReturnParty, BoletoReturnPaymentFields, _boleto_segment, _matches_name
from ._cnab240_return import _check_duplicate_keys, _occurrences, _physical_groups, _positive_digits, _read_amount
from ._tax_return import valid_numeric_registration
from .banrisul_account_return import (
    BanrisulReturnAuthentication, _authenticated, _batch_controls, _read_authentication, _read_banripag_return,
)


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturnParty(BoletoReturnParty):
    def _valid(self):
        return (self._identified() and valid_numeric_registration(self.registration_number[1:],
                                                                 cpf=self.registration_type == "1"))


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: BanrisulBoletoReturnParty
    beneficiary: BanrisulBoletoReturnParty
    guarantor: BanrisulBoletoReturnParty | None
    raw_reserved: str

    @classmethod
    def _read(cls, row: str):
        party = BanrisulBoletoReturnParty._read
        missing = row[131:147] in ("0" * 16, " " * 16) and row[147:187] == " " * 40
        return cls(int(row[8:13]), row[15:17], party(row[19:75]), party(row[75:131]),
                   None if missing else party(row[131:187]), row[187:])

    def _matches(self, name: str):
        # O pagador registrado na CIP pode ser terceiro em relação ao convênio BanriPag.
        return (self.instruction == "01" and self.payer._valid() and self.beneficiary._valid()
                and identifiable_text(name) and _matches_name(self.beneficiary.name, name)
                and (self.guarantor is None or self.guarantor._valid()) and self.raw_reserved == " " * 53)


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturnPixJ52:
    """J52 Pix, exposto somente para conferência manual."""

    sequence: int
    payer: BanrisulBoletoReturnParty
    beneficiary: BanrisulBoletoReturnParty
    pix_key: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturnPayment(BoletoReturnPaymentFields):
    j52: BanrisulBoletoReturnJ52 | None
    raw_j52: tuple[str, ...]
    raw_j53: str | None
    authentication: BanrisulReturnAuthentication | None
    is_settled: bool
    pix_j52: BanrisulBoletoReturnPixJ52 | None = None


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturnBatch(AccountReturnBatch):
    payments: tuple[BanrisulBoletoReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BanrisulBoletoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    bank_message: str
    header_occurrences: tuple[str, ...]
    batches: tuple[BanrisulBoletoReturnBatch, ...]


def _pix_j52(row: str) -> BanrisulBoletoReturnPixJ52:
    party = BanrisulBoletoReturnParty._read
    return BanrisulBoletoReturnPixJ52(
        int(row[8:13]), party(row[19:75]), party(row[75:131]),
        row[131:210].rstrip(" "), row[210:240].rstrip(" "),
    )


def _payment(group: list[str], form: str, confirmed: bool, generated: date | None):
    row, *extra = group
    j52 = [line for line in extra if _boleto_segment(line) == "J52"]
    if form == "47":
        if len(j52) != 1:
            raise ValueError("Esperado exatamente um J52 Pix na forma 47 do boleto BanriPag.")
        if tuple(_boleto_segment(line) for line in extra) not in (("J52",), ("J52", "Z")):
            raise ValueError("A forma 47 do boleto BanriPag não aceita J53, Z duplicado ou complemento fora de ordem.")
    elif not 1 <= len(j52) <= 2:
        raise ValueError("Esperado J52 obrigatório do boleto BanriPag, com até um segundo J52 de QR Code.")
    j53 = next((line for line in extra if _boleto_segment(line) == "J53"), None)
    z = next((line for line in extra if line[13] == "Z"), None)
    supplement = BanrisulBoletoReturnJ52._read(j52[0]) if form != "47" else None
    pix_supplement = (_pix_j52(j52[0]) if form == "47" else
                      _pix_j52(j52[1]) if len(j52) == 2 else None)
    auth = _read_authentication(z) if z else None
    fields = BoletoFields.read(row)
    settled = (confirmed and fields.confirmed_in_reais(row, form, generated, own_bank="041")
               and _positive_digits(fields.barcode[19:]) and len(j52) == 1 and j53 is None
               and supplement is not None and supplement._matches(fields.beneficiary_name)
               and z is not None and auth is not None and identifiable_text(auth.tracking_index)
               and auth.occurrences in ((), ("00",)) and _positive_digits(auth.authentication_1[:4])
               and _positive_digits(auth.authentication_1[4:8])
               and _authenticated(z, fields.our_number, fields.payment_date, fields.payment_amount))
    return BanrisulBoletoReturnPayment(*fields, supplement, tuple(line[14:] for line in j52),
                                       j53[14:] if j53 else None, auth, settled, pix_supplement)


def _batch(number: int, rows: list[str], confirmed: bool, *, origin: str, generated: date | None):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    if (len(rows) < 4 or head[7:11] != "1C20" or form not in ("30", "31", "47") or head[13:16] != "107"
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: esperado retorno BanriPag C/20 de boletos, versão 107 e contagem válida.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (confirmed and _batch_controls(head, tail, origin, head_codes, tail_codes)
                 and head[72:102] == origin[72:102] and identifiable_text(head[72:102])
                 and _occurrences(origin, start=181) in ((), ("00",))
                 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",))
                 and fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]", origin[151:157]) is not None)
    groups = _physical_groups(number, rows[1:-1], ("J", "J52", "J53", "Z"), identify=_boleto_segment, repeatable=("J52",))
    payments = tuple(_payment(group, form, confirmed, generated) for group in groups)
    total = _read_amount(tail[23:41])
    amounts = [payment.payment_amount for payment in payments]
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return BanrisulBoletoReturnBatch(number, form, "107", head[18:32], head[32:38], head[52:72],
                                     head_codes, tail_codes, total, payments)


def parse_banrisul_boleto_return(content: bytes, *, production: bool = False, payment_file: bool = False) -> BanrisulBoletoReturn:
    """Confirme a origem de produção e o retorno de pagamentos efetuados para autorizar a baixa de J/J52/Z."""
    version, sequence, generated, message, codes, confirmed, batches = _read_banripag_return(
        content, production, payment_file, _batch,
    )
    if confirmed:
        batches = _check_duplicate_keys(batches, attrgetter("barcode"))
        batches = _check_duplicate_keys(batches, lambda p: p.our_number.lstrip(" "))
        batches = _check_duplicate_keys(batches, lambda p: p.payer_reference.lstrip(" "))
        batches = _check_duplicate_keys(batches, lambda p: p.authentication.tracking_index.lstrip(" ") if p.authentication else None)
        batches = _check_duplicate_keys(batches, lambda p: (p.authentication.authentication_1, p.authentication.authentication_2)
                                        if p.authentication else None)
    return BanrisulBoletoReturn(version, sequence, generated, message, codes, batches)
