"""Retornos financeiros CECRED/Ailos 088 com diferentes modalidades."""

from dataclasses import dataclass, replace
from datetime import date

from ._acbr_account_return import AcbrAccountReturnBatch, _CECRED as _ACCOUNT
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _CECRED as _BOLETO
from ._acbr_concession_return import AcbrConcessionReturnBatch, _CECRED as _CONCESSION
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _CECRED as _TAX
from ._acbr_mixed_return import _duplicate_references, _mixed_batch
from ._cnab240_return import _legacy_batch_total_matches, _occurrences, _positive_digits, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class CecredDuplicateReference:
    """Referência repetida e locais de lote e sequência física."""

    field: str
    value: str
    locations: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class CecredReturn:
    """Arquivo CECRED/Ailos para conferência, sem confirmação de pagamento."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrConcessionReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    batch_total_matches: tuple[bool | None, ...]
    duplicate_references: tuple[CecredDuplicateReference, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str


def parse_cecred_return(content: bytes, *, b_layout: str = "conventional") -> CecredReturn:
    """Lê conta, boleto, arrecadação e tributos CECRED 088 para conferência."""
    if b_layout not in ("conventional", "acbr_information"):
        raise ValueError("Informe b_layout como conventional ou acbr_information.")
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, b"085", "CECRED/Ailos")
    if len(rows) < 2:
        raise ValueError("Esperado retorno CECRED/Ailos com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    if (header[:8] != "08500000" or trailer[:8] != "08599999" or header[142] != "2"
            or header[163:166] != "088" or not _positive_digits(header[157:163])):
        raise ValueError("Esperado retorno CECRED/Ailos versão 088 com sequência válida.")
    account = replace(_ACCOUNT, b_information_layout=b_layout == "acbr_information")

    def batch(number, batch_rows, _processing):
        return _mixed_batch(number, batch_rows, "CECRED/Ailos", account, _BOLETO, _CONCESSION, _TAX)

    tagged = _read_lots(rows, batch, False, "Esperado ao menos um lote financeiro CECRED/Ailos.")
    batches = tuple(batch for _, batch in tagged)
    return CecredReturn(
        "088", int(header[157:163]), _read_date(header[143:151]), batches,
        tuple(family for family, _ in tagged),
        tuple(_legacy_batch_total_matches(family, batch) for family, batch in tagged),
        _duplicate_references(batches, CecredDuplicateReference), _occurrences(header), _occurrences(trailer), header, trailer,
    )
