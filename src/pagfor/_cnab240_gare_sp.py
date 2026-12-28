"""Segmento N4 genérico do ACBr para guias GARE-SP."""

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _record, _tax_id, _tax_id_alphanumeric, _text
from .models import GareSpPayment


def generic_gare_sp_segment(
    payment: GareSpPayment, sequence: int, bank: str, form: str, payer_reference: str, our_number: str,
    *, movement: str = "000", occurrences: str = " " * 10, allow_alphanumeric_cnpj: bool = False,
) -> tuple[str, int]:
    """Serializa o N4 herdado pelo ACBr; cada banco normaliza as referências antes da chamada."""
    revenue_code = _digits(payment.revenue_code, 4, "revenue_code", exact=True).ljust(6)
    formatter = _tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id
    document = formatter(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_kind = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    reference = _digits(payment.reference, 6, "reference", exact=True)
    if not "01" <= reference[:2] <= "12" or reference[2:] == "0000":
        raise _InvalidField("reference", "Informe uma referência MMAAAA com mês de 01 a 12 e ano diferente de 0000.")
    revenue = _cents(payment.revenue_amount, "revenue_amount")
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    interest = _cents(payment.interest_amount, "interest_amount", allow_zero=True, integer_digits=12)
    total = revenue + penalty + interest
    if total >= 10**15:
        raise _InvalidField("total", "Total da GARE-SP excede 15 posições em centavos.")
    return _record(
        bank, "00013", f"{sequence:05d}", "N", movement, payer_reference, our_number,
        _text(payment.taxpayer_name, 30, "taxpayer_name"), _date_field(payment.payment_date, "payment_date"),
        f"{total:015d}", revenue_code, document_kind, document, form, _date_field(payment.due_date, "due_date"),
        _digits(payment.state_registration, 12, "state_registration"), _digits(payment.label_number, 13, "label_number"),
        reference, _digits(payment.installment_number, 13, "installment_number"), f"{revenue:015d}",
        f"{penalty:014d}", f"{interest:014d}", " ", occurrences,
    ), total
