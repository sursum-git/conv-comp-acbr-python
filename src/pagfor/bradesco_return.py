"""Retorno financeiro Multipag Bradesco com diferentes modalidades por lote."""

from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial
from operator import attrgetter

from ._account_return import unique_account_identities
from ._bradesco_collection_return import read_collection_batch
from ._cnab240_return import _check_bank_numbers, _check_duplicate_keys, _raw_file_header, _replace_tagged_family as _replace_family
from .bradesco_account_return import BradescoAccountReturnBatch, _batch as _account_batch, _read_multipag_return
from .bradesco_boleto_return import BradescoBoletoReturnBatch, _batch as _boleto_batch
from .bradesco_concession_return import BradescoConcessionReturnBatch, _payment as _concession_payment
from .bradesco_payroll_return import _payroll_batch
from .bradesco_tax_return import BradescoTaxReturnBatch, _FORMS, _guide_identity, _payment as _tax_payment


@dataclass(frozen=True, slots=True)
class BradescoReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    pix_marker: str
    batches: tuple[BradescoAccountReturnBatch | BradescoBoletoReturnBatch |
                   BradescoConcessionReturnBatch | BradescoTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


_CONCESSION = partial(read_collection_batch, principal="O", forms=("11",), payment_reader=_concession_payment,
                      batch_type=BradescoConcessionReturnBatch)
_TAX = partial(read_collection_batch, principal="N", forms=_FORMS, payment_reader=_tax_payment,
               batch_type=BradescoTaxReturnBatch, layout_versions={"21": "040"},
               debit_indicators={"21": "  ", "25": "01", "26": "01", "27": "01"})


def _batch(number, rows, confirmed, *, file_header, generated_on, require_identification=False):
    head = rows[0]
    if head[7:16] == "1I03  022":
        raise ValueError("Captura DDA Bradesco exige parse_bradesco_dda_return.")
    if head[7:9] != "1C":
        raise ValueError(f"Lote {number}: retorno financeiro Bradesco não suportado.")
    service, form, version = head[9:11], head[11:13], head[13:16]
    if service == "20" and form in ("01", "02", "03", "05", "10", "20", "41", "43", "45") and version == "045":
        family, parser = "account", partial(_account_batch, require_identification=require_identification)
    elif service == "30" and form == "01" and version == "045":
        if file_header[171:174] != "   ":
            raise ValueError("Esperado retorno de folha Bradesco sem marcador Pix.")
        family, parser = "payroll", _payroll_batch
    elif service == "20" and form in ("30", "31", "47") and version == "040":
        family, parser = "boleto", _boleto_batch
    elif service == "22" and form == "11":
        family, parser = "concession", _CONCESSION
    elif service == "22" and form in _FORMS:
        family, parser = "tax", _TAX
    else:
        raise ValueError(f"Lote {number}: retorno financeiro Bradesco não suportado.")
    return family, parser(number, rows, confirmed, file_header=file_header, generated_on=generated_on)


def _post_process(tagged):
    # Comprovante duplicado em qualquer modalidade não é suficiente para baixa.
    batches = tuple(batch for _, batch in tagged)
    for field in ("code", "protocol"):
        batches = _check_duplicate_keys(batches, lambda payment: (
            getattr(payment.authentication, field).lstrip(" ") or None if payment.authentication else None))
    tagged = tuple((tag, batch) for (tag, _), batch in zip(tagged, batches))
    tagged = _replace_family(tagged, "account", _check_bank_numbers)
    normalize = lambda value: value.lstrip(" ")
    tagged = _replace_family(tagged, "boleto", lambda items: _check_duplicate_keys(
        unique_account_identities(items, normalize=normalize), attrgetter("barcode")))
    tagged = _replace_family(tagged, "concession", lambda items: _check_duplicate_keys(
        unique_account_identities(items, normalize=normalize), attrgetter("barcode")))
    tagged = _replace_family(tagged, "tax", lambda items: _check_duplicate_keys(
        unique_account_identities(items, normalize=normalize), _guide_identity))
    if any((family == "account" and batch.form == "45") or (family == "boleto" and batch.form == "47")
           for family, batch in tagged):
        tagged = tuple((family, replace(batch, payments=tuple(replace(payment, is_settled=False)
                                                              for payment in batch.payments)))
                       for family, batch in tagged)
    return tuple(batch for _, batch in tagged)


def parse_bradesco_return(content: bytes, *, production: bool = False,
                          require_identification: bool = False) -> BradescoReturn:
    """Lê lotes Multipag; opcionalmente exige segmento B para baixa em conta."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    version, sequence, generated_on, marker, confirmed, tagged = _read_multipag_return(
        content, production, partial(_batch, require_identification=require_identification),
        "Esperado ao menos um lote financeiro Bradesco.",
    )
    batches = _post_process(tagged) if confirmed else tuple(batch for _, batch in tagged)
    return BradescoReturn(version, sequence, generated_on, marker, batches, tuple(family for family, _ in tagged),
                          raw_header=_raw_file_header(content))
