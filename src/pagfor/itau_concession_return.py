"""Retorno SISPAG de contas e tributos com código de arrecadação (O/Z)."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._cnab240_return import _occurrences, _read_amount, _read_date
from ._itau_collection import _confirmed_barcode
from .itau_account_return import _INCLUSIONS, _authentication, _identified_origin, _logical_groups, _positive, _read_itau_file
from .itau_boleto_tax_return import ItauPaymentReturn, ItauPaymentReturnBatch, _eligible, _Payment


@dataclass(frozen=True, slots=True, kw_only=True)
class ItauConcessionReturnPayment(_Payment):
    barcode: str
    concessionaire_name: str
    due_date: date | None
    currency: str
    currency_quantity: Decimal | None
    effective_amount: Decimal | None
    invoice_number: str
    raw_w_complements: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ItauConcessionReturnBatch(ItauPaymentReturnBatch[ItauConcessionReturnPayment]):
    service: str
    total_currency_quantity: Decimal | None


@dataclass(frozen=True, slots=True)
class ItauConcessionReturn(ItauPaymentReturn[ItauConcessionReturnPayment]):
    batches: tuple[ItauConcessionReturnBatch, ...]


def _quantity(field: str) -> Decimal | None:
    return Decimal(field).scaleb(-8) if field.isascii() and field.isdigit() else None


def _payment(rows: list[str], sequence: int, form: str, production: bool, generated_on: date | None, *, acbr_w_compatibility: bool = False):
    row = rows[0]
    if row[13] != "O":
        raise ValueError(f"Pagamento {sequence}: esperado segmento O.")
    barcode, name = row[17:65].rstrip(" "), row[65:95].rstrip(" ")
    due, day = _read_date(row[95:103]), _read_date(row[136:144])
    currency, quantity = row[103:106], _quantity(row[106:121])
    amount, paid = _read_amount(row[121:136]), _read_amount(row[144:159])
    invoice = row[162:171].rstrip(" ")
    payer, ours = row[174:194].rstrip(" "), row[215:230].rstrip(" ")
    # Anexo B, item 3.2, prevê DAC 1 nos casos excepcionais de módulo 11 no O.
    # Linhas digitáveis de indicador 8 aguardam homologação no retorno Itaú.
    optical = _confirmed_barcode(barcode, paid, exceptional_mod11_digit=1, allow_mod11_line_digit=False)
    segments = {"13": "234", "19": "1", "91": ""}[form]
    settled = (production and _eligible(row, generated_on, day, paid) and due is not None and bool(name)
               and currency == "REA" and quantity == 0 and amount == paid
               and optical is not None and optical[1] in segments and _positive(optical[15:19])
               and row[159:162] == row[171:174] == "   " and row[194:215] == " " * 21
               and row[162:171] in (" " * 9, "0" * 9))
    auth, raw_w = None, []
    for detail in rows[1:]:
        if detail[13] == "W" and auth is None and acbr_w_compatibility:
            raw_w.append(detail)
            settled = False
        elif detail[13] == "Z" and auth is None:
            auth, valid = _authentication(detail, payer, ours)
            settled = settled and valid and bool(auth.code.strip(" 0"))
        else:
            raise ValueError(f"Pagamento {sequence}: esperado O, W opcionais e Z opcional.")
    return ItauConcessionReturnPayment(
        sequence=sequence, movement=row[14:17], occurrences=_occurrences(row), payment_date=day,
        payment_amount=amount, effective_amount=paid, authentication=auth, is_settled=settled,
        payer_reference=payer, our_number=ours, barcode=barcode, concessionaire_name=name,
        due_date=due, currency=currency, currency_quantity=quantity, invoice_number=invoice,
        raw_w_complements=tuple(raw_w),
    )


def _batch(number: int, rows: list[str], production: bool, *, generated_on: date | None, acbr_w_compatibility: bool = False) -> ItauConcessionReturnBatch:
    header, trailer = rows[0], rows[-1]
    service, form = header[9:11], header[11:13]
    if (header[7:9] != "1C" or (service, form) not in {("20", "13"), ("98", "13"), ("22", "19"), ("22", "91")}
            or header[13:16] != "030" or trailer[7] != "5" or trailer[17:23] != f"{len(rows):06d}"):
        raise ValueError(f"Lote {number}: cabeçalho, forma ou trailer incompatível com arrecadação SISPAG.")
    head_codes, tail_codes = _occurrences(header), _occurrences(trailer)
    production = production and _identified_origin(header) and set(head_codes + tail_codes) <= {"00"}
    payments = [_payment(group, seq, form, production, generated_on, acbr_w_compatibility=acbr_w_compatibility) for seq, group in _logical_groups(number, rows)]
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento O.")
    total, quantity = _read_amount(trailer[23:41]), _quantity(trailer[41:56])
    included = [p for p in payments if p.movement in _INCLUSIONS]
    if (trailer[8:17] != " " * 9 or trailer[56:230] != " " * 174
            or any(p.movement not in _INCLUSIONS | {"519", "999"} for p in payments)
            or any(p.payment_amount is None or p.currency_quantity is None for p in included)
            or total != sum(p.payment_amount for p in included) or quantity != sum(p.currency_quantity for p in included)):
        payments = [replace(p, is_settled=False) for p in payments]
    else:
        bank_numbers = Counter(p.our_number for p in included)
        payments = [replace(p, is_settled=False) if p.is_settled and bank_numbers[p.our_number] > 1 else p
                    for p in payments]
    return ItauConcessionReturnBatch(number, form, header[18:32], header[52:72], head_codes, tail_codes,
                                    total, (total,), tuple(payments), service, quantity)


def parse_itau_concession_return(content: bytes, *, production: bool = False, acbr_w_compatibility: bool = False) -> ItauConcessionReturn:
    """Lê O/Z SISPAG. Identifique o canal de produção para habilitar a conferência de baixa."""
    if not isinstance(acbr_w_compatibility, bool):
        raise TypeError("Informe acbr_w_compatibility como booleano.")
    return ItauConcessionReturn(*_read_itau_file(content, production, partial(_batch, acbr_w_compatibility=acbr_w_compatibility), "arrecadação"))
