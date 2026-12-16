"""Complemento W1 de FGTS para remessas CNAB 240."""

from collections.abc import Iterable
from dataclasses import dataclass

from ._cnab240 import _InvalidField, _cents, _digits, _identifier, _record
from ._cnab240_return import _occurrences
from ._collection_barcode import _payment_value_matches
from .models import FGTSPayment


_FGTS_AGREEMENT_BY_REVENUE = {
    "0418": "0181", "0604": "0181",
    "0327": "0182", "0337": "0182", "0345": "0182",
}


def _fgts_collection_barcode(guide: FGTSPayment, agreement: str) -> str:
    _cents(guide.payment_amount, "payment_amount")
    barcode = _digits(guide.barcode, 44, "barcode", exact=True)
    if not barcode.startswith("85") or barcode[15:19] != agreement:
        raise _InvalidField("barcode", f"Informe o código FGTS de arrecadação 5 do convênio Caixa {agreement}.")
    if not _payment_value_matches(barcode, guide.payment_amount, exceptional_mod11_digit=0):
        raise _InvalidField("barcode", "Informe código de barras FGTS com DAC e valor compatíveis com a guia.")
    return barcode


@dataclass(frozen=True, slots=True)
class FGTSW1ReturnComplement:
    """Dados confirmados do complemento W1/FGTS de um retorno CNAB 240."""

    sequence: int
    tax_identifier: str
    revenue_code: str
    contributor_type: str
    contributor_id: str
    fgts_identifier: str
    seal_number: str
    seal_digit: str
    occurrences: tuple[str, ...]


def _read_fgts_w1_return(row: str) -> FGTSW1ReturnComplement | None:
    """Lê W19/01 sem atribuir semântica a outros complementos W."""
    if row[13] != "W" or row[14:16] != "19" or row[176:178] != "01":
        return None
    return FGTSW1ReturnComplement(
        int(row[8:13]), row[176:178], row[178:184].rstrip(" "), row[184:186],
        row[186:200].rstrip(" "), row[200:216].rstrip(" "), row[216:225].rstrip(" "),
        row[225:227].rstrip(" "), _occurrences(row),
    )


def _read_fgts_w1_complements(rows: Iterable[str]) -> tuple[FGTSW1ReturnComplement, ...]:
    """Projeta W1/FGTS válidos sem remover a evidência bruta do retorno."""
    complements = []
    for row in rows:
        try:
            complement = _read_fgts_w1_return(row)
        except ValueError:
            continue
        if complement is not None:
            complements.append(complement)
    return tuple(complements)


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
