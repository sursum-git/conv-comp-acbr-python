"""Retornos financeiros mistos Unicred Cooperativa para conferência."""

from dataclasses import dataclass
from datetime import date

from ._acbr_boleto_return import AcbrBoletoReturnBatch, _UNICRED as _BOLETO, _batch as _boleto_batch
from ._acbr_concession_return import AcbrConcessionReturnBatch, _UNICRED as _CONCESSION, _batch as _concession_batch
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _UNICRED as _TAX, _batch as _tax_batch
from ._acbr_mixed_return import _duplicate_references
from ._cnab240_return import _legacy_batch_total_matches, _occurrences, _positive_digits, _read_date, _read_lots, _read_rows
from .unicred_account_return import UnicredAccountReturnBatch, _FORMS as _ACCOUNT_FORMS, _batch as _account_batch


@dataclass(frozen=True, slots=True)
class UnicredDuplicateReference:
    """Referência repetida e posições de lote e sequência física."""

    field: str
    value: str
    locations: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class UnicredReturn:
    """Arquivo Unicred para conferência, sem confirmação de pagamento."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[UnicredAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrConcessionReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    batch_total_matches: tuple[bool | None, ...]
    duplicate_references: tuple[UnicredDuplicateReference, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str


def _batch(number: int, rows: list[str], _processing: bool):
    header = rows[0]
    service, form, version = header[9:11], header[11:13], header[13:16]
    if header[7:9] != "1C":
        raise ValueError(f"Lote {number}: esperado lote financeiro Unicred.")
    if service == "20" and form in _ACCOUNT_FORMS and version == "042":
        return "account", _account_batch(number, rows, False)
    if service == "20" and _BOLETO.batch_version(form) == version:
        return "boleto", _boleto_batch(number, rows, False, profile=_BOLETO)
    if (service, form, version) == (_CONCESSION.service, _CONCESSION.form, _CONCESSION.batch_version):
        return "concession", _concession_batch(number, rows, False, profile=_CONCESSION)
    if service == "22" and form in _TAX.forms and version == _TAX.batch_version:
        return "tax", _tax_batch(number, rows, False, profile=_TAX)
    raise ValueError(f"Lote {number}: modalidade de retorno Unicred não suportada.")


def parse_unicred_return(content: bytes) -> UnicredReturn:
    """Lê conta, boleto, arrecadação e tributos Unicred 103 para conferência."""
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    if isinstance(content, bytes) and b"\x1a" in content:
        raise ValueError("Ctrl-Z é aceito somente no final do retorno Unicred.")
    rows = _read_rows(content, b"136", "Unicred Cooperativa")
    if len(rows) < 2:
        raise ValueError("Esperado retorno Unicred com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    if (header[:8] != "13600000" or trailer[:8] != "13699999" or header[142] != "2"
            or header[163:166] != "103" or not _positive_digits(header[157:163])):
        raise ValueError("Esperado retorno Unicred versão 103 com sequência válida.")
    tagged = _read_lots(rows, _batch, False, "Esperado ao menos um lote financeiro Unicred.")
    batches = tuple(batch for _, batch in tagged)
    return UnicredReturn(
        "103", int(header[157:163]), _read_date(header[143:151]), batches,
        tuple(family for family, _ in tagged),
        tuple(_legacy_batch_total_matches(family, batch) for family, batch in tagged),
        _duplicate_references(batches, UnicredDuplicateReference), _occurrences(header), _occurrences(trailer), header, trailer,
    )
