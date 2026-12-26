"""Leitor de retornos Sicoob 087 com modalidades financeiras por lote."""

from dataclasses import dataclass
from datetime import date
from operator import attrgetter

from ._account_return import aligned_identifier, identifiable_text, unique_account_identities
from ._cnab240_return import _check_duplicate_keys, _replace_tagged_family
from .sicoob_account_return import SicoobAccountReturnBatch, _parse_batch as _account_batch, _read_sicoob_return
from .sicoob_boleto_return import SicoobBoletoReturnBatch, _batch as _boleto_batch, _commitment
from .sicoob_concession_return import SicoobConcessionReturnBatch, _batch as _concession_batch
from .sicoob_tax_return import SicoobTaxReturnBatch, _batch as _tax_batch, _fiscal_key


@dataclass(frozen=True, slots=True)
class SicoobReturn:
    """Retorno Sicoob; batch_types identifica as modalidades na ordem física."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[SicoobAccountReturnBatch | SicoobBoletoReturnBatch |
                   SicoobConcessionReturnBatch | SicoobTaxReturnBatch, ...]
    batch_types: tuple[str, ...]


def _batch(number, rows, confirmed, *, origin, generated_on):
    head = rows[0]
    if head[7:9] != "1C":
        raise ValueError(f"Lote {number}: retorno financeiro Sicoob não suportado.")
    service, form, version = head[9:11], head[11:13], head[13:16]
    if service == "20" and form in ("01", "05", "41", "43", "45") and version == "045":
        family, parser = "account", _account_batch
    elif service == "30" and form == "01" and version == "045":
        family, parser = "account", _account_batch
    elif service == "20" and form in ("30", "31", "47") and version == "040":
        family, parser = "boleto", _boleto_batch
    elif service == "22" and form == "11" and version == "012":
        family, parser = "concession", _concession_batch
    elif service == "22" and form in ("16", "17", "18", "21") and version == "012":
        family, parser = "tax", _tax_batch
    else:
        raise ValueError(f"Lote {number}: retorno financeiro Sicoob não suportado.")
    # O leitor de boleto aceita texto Latin-1; os demais exigem nome de empresa ASCII.
    candidate = confirmed and (family == "boleto" or aligned_identifier(origin[55:85]))
    return family, parser(number, rows, candidate, origin=origin, generated_on=generated_on)


def _post_process(tagged, production):
    batches = tuple(batch for _, batch in tagged)
    for field in ("code", "protocol"):
        batches = _check_duplicate_keys(batches, lambda payment: (
            getattr(payment.authentication, field).lstrip(" ") or None if payment.authentication else None))
    tagged = tuple((tag, batch) for (tag, _), batch in zip(tagged, batches))
    normalize = lambda value: value.lstrip(" ")
    tagged = _replace_tagged_family(tagged, "account",
                               lambda items: unique_account_identities(items, normalize=normalize))
    tagged = _replace_tagged_family(tagged, "boleto", lambda items: _check_duplicate_keys(
        _check_duplicate_keys(unique_account_identities(items, normalize=normalize), attrgetter("barcode")), _commitment))
    tagged = _replace_tagged_family(tagged, "concession", lambda items: _check_duplicate_keys(
        unique_account_identities(items, normalize=normalize), attrgetter("barcode")))
    if production:
        tagged = _replace_tagged_family(tagged, "tax", lambda items: _check_duplicate_keys(
            _check_duplicate_keys(unique_account_identities(items, normalize=lambda value: value.lstrip(" ") or None),
                                  lambda payment: payment.payer_reference.lstrip(" ") or None), _fiscal_key))
    return tuple(batch for _, batch in tagged)


def parse_sicoob_return(content: bytes, *, production: bool = False) -> SicoobReturn:
    """Lê conta, folha, boletos, arrecadação e tributos Sicoob 087."""
    sequence, generated_on, tagged = _read_sicoob_return(
        content, production, _batch, "Esperado ao menos um lote financeiro Sicoob.",
        valid_company_name=identifiable_text,
    )
    return SicoobReturn("087", sequence, generated_on, _post_process(tagged, production),
                        tuple("payroll" if family == "account" and batch.service == "30" else family
                              for family, batch in tagged))
