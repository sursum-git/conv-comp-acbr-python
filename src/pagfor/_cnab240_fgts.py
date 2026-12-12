"""Complemento W1 de FGTS para remessas CNAB 240."""

from ._cnab240 import _InvalidField, _digits, _identifier, _record
from .models import FGTSPayment


def _fgts_w1_segment(guide: FGTSPayment, sequence: int, bank: str) -> str:
    """Serializa o segmento W1 de uma guia FGTS de arrecadação."""
    if guide.contributor_type == "CNPJ":
        contributor_kind, contributor_width = "01", 14
    elif guide.contributor_type == "CEI":
        contributor_kind, contributor_width = "04", 12
    else:
        raise _InvalidField("contributor_type", "Informe CNPJ ou CEI para o FGTS.")
    contributor_id = _digits(
        guide.contributor_id, contributor_width, "contributor_id", exact=True,
    ).zfill(14)
    return _record(
        bank, "00013", f"{sequence:05d}", "W19", " " * 160, "01",
        _digits(guide.revenue_code, 4, "revenue_code") + "  ", contributor_kind, contributor_id,
        _identifier(guide.fgts_identifier, 16, "fgts_identifier"),
        _identifier(guide.seal_number, 9, "seal_number"),
        _identifier(guide.seal_digit, 2, "seal_digit"), " " * 13,
    )
