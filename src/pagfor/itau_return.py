"""Leitor de retornos SISPAG com modalidades financeiras em lotes separados."""

from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial
from operator import attrgetter

from ._cnab240_return import _check_duplicate_keys, _raw_file_header, _replace_tagged_family as _replace_family
from .itau_account_return import ItauAccountReturnBatch, _parse_batch as _account_batch, _read_itau_file
from .itau_boleto_tax_return import ItauPaymentReturnBatch, _parse_batch as _payment_batch
from .itau_concession_return import ItauConcessionReturnBatch, _batch as _concession_batch
from .itau_payroll_return import ItauPayrollReturnBatch, _parse_batch as _payroll_batch


@dataclass(frozen=True, slots=True)
class ItauReturn:
    """Retorno financeiro SISPAG; batch_types identifica cada lote em ordem física."""

    file_version: str
    generated_on: date | None
    batches: tuple[ItauAccountReturnBatch | ItauPayrollReturnBatch | ItauPaymentReturnBatch |
                   ItauConcessionReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _batch(number, rows, confirmed, *, generated_on, file_header, file_trailer, require_identification=False, acbr_w_compatibility=False):
    head = rows[0]
    if head[7:9] == "1I":
        raise ValueError("Captura DDA Itaú exige parse_itau_dda_return.")
    if head[7:9] != "1C":
        raise ValueError(f"Lote {number}: retorno financeiro Itaú não suportado.")
    service, form, version = head[9:11], head[11:13], head[13:16]
    if service == "20" and form in ("01", "02", "03", "05", "06", "07", "10", "11", "32", "41", "43", "45") and version == "040":
        family, batch = "account", _account_batch(number, rows, confirmed, generated_on=generated_on,
                                                   require_identification=require_identification)
    elif service == "30" and form in ("01", "60") and version == "040":
        family = "payroll"
        batch = _payroll_batch(number, rows, confirmed, generated_on=generated_on,
                               file_header=file_header, file_trailer=file_trailer)
    elif service == "20" and form in ("30", "31", "47") and version == "030":
        family, batch = "boleto", _payment_batch(number, rows, confirmed, generated_on=generated_on, tax=False,
                                                 require_identification=require_identification)
    elif service == "22" and form in ("16", "17", "18", "21", "22", "25", "26", "27", "35") and version == "030":
        family, batch = "tax", _payment_batch(number, rows, confirmed, generated_on=generated_on, tax=True,
                                               acbr_w_compatibility=acbr_w_compatibility)
    elif (service, form) in (("20", "13"), ("98", "13"), ("22", "19"), ("22", "91")) and version == "030":
        family, batch = "concession", _concession_batch(number, rows, confirmed, generated_on=generated_on,
                                                        acbr_w_compatibility=acbr_w_compatibility)
    else:
        raise ValueError(f"Lote {number}: retorno financeiro Itaú não suportado.")
    return family, batch


def _post_process(tagged):
    batches = tuple(batch for _, batch in tagged)
    batches = _check_duplicate_keys(batches, lambda payment: (
        payment.authentication.code.lstrip(" ") or None if payment.authentication else None))
    tagged = tuple((tag, batch) for (tag, _), batch in zip(tagged, batches))
    for family in ("account", "boleto", "concession", "tax"):
        tagged = _replace_family(tagged, family, lambda items: _check_duplicate_keys(
            items, lambda payment: payment.our_number.lstrip(" ") or None))
    tagged = _replace_family(tagged, "boleto", lambda items: _check_duplicate_keys(items, attrgetter("barcode")))
    tagged = _replace_family(tagged, "concession", lambda items: _check_duplicate_keys(items, attrgetter("barcode")))
    if any((family == "boleto" and batch.form == "47") or (family == "account" and batch.form == "45")
           for family, batch in tagged):
        tagged = tuple((family, replace(batch, payments=tuple(replace(payment, is_settled=False)
                                                              for payment in batch.payments)))
                       for family, batch in tagged)
    return tuple(batch for _, batch in tagged)


def parse_itau_return(content: bytes, *, production: bool = False, require_identification: bool = False,
                      acbr_w_compatibility: bool = False) -> ItauReturn:
    """Lê retornos SISPAG; opcionalmente exige identificação nos retornos de conta e boleto."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    if not isinstance(acbr_w_compatibility, bool):
        raise TypeError("Informe acbr_w_compatibility como booleano.")
    if isinstance(content, bytes) and content[:8] == b"34100000" and content[14:17] == b"084":
        raise ValueError("Captura DDA Itaú exige parse_itau_dda_return.")
    version, generated_on, tagged = _read_itau_file(
        content, production, partial(_batch, require_identification=require_identification, acbr_w_compatibility=acbr_w_compatibility),
        "retorno financeiro", file_controls=True)
    batches = _post_process(tagged) if production and version == "080" else tuple(batch for _, batch in tagged)
    return ItauReturn(version, generated_on, batches, tuple(family for family, _ in tagged),
                      raw_header=_raw_file_header(content))
