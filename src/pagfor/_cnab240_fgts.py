"""Complemento W1 de FGTS para remessas CNAB 240."""

from ._cnab240 import _InvalidField, _digits, _identifier, _record
from .models import FGTSPayment


def _fgts_w1_segment(
    guide: FGTSPayment, sequence: int, bank: str, *, serialized_revenue: str | None = None,
    cnpj_kind: str = "01", occurrences: str = " " * 10,
) -> str:
    """Serializa o segmento W1 de uma guia FGTS de arrecadação."""
    revenue = (_digits(guide.revenue_code, 4, "revenue_code") + "  " if serialized_revenue is None
               else _digits(serialized_revenue, 6, "serialized_revenue", exact=True))
    cnpj_kind = _digits(cnpj_kind, 2, "cnpj_kind", exact=True)
    if occurrences not in (" " * 10, "0" * 10):
        raise _InvalidField("occurrences", "Informe ocorrências W1 em branco ou zeradas.")
    if guide.contributor_type == "CNPJ":
        contributor_kind, contributor_width = cnpj_kind, 14
    elif guide.contributor_type == "CEI":
        contributor_kind, contributor_width = "04", 12
    else:
        raise _InvalidField("contributor_type", "Informe CNPJ ou CEI para o FGTS.")
    contributor_id = _digits(
        guide.contributor_id, contributor_width, "contributor_id", exact=True,
    ).zfill(14)
    return _record(
        bank, "00013", f"{sequence:05d}", "W19", " " * 160, "01",
        revenue, contributor_kind, contributor_id,
        _identifier(guide.fgts_identifier, 16, "fgts_identifier"),
        _identifier(guide.seal_number, 9, "seal_number"),
        _identifier(guide.seal_digit, 2, "seal_digit"), " " * 3, occurrences,
    )
