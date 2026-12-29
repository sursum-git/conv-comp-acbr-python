"""Leitor unificado de retornos financeiros Santander CNAB 240."""

from dataclasses import dataclass, field
from datetime import date
from functools import partial
from operator import attrgetter

from ._account_return import unique_account_identities
from ._cnab240_return import _check_bank_numbers, _check_duplicate_keys, _raw_file_header, _read_lots, _replace_typed_family as _replace_family
from ._santander_financial_return import _financial_return_confirmed
from .santander_account_return import (
    SantanderAccountReturnBatch, _parse_batch as _account_batch, _read_santander_file,
)
from .santander_payroll_return import _parse_payroll_batch, _payroll_file_controls
from .santander_oct_return import SantanderOctReturnBatch, _batch as _oct_batch
from .santander_boleto_return import (
    SantanderBoletoReturnBatch, _batch as _boleto_batch, _commitment as _boleto_commitment,
)
from .santander_concession_return import SantanderConcessionReturnBatch, _batch as _concession_batch
from .santander_tax_return import (
    SantanderTaxReturnBatch, _GARE_FORMS, _batch as _tax_batch, _federal_commitment,
)


_ACCOUNT_FORMS = frozenset(("01", "03", "05", "10", "20", "45"))
_PAYROLL_FORMS = frozenset(("01", "05"))
_BOLETO_FORMS = frozenset(("30", "31", "47"))
_FEDERAL_FORMS = frozenset(("16", "17", "18"))
_VEHICLE_FORMS = frozenset(("25", "26", "27"))
_TAX_FORMS = _FEDERAL_FORMS | frozenset(_GARE_FORMS) | _VEHICLE_FORMS


@dataclass(frozen=True, slots=True)
class SantanderReturn:
    """Arquivo Santander 060 com lotes financeiros preservados na ordem física."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    batches: tuple[
        SantanderAccountReturnBatch | SantanderBoletoReturnBatch | SantanderTaxReturnBatch | SantanderConcessionReturnBatch | SantanderOctReturnBatch,
        ...,
    ]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _parse_batch(number: int, rows: list[str], _ignored: bool, *, account_confirmed: bool,
                 financial_confirmed: bool, generated_on: date | None, identity: str, origin: str, file_trailer: str,
                 require_identification: bool = False):
    header = rows[0]
    if header[7:16] == "1I03  020":
        raise ValueError("Lote DDA Santander I/03/020 exige parse_santander_dda_return.")
    if header[7:9] != "1C":
        raise ValueError(f"Lote {number}: não é um retorno financeiro Santander suportado.")
    service, form = header[9:11], header[11:13]
    if (service == "20" and form in _ACCOUNT_FORMS) or (service == "23" and form == "03"):
        return _account_batch(number, rows, account_confirmed, generated_on=generated_on, identity=identity[:35],
                              require_identification=require_identification)
    if service == "30" and form in _PAYROLL_FORMS:
        return _parse_payroll_batch(
            number, rows, False, generated_on=generated_on, identity=identity,
            file_controls=_payroll_file_controls(origin, file_trailer),
        )
    if form == "35":
        return _oct_batch(number, rows, False)
    if service == "20" and form in _BOLETO_FORMS:
        return _boleto_batch(number, rows, financial_confirmed, origin=origin, generated=generated_on,
                             require_identification=require_identification)
    if ((service == "22" and form in _TAX_FORMS)
            or (service == "14" and form in _VEHICLE_FORMS)):
        return _tax_batch(number, rows, financial_confirmed, origin=origin, generated=generated_on)
    if service == "22" and form == "11":
        return _concession_batch(number, rows, financial_confirmed, origin=origin, generated=generated_on)
    raise ValueError(f"Lote {number}: não é um retorno financeiro Santander suportado.")


def _receipt_key(payment, field: str) -> str | None:
    if payment.authentication is None:
        return None
    value = getattr(payment.authentication, field).lstrip(" ")
    return value if value.strip(" 0") else None


def _post_process(batches, account_confirmed: bool):
    # O mesmo comprovante em modalidades diferentes exige conciliação manual.
    for field in ("code", "protocol"):
        batches = _check_duplicate_keys(batches, lambda payment: _receipt_key(payment, field))
    if account_confirmed:
        batches = _replace_family(batches, SantanderAccountReturnBatch, _check_bank_numbers)
    batches = _replace_family(
        batches, SantanderBoletoReturnBatch,
        lambda family: _check_duplicate_keys(
            _check_duplicate_keys(unique_account_identities(family, normalize=lambda field: field.lstrip(" ")),
                                  lambda item: item.barcode or None),
            _boleto_commitment,
        ),
    )
    batches = _replace_family(
        batches, SantanderTaxReturnBatch,
        lambda family: _check_duplicate_keys(
            _check_duplicate_keys(unique_account_identities(family, normalize=lambda field: field.lstrip(" ")),
                                  lambda item: item.payer_reference.lstrip(" ")),
            _federal_commitment,
        ),
    )
    return _replace_family(
        batches, SantanderConcessionReturnBatch,
        lambda family: _check_duplicate_keys(
            _check_duplicate_keys(unique_account_identities(family, normalize=lambda field: field.lstrip(" ")),
                                  attrgetter("barcode")),
            lambda item: item.payer_reference.lstrip(" "),
        ),
    )


def parse_santander_return(content: bytes, *, production: bool = False,
                           require_identification: bool = False) -> SantanderReturn:
    """Lê lotes financeiros A (conta ou folha), J, N e O Santander 060.

    A captura DDA I/03/020 permanece em :func:`parse_santander_dda_return`.
    """
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    rows, version, sequence, generated_on, codes, account_confirmed = _read_santander_file(content, production)
    batches = _read_lots(
        rows,
        partial(
            _parse_batch, account_confirmed=account_confirmed,
            financial_confirmed=_financial_return_confirmed(rows, account_confirmed, codes, sequence),
            generated_on=generated_on, identity=rows[0][17:102], origin=rows[0], file_trailer=rows[-1],
            require_identification=require_identification,
        ),
        False,
        "Esperado ao menos um lote de retorno financeiro Santander.",
    )
    return SantanderReturn(version, sequence, generated_on, codes, _post_process(batches, account_confirmed),
                           raw_header=_raw_file_header(content))
