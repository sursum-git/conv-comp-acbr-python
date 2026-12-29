"""Retornos Cresol 087 com diferentes modalidades para conferência."""

from dataclasses import dataclass
from datetime import date

from ._acbr_account_return import AcbrAccountReturnBatch, _CRESOL as _ACCOUNT
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _CRESOL as _BOLETO
from ._acbr_concession_return import AcbrConcessionReturnBatch, _CRESOL as _CONCESSION
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _CRESOL as _TAX
from ._acbr_mixed_return import _duplicate_references, _mixed_batch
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
    return _mixed_batch(number, rows, "Cresol", _ACCOUNT, _BOLETO, _CONCESSION, _TAX)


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
        _duplicate_references(batches, CresolDuplicateReference), _occurrences(header), _occurrences(trailer), header, trailer,
    )
