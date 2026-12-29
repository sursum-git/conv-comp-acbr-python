"""Leitura G/H de captura Sicoob no perfil estrutural herdado do ACBr."""

from dataclasses import dataclass
from datetime import date

from ._dda_shared import dda_g_fields, dda_h_fields, read_acbr_dda
from .bb_captured_titles import BbCapturedH, BbCapturedParty, BbCapturedTitle


@dataclass(frozen=True, slots=True)
class SicoobDdaParty(BbCapturedParty):
    """Identificação preservada do cedente ou avalista."""


@dataclass(frozen=True, slots=True)
class SicoobDdaH(BbCapturedH):
    """Complemento H opcional do título capturado."""


@dataclass(frozen=True, slots=True)
class SicoobDdaTitle(BbCapturedTitle):
    """Título capturado e registros físicos originais em raw_segments."""


@dataclass(frozen=True, slots=True)
class SicoobDdaBatch:
    number: int
    form: str
    version: str
    titles: tuple[SicoobDdaTitle, ...]
    raw_header: str
    raw_trailer: str


@dataclass(frozen=True, slots=True)
class SicoobDdaReturn:
    file_version: str
    file_sequence: int
    generated_on_raw: str
    generated_on: date | None
    batches: tuple[SicoobDdaBatch, ...]
    raw_header: str
    raw_trailer: str


def _title(group: list[str]) -> SicoobDdaTitle:
    g = group[0]
    h = next((row for row in group[1:] if row[13] == "H"), None)
    return SicoobDdaTitle(
        **dda_g_fields(g, SicoobDdaParty, variable_currency_scale=False),
        h=SicoobDdaH(**dda_h_fields(h, SicoobDdaParty)) if h else None,
        raw_segments=tuple(group),
    )


def parse_sicoob_dda_return(content: bytes) -> SicoobDdaReturn:
    """Lê G/H no perfil estrutural do ACBr sem autorizar pagamentos ou baixas.

    As versões e registros são preservados. O envelope DDA efetivamente usado
    pelo Sicoob deve ser confirmado no convênio; Y é mantido sem interpretação.
    """
    return SicoobDdaReturn(*read_acbr_dda(content, bank=b"756", name="Sicoob",
                                         title_factory=_title, batch_factory=SicoobDdaBatch))
