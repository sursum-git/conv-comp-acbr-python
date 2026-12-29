"""Leitura G/H de captura Sicredi no perfil estrutural do ACBr."""

from dataclasses import dataclass
from datetime import date

from ._dda_shared import dda_g_fields, dda_h_fields, read_acbr_dda
from .bb_captured_titles import BbCapturedH, BbCapturedParty, BbCapturedTitle


@dataclass(frozen=True, slots=True)
class SicrediDdaParty(BbCapturedParty):
    """Identificação preservada do cedente ou avalista."""


@dataclass(frozen=True, slots=True)
class SicrediDdaH(BbCapturedH):
    """Complemento H opcional, com dados e datas da captura."""


@dataclass(frozen=True, slots=True)
class SicrediDdaTitle(BbCapturedTitle):
    """Título capturado; os registros originais permanecem em raw_segments."""


@dataclass(frozen=True, slots=True)
class SicrediDdaBatch:
    number: int
    form: str
    version: str
    titles: tuple[SicrediDdaTitle, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class SicrediDdaReturn:
    file_version: str
    file_sequence: int
    generated_on_raw: str
    generated_on: date | None
    batches: tuple[SicrediDdaBatch, ...]
    raw_header: str
    raw_trailer: str


def _read_iso_date(value: str) -> date | None:
    """O leitor Sicredi do ACBr usa tcDatISO (ano, mês, dia)."""
    if value.isascii() and value.isdigit() and len(value) == 8:
        try:
            return date(int(value[:4]), int(value[4:6]), int(value[6:]))
        except ValueError:
            pass
    return None


def _title(group: list[str]) -> SicrediDdaTitle:
    g = group[0]
    h = next((row for row in group[1:] if row[13] == "H"), None)
    return SicrediDdaTitle(
        **dda_g_fields(g, SicrediDdaParty, variable_currency_scale=False, parse_date=_read_iso_date),
        h=SicrediDdaH(**dda_h_fields(h, SicrediDdaParty, parse_date=_read_iso_date)) if h else None,
        raw_segments=tuple(group),
    )


def parse_sicredi_dda_return(content: bytes) -> SicrediDdaReturn:
    """Lê títulos G/H no perfil do ACBr, sem autorizar pagamento ou baixa.

    As versões são preservadas, mas o envelope real de DDA Sicredi ainda precisa
    ser confirmado com o convênio. Segmentos Y são mantidos em raw_segments.
    """
    return SicrediDdaReturn(*read_acbr_dda(content, bank=b"748", name="Sicredi",
                                          title_factory=_title, batch_factory=SicrediDdaBatch))
