"""Campos comuns dos retornos de transferência em conta com segmentos A/B/Z."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._cnab240_return import _check_duplicate_keys, _occurrences


@dataclass(frozen=True, slots=True)
class ReturnAuthentication:
    sequence: int
    code: str
    protocol: str
    occurrences: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AccountReturnPayment:
    sequence: int
    movement: str
    instruction: str
    clearing_house: str
    beneficiary_bank: str
    beneficiary_account: str
    beneficiary_name: str
    payer_reference: str
    our_number: str
    scheduled_date: date | None
    scheduled_amount: Decimal | None
    effective_date: date | None
    effective_amount: Decimal | None
    ted_purpose: str
    occurrences: tuple[str, ...]
    beneficiary_document_type: str | None
    beneficiary_document: str | None
    raw_b_complement: str | None


@dataclass(frozen=True, slots=True)
class AccountReturnBatch:
    number: int
    form: str
    version: str
    company_tax_id: str
    agreement_code: str
    debit_account: str
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    total_amount: Decimal | None


@dataclass(frozen=True, slots=True)
class AccountReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None


def read_authentication(row, auth_type):
    return auth_type(int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "), _occurrences(row))


def identifiable_text(field: str) -> bool:
    return (not field.startswith(" ") and field.isprintable()
            and any(char.isalnum() and char != "0" for char in field))


def aligned_identifier(field: str) -> bool:
    return field.isascii() and identifiable_text(field)


def unique_account_identities(batches, *, normalize: Callable[[str], str | None] = str):
    """Compara identidades segundo o perfil bancário, preservando os valores do retorno."""
    batches = _check_duplicate_keys(batches, lambda p: normalize(p.our_number))
    batches = _check_duplicate_keys(batches, lambda p: normalize(p.authentication.code) if p.authentication else None)
    return _check_duplicate_keys(batches, lambda p: normalize(p.authentication.protocol) if p.authentication else None)
