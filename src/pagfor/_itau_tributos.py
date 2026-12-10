"""Segmento N e trailer tributário do Itaú SISPAG."""

from ._cnab240 import _InvalidField, _cents, _darf_amounts, _date_field, _digits, _identifier, _record, _tax_id
from .models import DarfPayment, DarfSimplesPayment, GareSpPayment, GpsPayment


_TAX_FORMS = {GpsPayment: "17", DarfPayment: "16", DarfSimplesPayment: "18", GareSpPayment: "22"}
_TaxGuide = GpsPayment | DarfPayment | DarfSimplesPayment | GareSpPayment
_DetailAmounts = tuple[str, tuple[int, int, int, int]]
_GPS_IDS = {
    **dict.fromkeys(("1007", "1104", "1406", "1457", "1503", "1554"), ("NIT_PIS_PASEP", 11)),
    **dict.fromkeys(("2003", "2100", "2631", "2909"), ("CNPJ", 14)),
    "2208": ("CEI", 12),
}


def _month_year(value: str, field: str, last_month: str = "12") -> str:
    digits = _digits(value, 6, field, exact=True)
    if not "01" <= digits[:2] <= last_month or digits[2:] == "0000":
        raise _InvalidField(field, "Informe mês e ano de competência válidos em MMAAAA.")
    return digits


def _document(payment: DarfPayment | DarfSimplesPayment | GareSpPayment) -> str:
    number = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    return ("1" if len(payment.taxpayer_tax_id) == 11 else "2") + number


def _money_fields(*amounts: int) -> str:
    if any(amount >= 10**14 for amount in amounts):
        raise _InvalidField("total", "O total do tributo excede 14 posições em centavos.")
    return "".join(f"{amount:014d}" for amount in amounts)


def _gps(guide: GpsPayment) -> _DetailAmounts:
    code = _digits(guide.revenue_code, 4, "revenue_code", exact=True)
    if code not in _GPS_IDS:
        raise _InvalidField("revenue_code", "Informe um código GPS previsto no ACBr.")
    kind, width = _GPS_IDS[code]
    if guide.contributor_type != kind:
        raise _InvalidField("contributor_type", f"A GPS de código {code} exige identificação {kind}.")
    document = _digits(guide.contributor_id, width, "contributor_id", exact=True).zfill(14)
    competence = _month_year(guide.competence, "competence", "13")
    principal = _cents(guide.tax_amount, "tax_amount", integer_digits=12)
    other = _cents(guide.other_entities_amount, "other_entities_amount", allow_zero=True, integer_digits=12)
    update = _cents(guide.monetary_update_amount, "monetary_update_amount", allow_zero=True, integer_digits=12)
    totals = principal, other, update, principal + other + update
    fields = "01" + code + competence + document + _money_fields(*totals)
    return fields + _date_field(guide.payment_date, "payment_date") + " " * 58, totals


def _darf(guide: DarfPayment | DarfSimplesPayment) -> _DetailAmounts:
    period = _date_field(guide.period, "period")
    if isinstance(guide, DarfSimplesPayment):
        gross = _cents(guide.gross_revenue, "gross_revenue", allow_zero=True, integer_digits=7)
        rate = _cents(guide.percentage, "percentage", allow_zero=True, integer_digits=2)
        fields = "036106" + _document(guide) + period + f"{gross:09d}{rate:04d}    "
    else:
        revenue = _digits(guide.revenue_code, 4, "revenue_code")
        reference = "0" * 17 if guide.reference == "" else _digits(guide.reference, 17, "reference")
        fields = "02" + revenue + _document(guide) + period + reference
    principal, penalty, interest, paid = _darf_amounts(guide, width=14)
    fields += _money_fields(principal, penalty, interest, paid)
    fields += _date_field(guide.due_date, "due_date") + _date_field(guide.payment_date, "payment_date") + " " * 30
    return fields, (principal, 0, penalty + interest, paid)


def _gare(guide: GareSpPayment) -> _DetailAmounts:
    if guide.tax_type != "ICMS":
        raise _InvalidField("tax_type", "O SISPAG utiliza a forma 22 para GARE-SP ICMS.")
    principal = _cents(guide.revenue_amount, "revenue_amount", integer_digits=12)
    penalty = _cents(guide.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    interest = _cents(guide.interest_amount, "interest_amount", allow_zero=True, integer_digits=12)
    paid = principal + interest + penalty
    fields = "".join((
        "05", _digits(guide.revenue_code, 4, "revenue_code"), _document(guide),
        _digits(guide.state_registration, 12, "state_registration"),
        _digits(guide.label_number, 13, "label_number"),
        _month_year(guide.reference, "reference"),
        _digits(guide.installment_number, 13, "installment_number"),
        _money_fields(principal, interest, penalty, paid),
        _date_field(guide.due_date, "due_date"), _date_field(guide.payment_date, "payment_date"), " " * 11,
    ))
    return fields, (principal, 0, interest + penalty, paid)


def _tax_segment(guide: _TaxGuide, seq: int) -> _DetailAmounts:
    if guide.our_number != "":
        raise _InvalidField("our_number", "Deixe o nosso número vazio na remessa Itaú.")
    if isinstance(guide, GpsPayment):
        fields, totals = _gps(guide)
        name, name_field = guide.contributor_name, "contributor_name"
    else:
        fields, totals = _gare(guide) if isinstance(guide, GareSpPayment) else _darf(guide)
        name, name_field = guide.taxpayer_name, "taxpayer_name"
    line = _record(
        "34100013", f"{seq:05d}", "N000", fields,
        " " * 30 if name == "" else _identifier(name, 30, name_field),
        " " * 20 if guide.payer_reference == "" else _identifier(guide.payer_reference, 20, "payer_reference"),
        " " * 25,
    )
    return line, totals


def _tax_details(payments: tuple) -> tuple[list[str], str]:
    details = []
    totals = (0, 0, 0, 0)
    for seq, payment in enumerate(payments, start=1):
        try:
            if type(payment) is not type(payments[0]):
                raise _InvalidField("payments", "Separe os tipos de guia em lotes distintos.")
            record, amounts = _tax_segment(payment, seq)
            totals = tuple(a + b for a, b in zip(totals, amounts))
            if totals[3] >= 10**14:
                raise _InvalidField("total", "O total do lote de tributos excede 14 posições em centavos.")
        except _InvalidField as error:
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise
        details.append(record)
    return details, _money_fields(*totals) + " " * 161
