"""Segmento N8 de DARJ compartilhado pelos escritores CNAB 240."""

from ._cnab240 import (
    _InvalidField, _cents, _date_field, _digits, _identifier, _record, _tax_id, _tax_id_alphanumeric, _text, _zero_padded_reference,
)
from .diagnostics import Diagnostic
from .models import DarjPayment


_ACBR_DARJ_COMPATIBILITY_PROFILE = "acbr_compatibility"


def _resolve_acbr_darj_compatibility(darj_profile: str | None) -> Diagnostic | bool:
    """Valida o opt-in do DARJ herdado pelo writer genérico do ACBr."""
    if darj_profile is None:
        return False
    if darj_profile != _ACBR_DARJ_COMPATIBILITY_PROFILE:
        return Diagnostic("invalid_field", "Informe darj_profile como acbr_compatibility.", "darj_profile")
    return True


def _darj_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _require_acbr_darj_payments(payments, *, mixed_message: str, limit: int = 99999):
    """Confere o lote exclusivo antes de serializar o N8 compatível com ACBr."""
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= limit:
        raise _InvalidField("payments", f"O lote de DARJ admite até {limit} guias.")
    for payment in payments:
        if not isinstance(payment, DarjPayment):
            error = _InvalidField("payments", mixed_message)
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error
    return payments


def _acbr_darj_batch_details(payments, bank: str, *, mixed_message: str, movement: str = "000") -> tuple[list[str], str, int]:
    """Monta N8 com as normalizações do writer genérico do ACBr."""
    payments = _require_acbr_darj_payments(payments, mixed_message=mixed_message)
    details = []
    total = 0
    for sequence, payment in enumerate(payments, 1):
        reference = payment.payer_reference
        try:
            revenue_number = int(_digits(payment.revenue_code, 6, "revenue_code"))
            detail, cents = _darj_segment(
                payment, sequence, bank, revenue=f"{revenue_number:04d}".ljust(6),
                payer_reference=_darj_identifier(payment.payer_reference, "payer_reference"),
                our_number=_darj_identifier(payment.our_number, "our_number"),
                registration=_zero_padded_reference(payment.state_registration, 8, "state_registration"),
                origin=_zero_padded_reference(payment.origin_document, 16, "origin_document"),
                period=_digits(payment.period_or_installment, 6, "period_or_installment"), occurrences=" " * 10,
                allow_alphanumeric_cnpj=True, movement=movement,
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, "21", total


def _darj_segment(
    payment: DarjPayment, sequence: int, bank: str, *, revenue: str, payer_reference: str,
    our_number: str, registration: str, origin: str, period: str, occurrences: str, movement: str = "000",
    allow_alphanumeric_cnpj: bool = False,
) -> tuple[str, int]:
    formatter = _tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id
    document = formatter(payment.taxpayer_tax_id, "taxpayer_tax_id")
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
