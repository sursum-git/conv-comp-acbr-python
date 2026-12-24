"""Envelope, complementos e controles compartilhados dos retornos O e N do Multipag."""

from dataclasses import dataclass, replace
from datetime import date

from ._account_return import ReturnAuthentication, aligned_identifier
from ._cnab240_return import _occurrences, _physical_groups, _positive_digits, _read_amount
from .bradesco_account_return import _read_debit_list, _valid_financial_controls


@dataclass(frozen=True, slots=True)
class MultipagCollectionAuthentication(ReturnAuthentication):
    raw_reserved: str
    obb_reference: str
    obb_description: str
    obb_document: str


def _record_kind(row: str) -> str:
    # O quadro do retorno admite W, B, 5 e Z. A sequência física é comum aos quatro.
    return "complemento" if row[13] in "WB5Z" else row[13]


def _receipt(z: str, auth_type):
    return auth_type(
        int(z[8:13]), z[14:78].rstrip(" "), z[78:103].rstrip(" "), _occurrences(z), z[103:152],
        z[152:192].rstrip(" "), z[192:215].rstrip(" "), z[215:230].rstrip(" "),
    )


def read_complements(complements: list[str], auth_type, *, tax_form: str | None = None):
    tax = tuple(c for c in complements if c[13] == "W")
    single = {c[13]: c for c in complements if c[13] != "W"}
    if len(single) + len(tax) != len(complements):
        raise ValueError("Complemento B, 5 ou Z repetido na arrecadação Multipag.")
    b, five, z = single.get("B"), single.get("5"), single.get("Z")
    auth = _receipt(z, auth_type) if z else None
    return tax, b, _read_debit_list(five, tax_form=tax_form) if five else None, auth


def ordinary_receipt(tax, b, debit, auth) -> bool:
    return (not tax and b is None and debit is None and auth is not None
            and aligned_identifier(auth.code) and aligned_identifier(auth.protocol)
            and auth.raw_reserved == " " * 49 and not (auth.obb_reference or auth.obb_description or auth.obb_document)
            and auth.occurrences in ((), ("00",)))


def read_collection_batch(number: int, rows: list[str], production: bool, *, file_header: str, generated_on: date | None,
                          principal: str, forms: tuple[str, ...], payment_reader, batch_type,
                          layout_versions: dict[str, str] | None = None,
                          debit_indicators: dict[str, str] | None = None):
    head, tail = rows[0], rows[-1]
    form = head[11:13]
    version = head[13:16]
    layout_versions = layout_versions or {}
    debit_indicators = debit_indicators or {}
    expected_version = layout_versions.get(form, "012")
    expected_debit = debit_indicators.get(form)
    if (len(rows) < 3 or head[7:11] != "1C22" or form not in forms or version != expected_version
            or (expected_debit is not None and head[222:224] != expected_debit)
            or tail[7] != "5" or tail[17:23] != f"{len(rows):06d}"):
        profiles = "/".join(f"{item}/{layout_versions.get(item, '012')}" for item in forms)
        raise ValueError(f"Lote {number}: esperado retorno Multipag C/22/{profiles} de arrecadação.")
    head_codes, tail_codes = _occurrences(head), _occurrences(tail)
    confirmed = (production and _valid_financial_controls(head, tail, file_header, head_codes + tail_codes, "01")
                 and aligned_identifier(head[32:52]) and aligned_identifier(head[72:102]) and _positive_digits(tail[59:65])
                 and head_codes in ((), ("00",)) and tail_codes in ((), ("00",)))
    groups = _physical_groups(number, rows[1:-1], (principal, "complemento"), identify=_record_kind, repeatable=("complemento",))
    payments = tuple(payment_reader(group, confirmed, generated_on, form) for group in groups)
    total = _read_amount(tail[23:41])
    amounts = tuple(payment.payment_amount for payment in payments)
    if None in amounts or total != sum(amounts):
        payments = tuple(replace(payment, is_settled=False) for payment in payments)
    return batch_type(number, form, version, head[18:32], head[32:52].rstrip(" "), head[52:72],
                      head_codes, tail_codes, total, tail[59:65], payments)
