"""Retornos financeiros BB com modalidades em lotes distintos."""

from dataclasses import dataclass

from ._bb_return import _read_batches
from ._cnab240_return import _check_duplicate_keys
from .bb_account_return import BBAccountReturnBatch, _parse_batch as _account_batch
from .bb_boleto_tax_return import BBBoletoReturnPayment, BBPaymentReturnBatch, _FORMS, _parse_batch as _payment_batch
from .bb_concession_return import BBConcessionReturnBatch, _parse_batch as _concession_batch
from .bb_payroll_return import BBPayrollReturnBatch, _payroll_batch


@dataclass(frozen=True, slots=True)
class BBReturn:
    """Lotes BB na ordem original, com dados dos leitores especializados."""

    kind: str
    batches: tuple[BBAccountReturnBatch | BBPayrollReturnBatch | BBPaymentReturnBatch | BBConcessionReturnBatch, ...]


def parse_bb_return(content: bytes) -> BBReturn:
    """Lê conta, boleto, arrecadação e tributo; Pix 45 ainda não é suportado."""
    marked_j = isinstance(content, bytes) and content[190:191] == b"J"
    has_j_or_o = False

    def read_batch(number, records, processing):
        nonlocal has_j_or_o
        header = records[0]
        service, form = header[9:11], header[11:13]
        if service == "20" and form in ("01", "03", "05", "41", "43"):
            return _account_batch(number, records, processing and not marked_j)
        if service == "30" and form in ("01", "05"):
            return _payroll_batch(number, records, processing)
        if service == "98" and form == "11":
            has_j_or_o = True
            return _concession_batch(number, records, processing)
        if service == "98" and form in _FORMS["J"]:
            has_j_or_o = True
            return _payment_batch(number, records, processing, principal="J")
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
    return BBReturn(kind, batches)
