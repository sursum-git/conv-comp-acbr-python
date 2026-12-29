"""Complementos N1, N2 e N3 de tributos federais no CNAB 240."""

from collections.abc import Callable
from decimal import Decimal

from ._cnab240 import (
    _InvalidField, _cents, _darf_amounts, _date_field, _digits, _identifier, _record, _tax_id,
    _tax_id_alphanumeric, _text,
)
from ._cnab240_acbr_vehicle_tax import _VEHICLE_TAX_PAYMENTS, _acbr_vehicle_tax_batch_details
from ._cnab240_gare_sp import generic_gare_sp_segment
from .diagnostics import Diagnostic
from .models import DarfContributorPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, GpsPayment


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
_ACBR_TAX_PAYMENTS = _FEDERAL_TAX_PAYMENTS + _VEHICLE_TAX_PAYMENTS + (GareSpPayment,)
_GARE_FORMS = {"ICMS": "22", "DR": "23", "ITCMD": "24"}
_ACBR_FEDERAL_TAX_COMPATIBILITY_PROFILE = "acbr_compatibility"


def _resolve_acbr_federal_tax_compatibility(tax_profile: str | None) -> Diagnostic | bool:
    """Valida o opt-in do lote N herdado pelo ACBr."""
    if tax_profile is None:
        return False
    if tax_profile != _ACBR_FEDERAL_TAX_COMPATIBILITY_PROFILE:
        return Diagnostic(
            "invalid_field", "Informe tax_profile como acbr_compatibility.", "tax_profile",
        )
    return True


def _tax_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _acbr_federal_tax_profile(payment: GpsPayment | DarfPayment | DarfSimplesPayment) -> tuple[str, str]:
    if isinstance(payment, GpsPayment):
        revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
        if revenue == "0000":
            raise _InvalidField("revenue_code", "Informe o código de receita da GPS.")
        return "17", revenue
    if isinstance(payment, DarfPayment):
        revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
        if revenue == "0000":
            raise _InvalidField("revenue_code", "Informe o código de receita do DARF.")
        if revenue == "6106":
            raise _InvalidField("revenue_code", "A receita 6106 identifica o DARF Simples (N3).")
        return "16", revenue
    if payment.due_date is not None:
        raise _InvalidField("due_date", "O DARF Simples N3 não possui campo de vencimento.")
    return "18", "6106"


def _acbr_federal_tax_batch_details(
    payments, bank: str, *, mixed_message: str,
) -> tuple[list[str], str, int]:
    """Monta N1/N2/N3 usando as regras genéricas herdadas pelo ACBr."""
    return _federal_tax_batch_details(
        payments, bank, _acbr_federal_tax_profile, _tax_identifier, mixed_message=mixed_message,
        allow_thirteenth_salary=True, allow_alphanumeric_cnpj=True,
    )


def _require_acbr_federal_tax_payments(payments, *, mixed_message: str, limit: int = 99999):
    """Confere o lote exclusivo antes de cabeçalho ou detalhe ser serializado."""
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= limit:
        raise _InvalidField("payments", f"O lote de tributos federais admite até {limit} guias.")
    for payment in payments:
        if not isinstance(payment, _FEDERAL_TAX_PAYMENTS):
            error = _InvalidField("payments", mixed_message)
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error
    return payments


def _require_acbr_tax_payments(payments, *, mixed_message: str, limit: int = 99999):
    """Confere um lote tributário de compatibilidade ACBr antes da serialização."""
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= limit:
        raise _InvalidField("payments", f"O lote de tributos admite até {limit} guias.")
    for payment in payments:
        if not isinstance(payment, _ACBR_TAX_PAYMENTS):
            error = _InvalidField("payments", mixed_message)
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error
    return payments


