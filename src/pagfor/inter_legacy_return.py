"""Retorno Inter legado 103/000 com modalidades em lotes separados."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ._acbr_account_return import AcbrAccountReturnBatch, _INTER_LEGACY as _ACCOUNT_PROFILE, _batch as _account_batch
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _INTER_LEGACY as _BOLETO_PROFILE, _batch as _boleto_batch
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _INTER as _TAX_PROFILE, _batch as _tax_batch
from ._acbr_legacy_concession_return import AcbrLegacyConcessionBatch, _batch as _concession_batch
from ._cnab240_return import _occurrences, _positive_digits, _read_date, _read_lots, _read_rows


@dataclass(frozen=True, slots=True)
class InterLegacyReturn:
    """Retorno legado para conferência: nenhum lançamento gera baixa automática."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrLegacyConcessionBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    batch_total_matches: tuple[bool | None, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str


def _batch(number: int, rows: list[str], _processing: bool):
    header = rows[0]
    service, form, version = header[9:11], header[11:13], header[13:16]
    if header[7:9] != "1C" or version != "000":
        raise ValueError(f"Lote {number}: esperado lote financeiro Inter legado 000.")
    if service == "20" and form in _ACCOUNT_PROFILE.forms:
        return "account", _account_batch(number, rows, False, profile=_ACCOUNT_PROFILE)
    if service == "20" and _BOLETO_PROFILE.batch_version(form) == version:
        return "boleto", _boleto_batch(number, rows, False, profile=_BOLETO_PROFILE)
    if service == "20" and form == "11":
        return "concession", _concession_batch(number, rows, False, name="Inter legado",
                                                service="20", version="000")
    if service == "22" and form in _TAX_PROFILE.forms:
        return "tax", _tax_batch(number, rows, False, profile=_TAX_PROFILE)
    raise ValueError(f"Lote {number}: modalidade de retorno Inter legado não suportada.")


def _total_matches(family: str, batch) -> bool | None:
    """Compara o trailer aos valores recebidos, sem concluir liquidação."""
    amounts = tuple(
        payment.scheduled_amount if family == "account" else payment.payment_amount
        for payment in batch.payments
    )
    if batch.total_amount is None or any(amount is None for amount in amounts):
        return None
    return batch.total_amount == sum(amounts, Decimal(0))


def parse_inter_legacy_return(content: bytes) -> InterLegacyReturn:
    """Lê lotes 077/103/000 de conta, boleto, arrecadação e tributos para conferência."""
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, b"077", "Inter legado")
    if len(rows) < 2:
        raise ValueError("Esperado retorno Inter legado com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    if (header[:8] != "07700000" or trailer[:8] != "07799999" or header[142] != "2"
            or header[163:166] != "103" or not _positive_digits(header[157:163])):
        raise ValueError("Esperado retorno Inter legado versão 103 com sequência válida.")
    tagged = _read_lots(rows, _batch, False, "Esperado ao menos um lote financeiro Inter legado.")
    return InterLegacyReturn(
        "103", int(header[157:163]), _read_date(header[143:151]),
        tuple(batch for _, batch in tagged), tuple(family for family, _ in tagged),
        tuple(_total_matches(family, batch) for family, batch in tagged),
        _occurrences(header), _occurrences(trailer), header, trailer,
    )
