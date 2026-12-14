"""Complementos N1, N2 e N3 de tributos federais no CNAB 240."""

from collections.abc import Callable
from decimal import Decimal

from ._cnab240 import _InvalidField, _cents, _darf_amounts, _date_field, _digits, _record, _tax_id, _text
from .models import DarfPayment, DarfSimplesPayment, GpsPayment


_GPS_CONTRIBUTOR_CODES = {
    "CNPJ": "01",
    "CPF": "02",
    "NIT_PIS_PASEP": "03",
    "CEI": "04",
    "NB": "06",
    "TITLE": "07",
    "DEBCAD": "08",
    "REFERENCE": "09",
}

_FEDERAL_TAX_PAYMENTS = (GpsPayment, DarfPayment, DarfSimplesPayment)

def _percentage_hundredths(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value < 100_000:
        raise _InvalidField("percentage", "Informe um percentual Decimal não negativo de até 5 posições inteiras.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField("percentage", "O percentual deve ter até duas casas decimais.")
    return int(fixed.replace(".", ""))


def _gps_complement(payment: GpsPayment, allow_thirteenth_salary: bool) -> tuple[str, int]:
    kind = payment.contributor_type
    if not isinstance(kind, str) or kind not in _GPS_CONTRIBUTOR_CODES:
        raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para GPS.")
    document = _digits(payment.contributor_id, 14, "contributor_id")
    competence = _digits(payment.competence, 6, "competence", exact=True)
    last_month = "13" if allow_thirteenth_salary else "12"
    if not "01" <= competence[:2] <= last_month:
        raise _InvalidField("competence", f"Informe a competência MMAAAA com mês de 01 a {last_month}.")
    tax = _cents(payment.tax_amount, "tax_amount")
    other = _cents(payment.other_entities_amount, "other_entities_amount", allow_zero=True)
    update = _cents(payment.monetary_update_amount, "monetary_update_amount", allow_zero=True)
    total = tax + other + update
    if total >= 10**15:
        raise _InvalidField("total", "Total da GPS excede 15 posições em centavos.")
    return (_GPS_CONTRIBUTOR_CODES[kind] + document + "17" + competence
            + f"{tax:015d}{other:015d}{update:015d}" + " " * 45), total


def _darf_complement(payment: DarfPayment | DarfSimplesPayment) -> tuple[str, int]:
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    kind = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    principal, penalty, interest, total = _darf_amounts(payment)
    amounts = f"{principal:015d}{penalty:015d}{interest:015d}"
    period = _date_field(payment.period, "period")
    if isinstance(payment, DarfPayment):
        reference = _digits(payment.reference, 17, "reference")
        due = _date_field(payment.due_date, "due_date")
        return kind + document + "16" + period + reference + amounts + due + " " * 18, total
    gross = _cents(payment.gross_revenue, "gross_revenue", allow_zero=True)
    percentage = _percentage_hundredths(payment.percentage)
    return kind + document + "18" + period + f"{gross:015d}{percentage:07d}" + amounts + " " * 21, total


def _federal_tax_segment(
    payment: GpsPayment | DarfPayment | DarfSimplesPayment, sequence: int, bank: str,
    revenue: str, payer_reference: str, our_number: str, occurrences: str, *, allow_thirteenth_salary: bool = False,
    movement: str = "000",
) -> tuple[str, int]:
    if isinstance(payment, GpsPayment):
        complement, total = _gps_complement(payment, allow_thirteenth_salary)
        name = _text(payment.contributor_name, 30, "contributor_name")
    else:
        complement, total = _darf_complement(payment)
        name = _text(payment.taxpayer_name, 30, "taxpayer_name")
    return _record(bank, "00013", f"{sequence:05d}", "N", movement, payer_reference, our_number, name,
                   _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
                   revenue, complement, occurrences), total


def _federal_tax_batch_details(
    payments, bank: str,
    profile: Callable[[GpsPayment | DarfPayment | DarfSimplesPayment], tuple[str, str]],
    identifier: Callable[[str, str], str], *, mixed_message: str,
    allow_thirteenth_salary: bool = False, movement: str = "000", occurrences: str = " " * 10,
) -> tuple[list[str], str, int]:
    """Monta um lote homogêneo de GPS, DARF ou DARF Simples.

    Cada adaptador preserva suas validações no ``profile`` e escolhe a forma de
    normalizar referência/Nosso Número no ``identifier``. O formato físico N e
    a atribuição de diagnósticos permanecem comuns.
    """
    first_type = next((kind for kind in _FEDERAL_TAX_PAYMENTS if isinstance(payments[0], kind)), None)
    if first_type is None:
        raise _InvalidField("payments", mixed_message)
    details = []
    total = 0
    for sequence, payment in enumerate(payments, 1):
        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
        try:
            if not isinstance(payment, first_type):
                raise _InvalidField("payments", mixed_message)
            form, revenue = profile(payment)
            payer_reference = identifier(payment.payer_reference, "payer_reference")
            our_number = identifier(payment.our_number, "our_number")
            detail, cents = _federal_tax_segment(
                payment, sequence, bank, revenue.ljust(6), payer_reference, our_number, occurrences,
                allow_thirteenth_salary=allow_thirteenth_salary, movement=movement,
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, form, total
