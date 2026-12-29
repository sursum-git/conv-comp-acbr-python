"""Leitura estrutural opt-in de retorno HSBC legado segundo o leitor-base ACBr."""

from dataclasses import dataclass

from ._acbr_account_return import AcbrAccountReturn, _Profile, _parse
from ._cnab240_return import _read_rows


_PROFILE = _Profile("269", "HSBC legado", "020", ("01", "03"), "020")


@dataclass(frozen=True, slots=True)
class HsbcAccountReturn:
    """Interpretação ACBr e registros originais para conferência independente."""

    acbr: AcbrAccountReturn
    raw_records: tuple[bytes, ...]


def parse_hsbc_account_return(content: bytes, *, layout: str) -> HsbcAccountReturn:
    """Lê A/B/C/D/5/Z no perfil estrutural ACBr, sem confirmar pagamentos."""
    if layout != "acbr_compatibility":
        raise ValueError("Informe layout='acbr_compatibility' para a leitura estrutural HSBC.")
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    raw = content[:-1] if content.endswith(b"\x1a") else content
    if b"\x1a" in raw:
        raise ValueError("Ctrl-Z só pode aparecer como último byte do retorno HSBC.")
    parsed = _parse(raw, _PROFILE)
    records = tuple(row.encode("latin-1") for row in _read_rows(raw, b"269", "HSBC legado"))
    return HsbcAccountReturn(parsed, records)
