"""Complementos N5, N6 e N7 dos perfis tributários de compatibilidade ACBr."""

from collections.abc import Callable

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _record, _tax_id, _text
from .models import DpvatPayment, IpvaPayment, LicensingPayment


_VEHICLE_TAX_PAYMENTS = (IpvaPayment, DpvatPayment, LicensingPayment)


def _vehicle_tax_form(payment: IpvaPayment | DpvatPayment | LicensingPayment) -> tuple[str, str, str]:
    if isinstance(payment, IpvaPayment):
        return "25", _text(payment.payment_option, 1, "payment_option"), ""
    if isinstance(payment, DpvatPayment):
        return "27", "5", ""
    return "26", "5", _text(payment.withdrawal_option, 1, "withdrawal_option")


def _vehicle_tax_segment(
    payment: IpvaPayment | DpvatPayment | LicensingPayment, sequence: int, bank: str,
    payer_reference: str, our_number: str, occurrences: str,
) -> tuple[str, int]:
    form, payment_option, withdrawal_option = _vehicle_tax_form(payment)
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    registration = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    exercise = _digits(payment.exercise, 4, "exercise", exact=True)
    renavam = _digits(payment.renavam, 9, "renavam")
    state = _text(payment.state, 2, "state")
    municipality = _digits(payment.municipality, 5, "municipality")
    plate = _text(payment.plate, 7, "plate")
    new_renavam = _digits(payment.new_renavam, 12, "new_renavam")
    total = _cents(payment.amount, "amount")
    complement = (
        revenue + registration + document + form + exercise + renavam + state + municipality + plate
        + payment_option + withdrawal_option + new_renavam + " " * (56 - len(withdrawal_option))
    )
    return _record(
        bank, "00013", f"{sequence:05d}", "N", "000", payer_reference, our_number,
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}", complement, occurrences,
    ), total


def _acbr_vehicle_tax_batch_details(
    payments, bank: str, identifier: Callable[[str, str], str], *, mixed_message: str,
    occurrences: str = " " * 10,
) -> tuple[list[str], str, int]:
    """Monta N5, N6 ou N7 homogêneo sem assumir aceite de banco."""
    first_type = next((kind for kind in _VEHICLE_TAX_PAYMENTS if isinstance(payments[0], kind)), None)
    if first_type is None:
        raise _InvalidField("payments", mixed_message)
    details = []
    total = 0
    form = ""
    for sequence, payment in enumerate(payments, 1):
        reference = getattr(payment, "payer_reference", None)
        try:
            if not isinstance(payment, first_type):
                raise _InvalidField("payments", mixed_message)
            detail, cents = _vehicle_tax_segment(
                payment, sequence, bank, identifier(payment.payer_reference, "payer_reference"),
                identifier(payment.our_number, "our_number"), occurrences,
            )
            form, _, _ = _vehicle_tax_form(payment)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, form, total