def _acbr_tax_batch_details(payments, bank: str, *, mixed_message: str) -> tuple[list[str], str, int]:
    """Seleciona N1--N7 no perfil explícito de compatibilidade."""
    if isinstance(payments[0], _FEDERAL_TAX_PAYMENTS):
        return _acbr_federal_tax_batch_details(payments, bank, mixed_message=mixed_message)
    if isinstance(payments[0], GareSpPayment):
        return _acbr_gare_sp_batch_details(payments, bank, mixed_message=mixed_message)
    return _acbr_vehicle_tax_batch_details(payments, bank, _tax_identifier, mixed_message=mixed_message,
                                           allow_alphanumeric_cnpj=True)


def _acbr_gare_sp_batch_details(payments, bank: str, *, mixed_message: str) -> tuple[list[str], str, int]:
    """Monta N4 usando os códigos de forma ausentes da enumeração do ACBr."""
    details = []
    total = 0
    first_form = ""
    for sequence, payment in enumerate(payments, 1):
        reference = getattr(payment, "payer_reference", None)
        try:
            if not isinstance(payment, GareSpPayment):
                raise _InvalidField("payments", mixed_message)
            if not isinstance(payment.tax_type, str) or payment.tax_type not in _GARE_FORMS:
                raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para GARE-SP.")
            form = _GARE_FORMS[payment.tax_type]
            if not first_form:
                first_form = form
            elif form != first_form:
                raise _InvalidField("payments", "Separe os tipos de GARE-SP em lotes distintos.")
            if payment.receipt_messages != ():
                raise _InvalidField("receipt_messages", "O perfil GARE-SP não aceita mensagens de comprovante.")
            detail, cents = generic_gare_sp_segment(
                payment, sequence, bank, form,
                _tax_identifier(payment.payer_reference, "payer_reference"),
                _tax_identifier(payment.our_number, "our_number"), allow_alphanumeric_cnpj=True,
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, first_form, total


def _percentage_hundredths(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value < 100_000:
        raise _InvalidField("percentage", "Informe um percentual Decimal não negativo de até 5 posições inteiras.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField("percentage", "O percentual deve ter até duas casas decimais.")
    return int(fixed.replace(".", ""))


def _gps_complement(payment: GpsPayment, allow_thirteenth_salary: bool,
                    allow_alphanumeric_cnpj: bool = False) -> tuple[str, int]:
    kind = payment.contributor_type
    if not isinstance(kind, str) or kind not in _GPS_CONTRIBUTOR_CODES:
        raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para GPS.")
    if (allow_alphanumeric_cnpj and kind == "CNPJ" and isinstance(payment.contributor_id, str)
            and any(char.isalpha() for char in payment.contributor_id)):
        document = _tax_id_alphanumeric(payment.contributor_id, "contributor_id")
        if len(payment.contributor_id) != 14:
            raise _InvalidField("contributor_id", "Informe um CNPJ de 14 posições.")
    else:
        document = _digits(payment.contributor_id, 14, "contributor_id")
    competence = _digits(payment.competence, 6, "competence", exact=True)
    last_month = "13" if allow_thirteenth_salary else "12"
    if not "01" <= competence[:2] <= last_month:
        raise _InvalidField("competence", f"Informe a competência MMAAAA com mês de 01 a {last_month}.")
    if competence[2:] == "0000":
        raise _InvalidField("competence", "Informe uma competência com ano diferente de 0000.")
    tax = _cents(payment.tax_amount, "tax_amount")
    other = _cents(payment.other_entities_amount, "other_entities_amount", allow_zero=True)
    update = _cents(payment.monetary_update_amount, "monetary_update_amount", allow_zero=True)
    total = tax + other + update
    if total >= 10**15:
        raise _InvalidField("total", "Total da GPS excede 15 posições em centavos.")
    return (_GPS_CONTRIBUTOR_CODES[kind] + document + "17" + competence
            + f"{tax:015d}{other:015d}{update:015d}" + " " * 45), total


def _darf_contributor(entry: DarfContributorPayment) -> tuple[DarfPayment | DarfSimplesPayment, tuple[str, str]]:
    """Valida a inscrição alternativa sem descartar um documento informado."""
    if not isinstance(entry.payment, (DarfPayment, DarfSimplesPayment)):
        raise _InvalidField("payment", "Informe uma DARF para a identificação alternativa.")
    if entry.payment.taxpayer_tax_id != "":
        raise _InvalidField("taxpayer_tax_id", "Deixe taxpayer_tax_id vazio ao informar outro tipo de contribuinte.")
    if entry.contributor_type not in ("NIT_PIS_PASEP", "CEI", "NB", "TITLE", "DEBCAD", "REFERENCE"):
        raise _InvalidField("contributor_type", "Informe um tipo alternativo aceito para DARF.")
    document = _digits(entry.contributor_id, 14, "contributor_id")
    if not document.strip("0"):
        raise _InvalidField("contributor_id", "Informe uma identificação de contribuinte diferente de zero.")
    return entry.payment, (_GPS_CONTRIBUTOR_CODES[entry.contributor_type], document)


def _darf_complement(payment: DarfPayment | DarfSimplesPayment,
                     allow_alphanumeric_cnpj: bool = False,
                     contributor_override: tuple[str, str] | None = None) -> tuple[str, int]:
    if contributor_override is None:
        formatter = _tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id
        document = formatter(payment.taxpayer_tax_id, "taxpayer_tax_id")
        kind = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    else:
        kind, document = contributor_override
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
    movement: str = "000", allow_alphanumeric_cnpj: bool = False,
    darf_contributor_override: tuple[str, str] | None = None,
) -> tuple[str, int]:
    if isinstance(payment, GpsPayment):
        complement, total = _gps_complement(payment, allow_thirteenth_salary, allow_alphanumeric_cnpj)
        name = _text(payment.contributor_name, 30, "contributor_name")
    else:
        complement, total = _darf_complement(payment, allow_alphanumeric_cnpj, darf_contributor_override)
        name = _text(payment.taxpayer_name, 30, "taxpayer_name")
    return _record(bank, "00013", f"{sequence:05d}", "N", movement, payer_reference, our_number, name,
                   _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
                   revenue, complement, occurrences), total


def _federal_tax_batch_details(
    payments, bank: str,
    profile: Callable[[GpsPayment | DarfPayment | DarfSimplesPayment], tuple[str, str]],
    identifier: Callable[[str, str], str], *, mixed_message: str,
    allow_thirteenth_salary: bool = False, movement: str = "000", occurrences: str = " " * 10,
    allow_alphanumeric_cnpj: bool = False, allow_darf_contributor: bool = False,
) -> tuple[list[str], str, int]:
    """Monta um lote homogêneo de GPS, DARF ou DARF Simples.

    Cada adaptador preserva suas validações no ``profile`` e escolhe a forma de
    normalizar referência/Nosso Número no ``identifier``. O formato físico N e
    a atribuição de diagnósticos permanecem comuns.
    """
    if allow_darf_contributor and type(payments[0]) is DarfContributorPayment:
        try:
            first, _ = _darf_contributor(payments[0])
        except _InvalidField as error:
            error.reference = getattr(payments[0].payment, "payer_reference", None)
            raise
    else:
        first = payments[0]
    first_type = next((kind for kind in _FEDERAL_TAX_PAYMENTS if isinstance(first, kind)), None)
    if first_type is None:
        raise _InvalidField("payments", mixed_message)
    details = []
    total = 0
    for sequence, entry in enumerate(payments, 1):
        payment = entry.payment if allow_darf_contributor and type(entry) is DarfContributorPayment else entry
        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
        try:
            override = _darf_contributor(entry)[1] if allow_darf_contributor and type(entry) is DarfContributorPayment else None
            if not isinstance(payment, first_type):
                raise _InvalidField("payments", mixed_message)
            form, revenue = profile(payment, contributor_override=override) if override else profile(payment)
            payer_reference = identifier(payment.payer_reference, "payer_reference")
            our_number = identifier(payment.our_number, "our_number")
            detail, cents = _federal_tax_segment(
                payment, sequence, bank, revenue.ljust(6), payer_reference, our_number, occurrences,
                allow_thirteenth_salary=allow_thirteenth_salary, movement=movement,
                allow_alphanumeric_cnpj=allow_alphanumeric_cnpj, darf_contributor_override=override,
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        total += cents
    return details, form, total
