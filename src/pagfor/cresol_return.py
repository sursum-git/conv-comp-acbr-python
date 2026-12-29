"""Retornos Cresol 087 com diferentes modalidades para conferência."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from ._acbr_account_return import AcbrAccountReturnBatch, _CRESOL as _ACCOUNT, _batch as _account_batch
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _CRESOL as _BOLETO, _batch as _boleto_batch
from ._acbr_concession_return import AcbrConcessionReturnBatch, _CRESOL as _CONCESSION, _batch as _concession_batch
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _CRESOL as _TAX, _batch as _tax_batch
from ._cnab240_return import _legacy_batch_total_matches, _occurrences, _positive_digits, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class CresolDuplicateReference:
    """Referência repetida, com posições de lote e sequências físicas dos pagamentos."""

    field: str
    value: str
    locations: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class CresolReturn:
    """Arquivo Cresol para conferência, sem confirmação de pagamento."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrConcessionReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    batch_total_matches: tuple[bool | None, ...]
    duplicate_references: tuple[CresolDuplicateReference, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str


def _batch(number: int, rows: list[str], _processing: bool):
    header = rows[0]
    service, form, version = header[9:11], header[11:13], header[13:16]
    if header[7:9] != "1C":
        raise ValueError(f"Lote {number}: esperado lote financeiro Cresol.")
    if service == "20" and form in _ACCOUNT.forms and version == _ACCOUNT.batch_version:
        return "account", _account_batch(number, rows, False, profile=_ACCOUNT)
    if service == "20" and _BOLETO.batch_version(form) == version:
        return "boleto", _boleto_batch(number, rows, False, profile=_BOLETO)
    if (service, form, version) == (_CONCESSION.service, _CONCESSION.form, _CONCESSION.batch_version):
        return "concession", _concession_batch(number, rows, False, profile=_CONCESSION)
    if service == "22" and form in _TAX.forms and version == _TAX.batch_version:
        return "tax", _tax_batch(number, rows, False, profile=_TAX)
    raise ValueError(f"Lote {number}: modalidade de retorno Cresol não suportada.")


def _duplicates(batches):
    references = defaultdict(list)
    for batch_number, batch in enumerate(batches, 1):
        for payment in batch.payments:
            for field in ("payer_reference", "our_number"):
                value = getattr(payment, field).strip()
                if value and value.strip("0"):
                    references[(field, value)].append((batch_number, payment.sequence))
    return tuple(CresolDuplicateReference(field, value, tuple(locations))
                 for (field, value), locations in references.items() if len(locations) > 1)


def parse_cresol_return(content: bytes) -> CresolReturn:
    """Lê conta, boleto, arrecadação e tributos Cresol 087 para conferência."""
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, b"133", "Cresol")
    if len(rows) < 2:
        raise ValueError("Esperado retorno Cresol com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    if (header[:8] != "13300000" or trailer[:8] != "13399999" or header[142] != "2"
            or header[163:166] != "087" or not _positive_digits(header[157:163])):
        raise ValueError("Esperado retorno Cresol versão 087 com sequência válida.")
    tagged = _read_lots(rows, _batch, False, "Esperado ao menos um lote financeiro Cresol.")
    batches = tuple(batch for _, batch in tagged)
    return CresolReturn(
        "087", int(header[157:163]), _read_date(header[143:151]), batches,
        tuple(family for family, _ in tagged),
        tuple(_legacy_batch_total_matches(family, batch) for family, batch in tagged),
        _duplicates(batches), _occurrences(header), _occurrences(trailer), header, trailer,
    )
