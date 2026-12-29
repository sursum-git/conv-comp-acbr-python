"""Envelope de arquivo de retorno CNAB 240 do Banco do Brasil."""

from collections.abc import Callable
from dataclasses import replace
from typing import TypeVar

from ._cnab240_return import _check_duplicate_keys, _document, _read_lots, _read_rows


_Batch = TypeVar("_Batch")
_RETURN_KINDS = ("PREVIA", "PROCESSAMEN", "CONSOLIDADO", "RECUSADO", "ESPORADICO", "INTRADIA")


def _meaningful_identifier(value: str) -> str | None:
    value = value.strip()
    return value if value.strip(" 0") else None


def _check_duplicate_identifiers(batches: tuple[_Batch, ...]) -> tuple[_Batch, ...]:
    """Mantenha colisões de identificadores do arquivo para conferência manual."""
    batches = tuple(replace(batch, payments=tuple(
        replace(payment, is_settled=False)
        if payment.is_settled and (
            any(value and not value.isprintable() for value in (payment.payer_reference, payment.our_number))
            or not (_meaningful_identifier(payment.payer_reference) or _meaningful_identifier(payment.our_number))
        ) else payment
        for payment in batch.payments
    )) for batch in batches)
    for key in (
        lambda payment: _meaningful_identifier(payment.payer_reference),
        lambda payment: _meaningful_identifier(payment.our_number),
        lambda payment: _meaningful_identifier(payment.authentication.legal_authentication)
        if payment.authentication else None,
        lambda payment: _meaningful_identifier(payment.authentication.bank_protocol)
        if payment.authentication else None,
    ):
        batches = _check_duplicate_keys(batches, key)
    return batches


def _return_kind(field: str, allow_j_marker: bool) -> str:
    for kind in _RETURN_KINDS:
        plain = kind.ljust(11)
        if field == plain or (allow_j_marker and field == plain[:10] + "J"):
            return kind
    raise ValueError(f"Tipo de retorno BB desconhecido nas posições 181–191: {field!r}.")


def _read_batches(content: bytes, parse_batch: Callable[[int, list[str], bool], _Batch], *,
                  allow_j_marker: bool, empty_message: str) -> tuple[str, tuple[_Batch, ...]]:
    rows = _read_rows(content, b"001", "BB")
    if len(rows) < 2 or rows[0][:8] != "00100000" or rows[0][142] != "2" or rows[-1][:8] != "00199999":
        raise ValueError("Esperados cabeçalho de retorno do BB e trailer de arquivo.")
    kind = _return_kind(rows[0][180:191], allow_j_marker)
    # A identificação é estrutural: a integração ainda deve comparar a empresa esperada.
    # CNPJ alfanumérico ainda não foi homologado para conciliação automática.
    file_registration = rows[0][17:32]
    file_document = file_registration[1:]
    valid_file_document = file_document.isascii() and file_document.isdigit() and _document(
        file_registration[0], file_document,
    )
    processing = (kind == "PROCESSAMEN" and rows[0][50:52] == "  "
                  and valid_file_document)
    def read_batch(number: int, records: list[str], confirmed: bool) -> _Batch:
        # Um lote divergente permanece disponível, mas seus pagamentos não são baixados.
        batch_registration = records[0][17:32]
        batch_document = batch_registration[1:]
        valid_batch_document = batch_document.isascii() and batch_document.isdigit() and _document(
            batch_registration[0], batch_document,
        )
        return parse_batch(number, records, confirmed and valid_batch_document
                           and batch_registration == file_registration)

    batches = _read_lots(rows, read_batch, processing, empty_message)
    return kind, _check_duplicate_identifiers(batches)
