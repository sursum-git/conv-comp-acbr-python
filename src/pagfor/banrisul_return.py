"""Retorno financeiro BanriPag com modalidades em lotes distintos."""

from dataclasses import dataclass, field
from datetime import date
from operator import attrgetter
from functools import partial

from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _BANRISUL_EXTRA, _batch as _acbr_tax_batch
from ._cnab240_return import _check_bank_numbers, _check_duplicate_keys, _check_duplicate_multikeys, _raw_file_header, _replace_tagged_family
from .banrisul_account_return import BanrisulAccountReturnBatch, _batch as _account_batch, _read_banripag_return
from .banrisul_boleto_return import BanrisulBoletoReturnBatch, _batch as _boleto_batch
from .banrisul_concession_return import BanrisulConcessionReturnBatch, _batch as _concession_batch
from .banrisul_tax_return import BanrisulTaxReturnBatch, _batch as _tax_batch


@dataclass(frozen=True, slots=True)
class BanrisulReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    bank_message: str
    header_occurrences: tuple[str, ...]
    batches: tuple[BanrisulAccountReturnBatch | BanrisulBoletoReturnBatch |
                   BanrisulConcessionReturnBatch | BanrisulTaxReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _batch(number, rows, confirmed, *, origin, generated):
    head = rows[0]
    service, form, version = head[9:11], head[11:13], head[13:16]
    if head[7:9] != "1C":
        raise ValueError(f"Lote {number}: esperado retorno financeiro BanriPag; DDA usa leitor próprio.")
    if version == "107" and ((service == "20" and form in ("01", "03", "05", "10", "41", "43", "45"))
                             or (service == "23" and form in ("03", "45"))):
        family, reader = "account", _account_batch
    elif service == "30" and form == "01" and version == "107":
        family, reader = "payroll", partial(_account_batch, payroll=True)
    elif service == "20" and form in ("30", "31", "47") and version == "107":
        family, reader = "boleto", _boleto_batch
    elif service == "22" and form == "11" and version == "107":
        family, reader = "concession", _concession_batch
    elif service == "22" and ((form in ("16", "17", "18") and version == "012")
                               or (form == "21" and version == "107")):
        family, reader = "tax", _tax_batch
    elif service == "22" and form in _BANRISUL_EXTRA.forms and version == _BANRISUL_EXTRA.batch_version:
        return "tax_acbr", _acbr_tax_batch(number, rows, False, profile=_BANRISUL_EXTRA)
    else:
        raise ValueError(f"Lote {number}: modalidade de retorno BanriPag não suportada.")
    return family, reader(number, rows, confirmed, origin=origin, generated=generated)


def _authentication_keys(payment, field):
    authentication = getattr(payment, "authentication", None)
    if authentication:
        if field == "tracking":
            yield authentication.tracking_index.lstrip(" ")
        else:
            yield authentication.authentication_1, authentication.authentication_2
    for complement in getattr(payment, "complements", ()):
        if complement.segment == "Z":
            if field == "tracking":
                yield complement.raw_fields[:40].strip(" ") or None
            else:
                first, second = complement.raw_fields[41:59], complement.raw_fields[64:79]
                yield (first, second) if (first + second).strip(" ") else None


def _post_process(tagged):
    batches = tuple(batch for _, batch in tagged)
    for field in ("tracking", "authentication"):
        batches = _check_duplicate_multikeys(batches, lambda payment: _authentication_keys(payment, field))
    tagged = tuple((tag, batch) for (tag, _), batch in zip(tagged, batches))
    tagged = _replace_tagged_family(tagged, "account", _check_bank_numbers)
    tagged = _replace_tagged_family(tagged, "boleto", lambda items: _check_duplicate_keys(
        _check_duplicate_keys(_check_duplicate_keys(items, attrgetter("barcode")),
                              lambda p: p.our_number.lstrip(" ")),
        lambda p: p.payer_reference.lstrip(" ")))
    return tuple(batch for _, batch in tagged)


def parse_banrisul_return(content: bytes, *, production: bool = False, payment_file: bool = False) -> BanrisulReturn:
    """Lê lotes financeiros; informe ambos os sinais para habilitar baixas elegíveis."""
    version, sequence, generated, message, codes, confirmed, tagged = _read_banripag_return(
        content, production, payment_file, _batch,
    )
    batches = _post_process(tagged) if confirmed else tuple(batch for _, batch in tagged)
    return BanrisulReturn(version, sequence, generated, message, codes, batches,
                          tuple(family for family, _ in tagged), raw_header=_raw_file_header(content))
