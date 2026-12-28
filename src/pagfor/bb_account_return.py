"""Retorno BB de pagamentos a fornecedores em conta, segmento A."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._acbr_account_return import AcbrAccountReturnRetention, _retention
from ._bb_return import _read_batches
from ._cnab240_return import _document, _occurrences, _read_amount, _read_date
from .bb_concession_return import BBReturnAuthentication, _CONFIRMED
from .models import BankAccount


_COMPLEMENTS_AFTER = {"A": ("B", "C", "Z"), "B": ("B", "C", "Z"), "C": ("C", "Z")}


@dataclass(frozen=True, slots=True)
class BBAccountReturnPayment:
    sequence: int
    movement: str
    clearing_house_code: str
    bank_account: BankAccount
    beneficiary_name: str
    payer_reference: str
    our_number: str
    payment_date: date | None
    payment_amount: Decimal | None
    currency: str
    effective_date: date | None
    effective_amount: Decimal | None
    occurrences: tuple[str, ...]
    is_settled: bool
    registration_type: str | None = None
    registration_number: str | None = None
    ispb: str | None = None
    credited_payment_account: str | None = None
    authentication: BBReturnAuthentication | None = None
    retentions: tuple[AcbrAccountReturnRetention, ...] = ()
    raw_b_complements: tuple[str, ...] = ()
    raw_c_complements: tuple[str, ...] = ()
    raw_information: str = ""


@dataclass(frozen=True, slots=True)
class BBAccountReturnBatch:
    number: int
    form: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    payments: tuple[BBAccountReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BBAccountReturn:
    kind: str
    batches: tuple[BBAccountReturnBatch, ...]


def _payment(row: str, sequence: int, processing: bool) -> BBAccountReturnPayment:
    payment_date, effective_date = _read_date(row[93:101]), _read_date(row[154:162])
    amount, effective = _read_amount(row[119:134]), _read_amount(row[162:177])
    codes = _occurrences(row)
    movement, currency = row[14:17], row[101:104]
    settled = (processing and movement == "000" and currency == "BRL" and bool(codes) and set(codes) <= _CONFIRMED
               and payment_date is not None and effective_date is not None and effective is not None
               and effective > 0 and amount == effective)
    return BBAccountReturnPayment(
        sequence=sequence, movement=movement, clearing_house_code=row[17:20],
        bank_account=BankAccount(row[20:23], row[23:28], row[28], row[29:41], row[41], row[42]),
        beneficiary_name=row[43:73].rstrip(" "), payer_reference=row[73:93].rstrip(" "),
        our_number=row[134:154].rstrip(" "), payment_date=payment_date, payment_amount=amount, currency=currency,
        effective_date=effective_date, effective_amount=effective, occurrences=codes, is_settled=settled,
        raw_information=row[177:217],
    )


def _complement(payment: BBAccountReturnPayment, segment: str, row: str, *, sequence: int) -> BBAccountReturnPayment:
    if segment == "B":
        return replace(payment, registration_type=row[17].rstrip(" "), registration_number=row[18:32].rstrip(" "),
                       ispb=row[232:240].rstrip(" "),
                       raw_b_complements=(*payment.raw_b_complements, row),
                       is_settled=(payment.is_settled and not payment.raw_b_complements
                                   and not any(char.isalpha() for char in row[18:32])))
    if segment == "C":
        payment = replace(payment, raw_c_complements=(*payment.raw_c_complements, row))
        codes = _occurrences(row)
        incoming_account = row[127:147].rstrip(" ")
        if (payment.credited_payment_account and incoming_account
                and payment.credited_payment_account != incoming_account):
            raise ValueError("Segmentos C possuem contas creditadas divergentes.")
        credited_payment_account = incoming_account or payment.credited_payment_account
        if row[17:127].strip():
            retention_row = row[:8] + f"{sequence:05d}" + row[13:]
            return replace(
                payment, credited_payment_account=credited_payment_account,
                retentions=(*payment.retentions, _retention(retention_row)), is_settled=False,
            )
        account_details = payment.bank_account
        has_credited_account = bool(incoming_account.strip("0"))
        account_consistent = (not has_credited_account or
                              (account_details.branch_number == "0" * 5
                               and account_details.account_number == "0" * 12))
        return replace(
            payment, credited_payment_account=credited_payment_account,
            is_settled=(payment.is_settled and set(codes) <= _CONFIRMED
                        and row[14:17] == " " * 3 and row[147:240] == " " * 93
                        and account_consistent
                        and (row[127:147] == " " * 20 or
                             (row[127:147].isascii() and row[127:147].isdigit()))),
        )
    codes = _occurrences(row)
    auth = BBReturnAuthentication(row[14:78].rstrip(" "), row[78:103].rstrip(" "), codes)
    return replace(payment, authentication=auth, is_settled=payment.is_settled and set(codes) <= _CONFIRMED)


def _parse_batch(number: int, records: list[str], processing: bool, *, service: str = "20",
                 forms: tuple[str, ...] = ("01", "03", "05", "41", "43"),
                 complement=_complement, require_identification: bool = False) -> BBAccountReturnBatch:
    header, trailer = records[0], records[-1]
    form = header[11:13]
    if header[7:11] != "1C" + service or form not in forms or trailer[7] != "5":
        raise ValueError(f"Lote {number}: esperados cabeçalho de fornecedores em conta e trailer tipo 5.")
    if trailer[17:23] != f"{len(records):06d}":
        raise ValueError(f"Lote {number}: quantidade de registros divergente no trailer.")
    header_codes, trailer_codes = _occurrences(header), _occurrences(trailer)
    may_settle = processing and header[50:52] == "  " and set(header_codes + trailer_codes) <= _CONFIRMED
    payments = []
    previous_segment = ""
    expected_sequence = 1
    previous_sequence: int | None = None
    for physical_sequence, row in enumerate(records[1:-1], 1):
        segment = row[13]
        raw_sequence = row[8:13]
        blank_sequence = segment in ("B", "C") and raw_sequence == "     "
        repeated_c_sequence = (
            segment == "C" and previous_sequence is not None and raw_sequence == f"{previous_sequence:05d}"
        )
        if row[7] != "3" or (
            not blank_sequence and not repeated_c_sequence and raw_sequence != f"{expected_sequence:05d}"
        ):
            raise ValueError(f"Lote {number}: esperado detalhe com sequencial {expected_sequence}.")
        if blank_sequence:
            sequence = expected_sequence
            previous_sequence = sequence
            expected_sequence += 1
        elif repeated_c_sequence:
            sequence = previous_sequence
        else:
            sequence = int(raw_sequence)
            previous_sequence = sequence
            expected_sequence += 1
        if segment == "A":
            payments.append(_payment(row, sequence, may_settle))
        elif segment in _COMPLEMENTS_AFTER.get(previous_segment, ()):
            payments[-1] = complement(payments[-1], segment, row, sequence=sequence)
        else:
            raise ValueError(
                f"Lote {number}, detalhe {physical_sequence}: esperado A com complementos opcionais B/C/Z em ordem."
            )
        previous_segment = segment
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um pagamento no segmento A.")
    if require_identification:
        payments = [replace(payment, is_settled=False)
                    if not (payment.registration_number and len(payment.registration_number) == 14
                            and payment.registration_number.isascii() and payment.registration_number.isdigit()
                            and _document(payment.registration_type, payment.registration_number)) else payment
                    for payment in payments]
    return BBAccountReturnBatch(number, form, header_codes, trailer_codes, tuple(payments))


def parse_bb_account_return(content: bytes, *, require_identification: bool = False) -> BBAccountReturn:
    """Lê retornos em conta; exija B para baixa com require_identification=True."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    kind, batches = _read_batches(content, partial(_parse_batch, require_identification=require_identification), allow_j_marker=False,
                                  empty_message="Esperado ao menos um lote de fornecedores em conta.")
    return BBAccountReturn(kind, batches)
