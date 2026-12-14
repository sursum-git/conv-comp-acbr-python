"""Retorno Multipag Bradesco 089/012 de arrecadação com código de barras."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial
from operator import attrgetter

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, unique_account_identities
from ._cnab240_return import _check_duplicate_keys
from ._cnab240_fgts import FGTSW1ReturnComplement, _read_fgts_w1_return
from ._collection_barcode import _has_collection_identity, _ordinary_collection_profile, _payment_value_matches
from ._concession_return import read_concession_return_fields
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
    fgts_w1_complements: tuple[FGTSW1ReturnComplement, ...] = ()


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
    fgts_w1_complements = tuple(
        parsed for detail in tax if (parsed := _read_fgts_w1_return(detail)) is not None
    )
    fields = read_concession_return_fields(row)
    settled = (confirmed and fields.movement == "000" and fields.occurrences == ("00",)
               and fields.raw_reserved == " " * 68 and aligned_identifier(fields.concessionaire_name)
               and aligned_identifier(fields.payer_reference) and aligned_identifier(fields.our_number)
               and fields.due_date is not None and fields.due_date.year >= 1000
               and fields.payment_date is not None and fields.payment_date.year >= 1000
               and generated is not None and fields.payment_date <= generated
               and fields.payment_amount is not None and fields.payment_amount > 0
               and _ordinary_collection_profile(fields.barcode) and _has_collection_identity(fields.barcode)
               and _payment_value_matches(fields.barcode, fields.payment_amount, exceptional_mod11_digit=0)
               and ordinary_receipt(tax, b, debit, auth))
    return BradescoConcessionReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.concessionaire_name, fields.due_date,
        fields.payment_date, fields.payment_amount, fields.payer_reference, fields.our_number, fields.raw_reserved,
        fields.occurrences, tax, b, debit, auth, settled, fgts_w1_complements,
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
