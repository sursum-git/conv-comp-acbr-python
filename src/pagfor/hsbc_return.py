"""Retorno financeiro misto HSBC legado, somente para conferência."""

from dataclasses import dataclass
from datetime import date

from ._acbr_account_return import AcbrAccountReturnBatch
from ._acbr_boleto_return import AcbrBoletoReturnBatch, _HSBC as _BOLETO
from ._acbr_concession_return import AcbrConcessionReturnBatch, _HSBC as _CONCESSION
from ._acbr_federal_tax_return import AcbrFederalTaxReturnBatch, _HSBC as _TAX
from ._acbr_mixed_return import _mixed_batch
from ._cnab240_return import _occurrences, _positive_digits, _read_date, _read_lots, _read_rows
from .hsbc_account_return import _PROFILE as _ACCOUNT


@dataclass(frozen=True, slots=True)
class HsbcReturn:
    """Retorno estrutural ACBr e registros originais do arquivo HSBC legado."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[AcbrAccountReturnBatch | AcbrBoletoReturnBatch |
                   AcbrConcessionReturnBatch | AcbrFederalTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    header_occurrences: tuple[str, ...]
    trailer_occurrences: tuple[str, ...]
    raw_header: str
    raw_trailer: str
    raw_records: tuple[bytes, ...]


def _batch(number: int, rows: list[str], _processing: bool):
    return _mixed_batch(number, rows, "HSBC legado", _ACCOUNT, _BOLETO, _CONCESSION, _TAX)


def parse_hsbc_return(content: bytes, *, layout: str) -> HsbcReturn:
    """Lê lotes HSBC 020 pelo leitor-base ACBr, sem confirmar pagamentos.

    A opção explícita ``layout="acbr_compatibility"`` habilita esta leitura
    estrutural. Confira os registros originais e homologue o retorno bancário.
    """
    if layout != "acbr_compatibility":
        raise ValueError("Informe layout='acbr_compatibility' para a leitura estrutural HSBC.")
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    raw = content[:-1] if content.endswith(b"\x1a") else content
    if b"\x1a" in raw:
        raise ValueError("Ctrl-Z só pode aparecer como último byte do retorno HSBC.")
    rows = _read_rows(raw, b"269", "HSBC legado")
    if len(rows) < 2:
        raise ValueError("Esperado retorno HSBC versão 020 com cabeçalho e trailer.")
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (header[:8] != "26900000" or trailer[:8] != "26999999" or header[142] != "2"
            or header[163:166] != "020" or not _positive_digits(sequence)):
        raise ValueError("Esperado retorno HSBC versão 020 com sequência válida.")
    tagged = _read_lots(rows, _batch, False, "Esperado ao menos um lote financeiro HSBC.")
    return HsbcReturn(
        "020", int(sequence), _read_date(header[143:151]), tuple(batch for _, batch in tagged),
        tuple(family for family, _ in tagged), _occurrences(header), _occurrences(trailer),
        header, trailer, tuple(row.encode("latin-1") for row in rows),
    )
