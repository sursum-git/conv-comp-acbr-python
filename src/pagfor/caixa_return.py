"""Retorno financeiro Caixa com modalidades em lotes distintos."""

from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial

from ._cnab240_return import _check_duplicate_keys, _raw_file_header, _replace_tagged_family
from .caixa_account_return import CaixaAccountReturnBatch, _batch as _account_batch, _read_caixa_return
from .caixa_boleto_return import CaixaBoletoReturnBatch, _batch as _boleto_batch
from .caixa_concession_return import CaixaConcessionReturnBatch, _batch as _concession_batch
from .caixa_order_return import CaixaOrderReturnBatch, _batch as _order_batch
from .caixa_payroll_return import _payroll_batch, _payroll_file_controls
from .caixa_tax_return import CaixaTaxReturnBatch, _batch as _tax_batch, _fiscal_key


@dataclass(frozen=True, slots=True)
class CaixaReturn:
    file_version: str
    file_sequence: int
    generated_on: date | None
    environment: str
    batches: tuple[CaixaAccountReturnBatch | CaixaBoletoReturnBatch | CaixaConcessionReturnBatch |
                   CaixaOrderReturnBatch | CaixaTaxReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _batch(number, rows, candidate, *, generated_on, file_header, acbr_w_compatibility=False):
    head = rows[0]
    service, form, version = head[9:11], head[11:13], head[13:16]
    pix = file_header[171:174] == "PIX"
    if pix and (service, form) != ("20", "47"):
        raise ValueError("Arquivo Pix Caixa exige exclusivamente lotes Pix QR forma 47.")
    if head[7:9] != "1C" or version != "041":
        raise ValueError(f"Lote {number}: modalidade de retorno Caixa não suportada.")
    if service == "20" and form in ("01", "03", "05", "41", "71"):
        family, reader = "account", _account_batch
    elif service == "20" and form == "10":
        family, reader = "order", _order_batch
    elif service == "20" and form in ("30", "31", "47"):
        family, reader = "boleto", _boleto_batch
    elif service == "22" and form == "11":
        family, reader = "concession", _concession_batch
    elif service == "22" and form in ("16", "17", "18", "21", "22", "23", "24", "25", "26", "27"):
        family, reader = "tax", _tax_batch
    elif service == "30" and form == "01":
        family, reader = "payroll", _payroll_batch
    else:
        raise ValueError(f"Lote {number}: modalidade de retorno Caixa não suportada.")
    options = {"acbr_w_compatibility": acbr_w_compatibility} if family == "tax" else {}
    return family, reader(number, rows, candidate, generated_on=generated_on, file_header=file_header, **options)


def _reference_key(batch, payment):
    reference = payment.payer_reference.strip()
    if not reference or not reference.isascii() or not reference.isdigit() or not reference.strip("0"):
        return None
    day = getattr(payment, "scheduled_date", None) or getattr(payment, "payment_date", None)
    return batch.agreement_code, reference.lstrip("0"), day


def _without_collisions(tagged):
    pairs = [(batch, payment) for _, batch in tagged for payment in batch.payments]
    references = Counter(key for batch, payment in pairs if (key := _reference_key(batch, payment)) is not None)
    protocols = Counter(payment.authentication.protocol for _, payment in pairs
                        if payment.authentication and payment.authentication.protocol.strip(" 0"))
    updated = []
    for family, batch in tagged:
        payments = []
        for payment in batch.payments:
            reference = _reference_key(batch, payment)
            protocol = payment.authentication.protocol if payment.authentication else None
            duplicate = ((reference is not None and references[reference] > 1)
                         or (protocol is not None and protocols[protocol] > 1))
            payments.append(replace(payment, is_settled=False) if payment.is_settled and duplicate else payment)
        updated.append((family, replace(batch, payments=tuple(payments))))
    return _replace_tagged_family(tuple(updated), "tax", lambda batches: _check_duplicate_keys(batches, _fiscal_key))


def parse_caixa_return(content: bytes, *, production: bool = False,
                       acbr_w_compatibility: bool = False) -> CaixaReturn:
    """Lê lotes financeiros Caixa e mantém Pix QR, folha e OP para conferência."""
    if not isinstance(acbr_w_compatibility, bool):
        raise TypeError("Informe acbr_w_compatibility como booleano.")
    version, sequence, generated_on, environment, candidate, tagged = _read_caixa_return(
        content, production, partial(_batch, acbr_w_compatibility=acbr_w_compatibility),
        "Esperado ao menos um lote financeiro Caixa.",
    )
    if any(family == "payroll" for family, _ in tagged):
        rows = content.split(b"\n")
        if rows[-1] == b"":
            rows.pop()
        header, trailer = rows[0].removesuffix(b"\r").decode("latin-1"), rows[-1].removesuffix(b"\r").decode("latin-1")
        if not _payroll_file_controls(header, trailer):
            raise ValueError("Esperados controles de arquivo compatíveis com o retorno de folha Caixa.")
    if candidate:
        tagged = _without_collisions(tagged)
    return CaixaReturn(version, sequence, generated_on, environment, tuple(batch for _, batch in tagged),
                       tuple(family for family, _ in tagged), raw_header=_raw_file_header(content))
