"""Leitura de retornos financeiros Sicredi com modalidades em lotes distintos."""

from dataclasses import dataclass
from datetime import date

from ._account_return import unique_account_identities
from ._cnab240_return import _check_duplicate_keys
from .sicredi_account_return import SicrediAccountReturnBatch, _parse_batch as _account_batch, _read_sicredi_return
from .sicredi_boleto_return import SicrediBoletoReturnBatch, _batch as _boleto_batch
from .sicredi_concession_return import SicrediConcessionReturnBatch, _batch as _concession_batch
from .sicredi_tax_return import SicrediTaxReturnBatch, _batch as _tax_batch, _fiscal_key


@dataclass(frozen=True, slots=True)
class SicrediReturn:
    """Retorno Sicredi 089, preservando a ordem física dos lotes financeiros."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[SicrediAccountReturnBatch | SicrediBoletoReturnBatch | SicrediConcessionReturnBatch | SicrediTaxReturnBatch, ...]


def _batch(number, rows, confirmed, *, generated_on, identity):
    header = rows[0]
    service, form, version = header[9:11], header[11:13], header[13:16]
    if header[7:9] != "1C":
        raise ValueError(f"Lote {number}: retorno financeiro Sicredi não suportado.")
    if service == "20" and form in ("01", "10", "41", "45") and version == "045":
        parser = _account_batch
    elif service == "01" and form in ("30", "31", "47") and version == "040":
        parser = _boleto_batch
    elif service == "22" and form == "11" and version == "012":
        parser = _concession_batch
    elif service == "22" and form in ("16", "17", "18") and version == "012":
        parser = _tax_batch
    else:
        raise ValueError(f"Lote {number}: retorno financeiro Sicredi não suportado.")
    return parser(number, rows, confirmed, generated_on=generated_on, identity=identity)


def _replace_family(batches, family, transform):
    indexes = tuple(index for index, batch in enumerate(batches) if isinstance(batch, family))
    if not indexes:
        return batches
    replacement = transform(tuple(batches[index] for index in indexes))
    result = list(batches)
    for index, batch in zip(indexes, replacement):
        result[index] = batch
    return tuple(result)


def _financial_identities(batches):
    return unique_account_identities(batches, normalize=lambda value: value.lstrip(" ") or None)


def _post_process(batches):
    # Um comprovante repetido em modalidades distintas também impede a baixa.
    batches = _check_duplicate_keys(batches, lambda payment: (
        payment.authentication.code.lstrip(" ") or None if payment.authentication else None))
    batches = _check_duplicate_keys(batches, lambda payment: (
        payment.authentication.protocol.lstrip(" ") or None if payment.authentication else None))
    batches = _replace_family(batches, SicrediAccountReturnBatch, unique_account_identities)
    batches = _replace_family(batches, SicrediBoletoReturnBatch, lambda family: _check_duplicate_keys(
        _check_duplicate_keys(_financial_identities(family), lambda payment: payment.barcode),
        lambda payment: payment.payer_reference.lstrip(" ") or None))
    batches = _replace_family(batches, SicrediConcessionReturnBatch, lambda family: _check_duplicate_keys(
        _check_duplicate_keys(_financial_identities(family), lambda payment: payment.barcode),
        lambda payment: payment.payer_reference.lstrip(" ") or None))
    return _replace_family(batches, SicrediTaxReturnBatch, lambda family: _check_duplicate_keys(
        _check_duplicate_keys(_financial_identities(family), lambda payment: payment.payer_reference.lstrip(" ") or None),
        _fiscal_key))


def parse_sicredi_return(content: bytes, *, production: bool = False) -> SicrediReturn:
    """Lê lotes de conta, boletos, arrecadação e tributos Sicredi 089."""
    version, sequence, generated_on, confirmed, batches = _read_sicredi_return(
        content, production, _batch, "Esperado ao menos um lote financeiro Sicredi.",
    )
    if confirmed:
        batches = _post_process(batches)
    return SicrediReturn(version, sequence, generated_on, batches)
