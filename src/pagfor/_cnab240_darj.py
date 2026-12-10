"""Segmento N8 de DARJ compartilhado pelos escritores CNAB 240."""

from ._cnab240 import _InvalidField, _cents, _date_field, _record, _tax_id, _text
from .models import DarjPayment


def _darj_segment(
    payment: DarjPayment, sequence: int, bank: str, *, revenue: str, payer_reference: str,
    our_number: str, registration: str, origin: str, period: str, occurrences: str, movement: str = "000",
) -> tuple[str, int]:
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    principal = _cents(payment.principal_amount, "principal_amount")
    update = _cents(payment.monetary_update_amount, "monetary_update_amount", allow_zero=True)
    mora = _cents(payment.mora_amount, "mora_amount", allow_zero=True)
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True)
    total = principal + update + mora + penalty
    if total >= 10**15:
        raise _InvalidField("total", "Total do DARJ excede 15 posições em centavos.")
    return _record(
        bank, "00013", f"{sequence:05d}", "N", movement, payer_reference, our_number,
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue, document_type, document, registration, origin,
        f"{principal:015d}", f"{update:015d}", f"{mora:015d}", f"{penalty:015d}",
        _date_field(payment.due_date, "due_date"), period, occurrences,
    ), total
