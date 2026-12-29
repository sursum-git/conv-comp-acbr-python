"""Retornos financeiros Safra 103 com diferentes modalidades para conferência."""

from dataclasses import dataclass
from datetime import date

from ._acbr_account_return import AcbrAccountReturnBatch, _SAFRA as _ACCOUNT
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _SAFRA as _BOLETO
from ._acbr_concession_return import AcbrConcessionReturnBatch, _SAFRA as _CONCESSION
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _SAFRA as _TAX
from ._acbr_mixed_return import _duplicate_references, _mixed_batch
from ._cnab240_return import _legacy_batch_total_matches, _occurrences, _positive_digits, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class SafraDuplicateReference:
    """Referência repetida e locais de lote e sequência física."""

    field: str
    value: str
    locations: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class SafraReturn:
    """Arquivo Safra para conferência, sem confirmação de pagamento."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrConcessionReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    batch_total_matches: tuple[bool | None, ...]
    duplicate_references: tuple[SafraDuplicateReference, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str


def _batch(number: int, rows: list[str], _processing: bool):
    return _mixed_batch(number, rows, "Safra", _ACCOUNT, _BOLETO, _CONCESSION, _TAX)


def parse_safra_return(content: bytes) -> SafraReturn:
    """Lê conta, boleto, arrecadação e tributos Safra 103 para conferência."""
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, b"422", "Safra")
    if len(rows) < 2:
        raise ValueError("Esperado retorno Safra com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    if (header[:8] != "42200000" or trailer[:8] != "42299999" or header[142] != "2"
            or header[163:166] != "103" or not _positive_digits(header[157:163])):
        raise ValueError("Esperado retorno Safra versão 103 com sequência válida.")
    tagged = _read_lots(rows, _batch, False, "Esperado ao menos um lote financeiro Safra.")
    batches = tuple(batch for _, batch in tagged)
    return SafraReturn(
        "103", int(header[157:163]), _read_date(header[143:151]), batches,
        tuple(family for family, _ in tagged),
        tuple(_legacy_batch_total_matches(family, batch) for family, batch in tagged),
        _duplicate_references(batches, SafraDuplicateReference), _occurrences(header), _occurrences(trailer), header, trailer,
    )
