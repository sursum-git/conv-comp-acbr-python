"""Leitor de retornos Sicoob 087 com modalidades financeiras por lote."""

from dataclasses import dataclass, field
from datetime import date
from functools import partial
from operator import attrgetter

from ._account_return import aligned_identifier, identifiable_text, unique_account_identities
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _SICOOB_EXTRA, _batch as _acbr_tax_batch
from ._cnab240_return import _check_duplicate_keys, _check_duplicate_multikeys, _raw_file_header, _replace_tagged_family
from .sicoob_account_return import (
    SicoobAccountReturnBatch, _parse_batch as _account_batch, _read_sicoob_return, _validate_supplier_b_layout,
)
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
                   SicoobConcessionReturnBatch | SicoobTaxReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _batch(number, rows, confirmed, *, origin, generated_on, supplier_b_layout):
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
    elif service == "22" and form in _SICOOB_EXTRA.forms and version == _SICOOB_EXTRA.batch_version:
        return "tax_acbr", _acbr_tax_batch(number, rows, False, profile=_SICOOB_EXTRA)
    else:
        raise ValueError(f"Lote {number}: retorno financeiro Sicoob não suportado.")
    # O leitor de boleto aceita texto Latin-1; os demais exigem nome de empresa ASCII.
    candidate = confirmed and (family == "boleto" or aligned_identifier(origin[55:85]))
    options = {"supplier_b_layout": supplier_b_layout} if family == "account" else {}
    return family, parser(number, rows, candidate, origin=origin, generated_on=generated_on, **options)


def _authentication_keys(payment, field):
    authentication = getattr(payment, "authentication", None)
    if authentication:
        yield getattr(authentication, field).lstrip(" ") or None
    start, end = (0, 64) if field == "code" else (64, 89)
    for complement in getattr(payment, "complements", ()):
        if complement.segment == "Z":
            yield complement.raw_fields[start:end].strip(" ") or None


def _post_process(tagged, production):
    batches = tuple(batch for _, batch in tagged)
    for field in ("code", "protocol"):
        batches = _check_duplicate_multikeys(batches, lambda payment: _authentication_keys(payment, field))
    # A referência da empresa não é o Nosso Número; repetição pede conferência.
    def company_reference(payment):
        value = payment.payer_reference.rstrip(" ")
        return value if aligned_identifier(value) else None

    batches = _check_duplicate_keys(batches, company_reference)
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
        indexes = tuple(index for index, (family, _) in enumerate(tagged) if family in ("tax", "tax_acbr"))
        taxes = tuple(tagged[index][1] for index in indexes)
        for field in ("our_number", "payer_reference"):
            taxes = _check_duplicate_keys(taxes, lambda payment: getattr(payment, field).lstrip(" ") or None)
        updated = list(tagged)
        for index, batch in zip(indexes, taxes):
            updated[index] = (tagged[index][0], batch)
        tagged = tuple(updated)
    return tuple(batch for _, batch in tagged)


def parse_sicoob_return(content: bytes, *, production: bool = False,
                        supplier_b_layout: str | None = None) -> SicoobReturn:
    """Lê retorno Sicoob 087; selecione supplier_b_layout para interpretar o B convencional."""
    _validate_supplier_b_layout(supplier_b_layout)
    sequence, generated_on, tagged = _read_sicoob_return(
        content, production, partial(_batch, supplier_b_layout=supplier_b_layout),
        "Esperado ao menos um lote financeiro Sicoob.",
        valid_company_name=identifiable_text,
    )
    return SicoobReturn("087", sequence, generated_on, _post_process(tagged, production),
                        tuple("payroll" if family == "account" and batch.service == "30" else family
                              for family, batch in tagged), raw_header=_raw_file_header(content))
