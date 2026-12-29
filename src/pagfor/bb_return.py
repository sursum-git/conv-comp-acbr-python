"""Retornos financeiros BB com modalidades em lotes distintos."""

from dataclasses import dataclass, field, replace

from ._bb_return import _read_batches
from ._cnab240_return import _check_duplicate_keys, _raw_file_header
from .bb_account_return import BBAccountReturnBatch, _parse_batch as _account_batch
from .bb_boleto_tax_return import BBBoletoReturnPayment, BBPaymentReturnBatch, _FORMS, _parse_batch as _payment_batch
from .bb_concession_return import BBConcessionReturnBatch, _parse_batch as _concession_batch
from .bb_payroll_return import BBPayrollReturnBatch, _payroll_batch
from .bb_judicial_return import BBJudicialReturnBatch, _judicial_batch
from .bb_pix_return import BBPixReturnBatch, _pix_batch


@dataclass(frozen=True, slots=True)
class BBReturn:
    """Lotes BB na ordem original, com dados dos leitores especializados."""

    kind: str
    batches: tuple[BBAccountReturnBatch | BBPayrollReturnBatch | BBJudicialReturnBatch | BBPixReturnBatch | BBPaymentReturnBatch | BBConcessionReturnBatch, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def parse_bb_return(content: bytes, *, require_identification: bool = False) -> BBReturn:
    """Lê retornos mistos; exija B de conta e J52 para baixa com require_identification=True."""
    if not isinstance(require_identification, bool):
        raise TypeError("Informe require_identification como booleano.")
    marked_j = isinstance(content, bytes) and content[190:191] == b"J"
    has_j_or_o = False

    def read_batch(number, records, processing):
        nonlocal has_j_or_o
        header = records[0]
        service, form = header[9:11], header[11:13]
        if service == "20" and form in ("01", "03", "05", "41", "43"):
            return _account_batch(number, records, processing and not marked_j, require_identification=require_identification)
        if service == "20" and form == "45":
            return _pix_batch(number, records, processing)
        if service == "30" and form in ("01", "05"):
            return _payroll_batch(number, records, processing)
        if service == "30" and form == "71":
            return _judicial_batch(number, records, processing)
        if service == "98" and form == "11":
            has_j_or_o = True
            return _concession_batch(number, records, processing)
        if service == "98" and form in _FORMS["J"]:
            has_j_or_o = True
            return _payment_batch(number, records, processing, principal="J", require_identification=require_identification)
        if service == "98" and form in _FORMS["N"]:
            return _payment_batch(number, records, processing and not marked_j, principal="N")
        raise ValueError(f"Lote {number}: modalidade de retorno BB não suportada.")

    kind, batches = _read_batches(content, read_batch, allow_j_marker=True,
                                  empty_message="Esperado ao menos um lote financeiro BB.")
    if marked_j and not has_j_or_o:
        raise ValueError("Marcador J exige lote de boleto ou arrecadação no retorno BB.")
    batches = _check_duplicate_keys(batches, lambda payment: (
        payment.barcode or None if isinstance(payment, BBBoletoReturnPayment) else None
    ))
    # Sem interpretar Z Pix não é possível excluir colisão com comprovantes
    # de outros lotes: mantenha todo o arquivo para conferência nesse caso.
    if any(payment.raw_z is not None for batch in batches if isinstance(batch, BBPixReturnBatch)
           for payment in batch.payments):
        batches = tuple(replace(batch, payments=tuple(replace(payment, is_settled=False)
                                                       for payment in batch.payments)) for batch in batches)
    return BBReturn(kind, batches, raw_header=_raw_file_header(content))
