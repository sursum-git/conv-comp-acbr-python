"""Retorno Multipag Bradesco 089/012 de arrecadação com código de barras."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, unique_account_identities
from ._cnab240_return import _check_duplicate_keys, _occurrences, _read_amount, _read_date
from ._collection_barcode import _has_collection_identity, _ordinary_collection_profile, _payment_value_matches
from ._bradesco_collection_return import MultipagCollectionAuthentication, ordinary_receipt, read_collection_batch, read_complements
from .bradesco_account_return import BradescoReturnDebitList, _read_multipag_return


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnAuthentication(MultipagCollectionAuthentication):
    pass


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnPayment:
    sequence: int
    movement: str
    barcode: str
    concessionaire_name: str
    due_date: date | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_w_complements: tuple[str, ...]
    raw_b_complement: str | None
    debit_list: BradescoReturnDebitList | None
    authentication: BradescoConcessionReturnAuthentication | None
    is_settled: bool


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturnBatch(AccountReturnBatch):
    debit_notice: str
    payments: tuple[BradescoConcessionReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BradescoConcessionReturn(AccountReturn):
    environment_marker: str
    batches: tuple[BradescoConcessionReturnBatch, ...]


def _payment(group: list[str], confirmed: bool, generated: date | None, form: str) -> BradescoConcessionReturnPayment:
    row, *complements = group
    tax, b, debit, auth = read_complements(complements, BradescoConcessionReturnAuthentication)
    barcode, name = row[17:61], row[61:91].rstrip(" ")
    due, day = _read_date(row[91:99]), _read_date(row[99:107])
    amount = _read_amount(row[107:122])
    payer, ours = row[122:142].rstrip(" "), row[142:162].rstrip(" ")
    codes = _occurrences(row)
    settled = (confirmed and row[14:17] == "000" and codes == ("00",) and row[162:230] == " " * 68
               and aligned_identifier(name) and aligned_identifier(payer) and aligned_identifier(ours)
               and due is not None and due.year >= 1000 and day is not None and day.year >= 1000
               and generated is not None and day <= generated and amount is not None and amount > 0
               and _ordinary_collection_profile(barcode) and _has_collection_identity(barcode)
               and _payment_value_matches(barcode, amount, exceptional_mod11_digit=0)
               and ordinary_receipt(tax, b, debit, auth))
    return BradescoConcessionReturnPayment(
        int(row[8:13]), row[14:17], barcode, name, due, day, amount, payer, ours, row[162:230], codes,
        tax, b, debit, auth, settled,
    )


def parse_bradesco_concession_return(content: bytes, *, production: bool = False) -> BradescoConcessionReturn:
    """Lê arrecadação com O e complementos. Informe produção para conciliar o perfil convencional O/Z."""
    batch_reader = partial(read_collection_batch, principal="O", forms=("11",), payment_reader=_payment,
                           batch_type=BradescoConcessionReturnBatch)
    version, sequence, generated, marker, candidate, batches = _read_multipag_return(
        content, production, batch_reader, "Esperado ao menos um lote de arrecadação Bradesco.",
    )
    if candidate:
        batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
        batches = _check_duplicate_keys(batches, attrgetter("barcode"))
    return BradescoConcessionReturn(version, sequence, generated, marker, batches)
