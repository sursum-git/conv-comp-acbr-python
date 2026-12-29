"""Retornos CNAB 240 de boletos (J/J52) e guias sem código de barras (N) do BB."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Generic, TypeVar

from ._bb_return import _read_batches
from ._boleto_return import _valid_barcode_digit
from ._cnab240 import _InvalidField, _registration_alphanumeric
from ._cnab240_return import _check_duplicate_keys, _occurrences, _read_amount, _read_date
from ._tax_return import valid_numeric_registration
from .bb_concession_return import BBReturnAuthentication, _CONFIRMED


@dataclass(frozen=True, slots=True)
class BBReturnParty:
    registration_type: str
    registration_number: str
    name: str


@dataclass(frozen=True, slots=True)
class BBBoletoReturnJ52:
    sequence: int
    instruction: str
    payer: BBReturnParty
    beneficiary: BBReturnParty
    sacador_avalista: BBReturnParty | None
    raw_complement: str
    pix_location: str | None = None
    pix_txid: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class _Payment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    payment_date: date | None
    payment_amount: Decimal | None
    occurrences: tuple[str, ...]
    is_settled: bool
    authentication: BBReturnAuthentication | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BBBoletoReturnPayment(_Payment):
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    currency_code: str
    j52: BBBoletoReturnJ52 | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BBTaxReturnPayment(_Payment):
    taxpayer_name: str
    revenue_code: str | None
    registration_type: str | None
    registration_number: str | None
    raw_complement: str
    raw_b_complements: tuple[str, ...] = ()
    raw_w_complements: tuple[str, ...] = ()


_Item = TypeVar("_Item", BBBoletoReturnPayment, BBTaxReturnPayment)


@dataclass(frozen=True, slots=True)
class BBPaymentReturnBatch(Generic[_Item]):
    number: int
    form: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    payments: tuple[_Item, ...]


@dataclass(frozen=True, slots=True)
class BBPaymentReturn(Generic[_Item]):
    kind: str
    batches: tuple[BBPaymentReturnBatch[_Item], ...]


_FORMS = {"J": {"30", "31", "47"}, "N": {"16", "17", "18", "21", "22", "23", "24", "25", "26", "27"}}
_TAX_NUMERIC_END = {"16": 212, "17": 185, "18": 209, "22": 229, "23": 229, "24": 229}
_TAX_AMOUNT_FIELDS = {
    "17": ((140, 155), (155, 170), (170, 185)),
    "16": ((159, 174), (174, 189), (189, 204)),
    "18": ((164, 179), (179, 194), (194, 209)),
    "22": ((186, 201), (201, 215), (215, 229)),
    "23": ((186, 201), (201, 215), (215, 229)),
    "24": ((186, 201), (201, 215), (215, 229)),
    "21": ((156, 171), (171, 186), (186, 201), (201, 216)),
}


def _positive_digits(field: str) -> bool:
    return field.isascii() and field.isdigit() and int(field) > 0


def _tax_amounts_match(row: str, form: str) -> bool:
    fields = _TAX_AMOUNT_FIELDS.get(form)
    total = row[95:110]
    if fields is None or not total.isascii() or not total.isdigit():
        return False
    components = [row[start:end] for start, end in fields]
    return all(value.isascii() and value.isdigit() for value in components) and sum(map(int, components)) == int(total)


def _tax_dates_match(row: str, form: str) -> bool:
    def competence(value: str, *, thirteenth: bool = False) -> bool:
        return (len(value) == 6 and value.isascii() and value.isdigit() and value[2:] != "0000"
                and "01" <= value[:2] <= ("13" if thirteenth else "12"))

    if form == "17":
        return competence(row[134:140], thirteenth=True)
    if form == "16":
        return _read_date(row[134:142]) is not None and _read_date(row[204:212]) is not None
    if form == "18":
        return _read_date(row[134:142]) is not None
    if form in ("22", "23", "24"):
        return _read_date(row[134:142]) is not None and competence(row[167:173])
    if form == "21":
        return _read_date(row[216:224]) is not None and competence(row[224:230])
    return False


def _matches_tax_guide(row: str, form: str) -> bool:
    revenue, kind, document = row[110:116], row[116:118], row[118:132]
    # Os tipos adicionais permanecem disponíveis no retorno para conferência.
    if not (_positive_digits(revenue) and kind in ("01", "02", "03", "04") and _positive_digits(document)):
        return False
    if kind in ("01", "02") and not valid_numeric_registration(document, cpf=kind == "02"):
        return False
    if form == "21":
        # N8 não repete a forma: a inscrição ocupa 133–140 e o período alcança a posição 230.
        return (bool(row[132:140].strip()) and row[140:230].isascii() and row[140:230].isdigit()
                and _read_date(row[216:224]) is not None and _read_date("01" + row[224:230]) is not None)
    end = _TAX_NUMERIC_END.get(form)
    return (end is not None and row[132:134] == form and row[134:end].isascii() and row[134:end].isdigit()
            and row[end:230] == " " * (230 - end) and (form != "18" or revenue == "006106"))


def _payment(row: str, sequence: int, form: str, processing: bool) -> BBBoletoReturnPayment | BBTaxReturnPayment:
    boleto = row[13] == "J"
    movement = row[14:17]
    codes = _occurrences(row)
    payment_date = _read_date(row[144:152] if boleto else row[87:95])
    amount = _read_amount(row[152:167] if boleto else row[95:110])
    eligible = (processing and movement == "000" and bool(codes) and set(codes) <= _CONFIRMED
                and payment_date is not None and amount is not None and amount > 0)
    if boleto:
        currency = row[222:224]
        barcode = row[17:61]
        matches_form = (barcode.startswith("001")) == (form == "30")
        valid_barcode = _valid_barcode_digit(barcode) and barcode[:3] != "000" and barcode[3] == "9"
        beneficiary_name = row[61:91].rstrip(" ")
        due_date = _read_date(row[91:99])
        title_amount = _read_amount(row[99:114])
        barcode_amount = _read_amount(barcode[9:19])
        discount = _read_amount(row[114:129])
        addition = _read_amount(row[129:144])
        consistent = (bool(beneficiary_name.strip()) and beneficiary_name.isprintable() and due_date is not None
                      and title_amount is not None and title_amount > 0
                      and barcode_amount in (Decimal("0"), title_amount) and discount is not None
                      and addition is not None and title_amount - discount + addition == amount)
        return BBBoletoReturnPayment(
            sequence=sequence, movement=movement, payment_date=payment_date, payment_amount=amount,
            occurrences=codes, is_settled=form != "47" and eligible and currency == "09" and matches_form and valid_barcode and consistent,
            barcode=barcode.rstrip(" "), beneficiary_name=beneficiary_name, due_date=due_date,
            title_amount=title_amount, discount=discount, addition=addition, currency_code=currency,
            payer_reference=row[182:202].rstrip(" "), our_number=row[202:222].rstrip(" "),
        )
    described = form not in ("25", "26", "27")
    return BBTaxReturnPayment(
        sequence=sequence, movement=movement, payment_date=payment_date, payment_amount=amount, occurrences=codes,
        is_settled=eligible and _matches_tax_guide(row, form) and _tax_amounts_match(row, form)
        and _tax_dates_match(row, form),
        payer_reference=row[17:37].rstrip(" "),
        our_number=row[37:57].rstrip(" "), taxpayer_name=row[57:87].rstrip(" "),
        revenue_code=row[110:116] if described else None, registration_type=row[116:118] if described else None,
        registration_number=row[118:132] if described else None, raw_complement=row[110:230],
    )


def _party(field: str) -> BBReturnParty:
    return BBReturnParty(field[0], field[1:16], field[16:56].rstrip(" "))


def _identified(party: BBReturnParty) -> bool:
    if (party.registration_type in ("1", "2") and party.registration_number.isascii()
            and party.registration_number.isdigit() and int(party.registration_number) > 0 and bool(party.name)):
        return True
    if (party.registration_type != "2" or len(party.registration_number) != 15
            or not party.registration_number.startswith("0") or not party.name.strip()
            or not any(char.isalpha() for char in party.registration_number)):
        return False
    try:
        _registration_alphanumeric(party.registration_number[1:])
    except _InvalidField:
        return False
    return True


def _identified_for_settlement(party: BBReturnParty) -> bool:
    return (party.registration_type in ("1", "2") and len(party.registration_number) == 15
            and party.registration_number.startswith("0")
            and valid_numeric_registration(party.registration_number[1:], cpf=party.registration_type == "1")
            and bool(party.name.strip()) and party.name.isprintable())


def _add_j52(payment: BBBoletoReturnPayment, sequence: int, row: str, form: str) -> BBBoletoReturnPayment:
    instruction = row[15:17]
    if instruction != payment.movement[1:]:
        raise ValueError(f"Detalhe {sequence}: instrução do J52 divergente do J.")
    payer, beneficiary = _party(row[19:75]), _party(row[75:131])
    raw = row[131:240]
    candidate = _party(raw)
    guarantor = candidate if raw[56:] == " " * 53 and _identified(candidate) else None
    conventional = guarantor is not None or raw == "0" * 16 + " " * 93
    if form == "47":
        guarantor = None
    complement = BBBoletoReturnJ52(sequence, instruction, payer, beneficiary, guarantor, raw,
                                  raw[:79].rstrip(" ") if form == "47" else None,
                                  raw[79:].rstrip(" ") if form == "47" else None)
    return replace(payment, j52=complement, is_settled=payment.is_settled and conventional
                   and _identified_for_settlement(payer) and _identified_for_settlement(beneficiary)
                   and (guarantor is None or _identified_for_settlement(guarantor)))


def _parse_batch(number: int, records: list[str], processing: bool, *, principal: str,
                 require_identification: bool = False) -> BBPaymentReturnBatch:
    header, trailer = records[0], records[-1]
    form = header[11:13]
    if header[7:11] != "1C98" or form not in _FORMS[principal] or trailer[7] != "5":
        raise ValueError(f"Lote {number}: cabeçalho ou trailer incompatível com {principal}.")
    if trailer[17:23] != f"{len(records):06d}":
        raise ValueError(f"Lote {number}: quantidade de registros divergente no trailer.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    may_settle = processing and header[50:52] == "  " and set(header_codes + trailer_codes) <= _CONFIRMED
    payments = []
    previous_segment = ""
    for sequence, row in enumerate(records[1:-1], 1):
        blank_b_sequence = principal == "N" and row[13] == "B" and row[8:13] == "     "
        if row[7] != "3" or (row[8:13] != f"{sequence:05d}" and not blank_b_sequence):
            raise ValueError(f"Lote {number}: esperado detalhe com sequencial {sequence}.")
        segment = row[13]
        if segment == "J" and row[14] == " ":
            segment = "J" + row[17:19]
        if segment == principal:
            payments.append(_payment(row, sequence, form, may_settle))
        elif segment == "J52" and previous_segment == "J":
            payments[-1] = _add_j52(payments[-1], sequence, row, form)
        elif principal == "N" and segment == "B" and previous_segment in ("N", "B"):
            previous = payments[-1]
            payments[-1] = replace(previous, raw_b_complements=(*previous.raw_b_complements, row), is_settled=False)
        elif principal == "N" and segment == "W" and previous_segment in ("N", "B", "W"):
            previous = payments[-1]
            payments[-1] = replace(previous, raw_w_complements=(*previous.raw_w_complements, row), is_settled=False)
        elif segment == "Z" and previous_segment in (principal, "J52", "B", "W"):
            previous = payments[-1]
            codes = _occurrences(row)
            auth = BBReturnAuthentication(row[14:78].rstrip(" "), row[78:103].rstrip(" "), codes)
            payments[-1] = replace(previous, authentication=auth,
                                   is_settled=previous.is_settled and set(codes) <= _CONFIRMED)
        else:
            raise ValueError(f"Lote {number}, detalhe {sequence}: segmento {segment!r} inesperado.")
        previous_segment = segment
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento no segmento {principal}.")
    if principal == "J" and require_identification:
        payments = [replace(payment, is_settled=False) if payment.j52 is None else payment for payment in payments]
    return BBPaymentReturnBatch(number, form, header_codes, trailer_codes, tuple(payments))


def parse_bb_boleto_return(content: bytes, *, require_identification: bool = False) -> BBPaymentReturn[BBBoletoReturnPayment]:
    """Lê boletos BB; exija J52 para baixa com require_identification=True."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    kind, batches = _read_batches(content, partial(_parse_batch, principal="J", require_identification=require_identification), allow_j_marker=True,
                                  empty_message="Esperado ao menos um lote de boletos.")
    return BBPaymentReturn(kind, _check_duplicate_keys(batches, lambda payment: payment.barcode or None))


def parse_bb_tax_return(content: bytes) -> BBPaymentReturn[BBTaxReturnPayment]:
    """Lê arquivo BB de guias sem código de barras (N), com autenticação Z opcional."""
    kind, batches = _read_batches(content, partial(_parse_batch, principal="N"), allow_j_marker=False,
                                  empty_message="Esperado ao menos um lote de tributos.")
    return BBPaymentReturn(kind, batches)
