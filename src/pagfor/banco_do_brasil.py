"""Remessa Banco do Brasil CNAB 240, versão 003, para crédito em conta, boletos e guias."""

from datetime import date, datetime
from decimal import Decimal
from unicodedata import combining, normalize

from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, DarfPayment, DarfSimplesPayment,
    DarjPayment, DpvatPayment, GareSpPayment, GpsPayment, IdentifiedParty, IpvaPayment, LicensingPayment,
    PaymentRemittance,
)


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
_GARE_SP_TAX_CODES = {"ICMS": "22", "DR": "23", "ITCMD": "24"}


class _InvalidField(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.reference: str | None = None


class _InvalidRecordWidth(ValueError):
    """O registro gerado não possui a largura exigida pelo CNAB 240."""


def _text(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _InvalidField(field, "Texto obrigatório ausente.")
    decomposed = normalize("NFD", value.upper())
    text = "".join(char for char in decomposed if not combining(char))
    if not text.strip() or not text.isascii() or not text.isprintable() or len(text) > width:
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return text.ljust(width)


def _digits(value: str | None, width: int, field: str, *, exact: bool = False) -> str:
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        raise _InvalidField(field, "Informe somente dígitos de 0 a 9.")
    if len(value) > width or (exact and len(value) != width):
        raise _InvalidField(field, f"Tamanho incompatível com campo numérico de {width} posições.")
    return value.zfill(width)


def _tax_id(value: str, field: str = "tax_id") -> str:
    padded = _digits(value, 14, field)
    if len(value) not in (11, 14):
        raise _InvalidField(field, "Informe os 11 dígitos do CPF ou os 14 dígitos do CNPJ.")
    return padded


def _check_digit(value: str, field: str) -> str:
    if not isinstance(value, str) or len(value) != 1 or not value.isascii() or not value.isalnum():
        raise _InvalidField(field, "Informe um dígito verificador alfanumérico.")
    return value.upper()


def _cents(value: Decimal, field: str = "amount", *, allow_zero: bool = False, integer_digits: int = 13) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value < 10**integer_digits:
        raise _InvalidField(field, f"Informe um Decimal não negativo de até {integer_digits} posições inteiras.")
    if value == 0 and not allow_zero:
        raise _InvalidField(field, "O valor deve ser positivo.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField(field, "O valor deve ser expresso em centavos inteiros.")
    return int(fixed.replace(".", ""))


def _percentage_hundredths(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value < 100_000:
        raise _InvalidField("percentage", "Informe um percentual Decimal não negativo de até 5 posições inteiras.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField("percentage", "O percentual deve ter até duas casas decimais.")
    return int(fixed.replace(".", ""))


def _record(*fields: str) -> str:
    line = "".join(fields)
    if len(line) != 240:
        raise _InvalidRecordWidth(f"Registro CNAB com {len(line)} posições. Esperadas 240.")
    return line


def _account(account: BankAccount, combined_digit: str | None) -> str:
    return "".join((
        _digits(account.branch_number, 5, "branch_number"),
        _check_digit(account.branch_digit, "branch_digit"),
        _digits(account.account_number, 12, "account_number"),
        _check_digit(account.account_digit, "account_digit"),
        " " if combined_digit is None else _check_digit(combined_digit, "branch_account_digit"),
    ))


def _company_fields(remittance: PaymentRemittance) -> str:
    company = remittance.company
    if not isinstance(company, Company):
        raise _InvalidField("company", "Empresa obrigatória.")
    if not isinstance(company.bank_account, BankAccount):
        raise _InvalidField("bank_account", "Conta da empresa obrigatória.")
    if company.bank_account.bank_code != "001":
        raise _InvalidField("bank_code", "A conta de origem deve pertencer ao Banco do Brasil (001).")
    tax_id = _tax_id(company.tax_id)
    return "".join((
        "2" if len(company.tax_id) == 14 else "1", tax_id,
        _digits(company.agreement_code, 9, "agreement_code"), "0126", " " * 5,
        "TS" if remittance.test_mode else "  ",
        _account(company.bank_account, "0"), _text(company.name, 30, "name"),
    ))


def _transfer(payment: AccountPayment, destination: str) -> tuple[str, str, str]:
    if destination == "001":
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Crédito interno não admite modalidade TED/DOC.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Crédito interno não admite finalidade TED/DOC.")
        return "01", "  ", "     "
    if payment.transfer_method == "DOC":
        if payment.clearing_house_code != "700":
            raise _InvalidField("clearing_house_code", "Informe a câmara 700 para DOC.")
        return "03", _digits(payment.transfer_code, 2, "transfer_code", exact=True), "     "
    if payment.transfer_method == "TED":
        if payment.clearing_house_code != "018":
            raise _InvalidField("clearing_house_code", "Informe a câmara 018 para TED.")
        return "03", "  ", _digits(payment.transfer_code, 5, "transfer_code", exact=True)
    raise _InvalidField("transfer_method", "Para outro banco, informe TED ou DOC.")


def _segment(payment: AccountPayment, index: int) -> tuple[str, int, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Favorecido obrigatório.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta do favorecido obrigatória.")
    _tax_id(beneficiary.tax_id)
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    if destination == "001" and account.branch_account_digit is not None:
        raise _InvalidField("branch_account_digit", "Omitir o DV combinado para favorecido do Banco do Brasil.")
    method, doc, ted = _transfer(payment, destination)
    cents = _cents(payment.amount)
    clearing_house = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    line = _record(
        "00100013", f"{index:05d}", "A000", clearing_house,
        destination, _account(account, account.branch_account_digit),
        _text(beneficiary.name, 30, "name"), _text(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted,
        " " * 5, "0" * 11,
    )
    return line, cents, method


def _date_field(value: date, field: str) -> str:
    if not isinstance(value, date):
        raise _InvalidField(field, "Informe uma data válida.")
    return f"{value.day:02d}{value.month:02d}{value.year:04d}"


def _identified_party(party: IdentifiedParty, field: str) -> str:
    if not isinstance(party, IdentifiedParty):
        raise _InvalidField(field, "Informe o nome e o CPF ou CNPJ.")
    document = _tax_id(party.tax_id, f"{field}.tax_id")
    kind = "1" if len(party.tax_id) == 11 else "2"
    return kind + document.zfill(15) + _text(party.name, 40, f"{field}.name")


def _pix_field(value: str | None, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _InvalidField(field, "Informe a chave PIX e o TXID juntos.")
    if not value.isascii() or not value.isprintable() or len(value) > width:
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return value.ljust(width)


def _boleto_segments(payment: BoletoPayment, index: int) -> tuple[str, str, int]:
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if barcode.startswith("001"):
        raise _InvalidField("barcode", "A forma 31 exige um boleto emitido por outro banco.")
    title = _cents(payment.title_amount, "title_amount")
    discount = _cents(payment.discount, "discount", allow_zero=True)
    addition = _cents(payment.addition, "addition", allow_zero=True)
    paid = _cents(payment.payment_amount, "payment_amount")
    detail = _record(
        "00100013", f"{index:05d}", "J000", barcode,
        _text(payment.beneficiary_name, 30, "beneficiary_name"),
        _date_field(payment.due_date, "due_date"), f"{title:015d}", f"{discount:015d}", f"{addition:015d}",
        _date_field(payment.payment_date, "payment_date"), f"{paid:015d}", "0" * 15,
        _text(payment.payer_reference, 20, "payer_reference"), _text(payment.our_number, 20, "our_number"),
        "09", " " * 6, "0" * 10,
    )
    if payment.pix_key is None and payment.pix_txid is None:
        complement = "0" * 16 + " " * 93
    else:
        complement = _pix_field(payment.pix_key, 79, "pix_key") + _pix_field(payment.pix_txid, 30, "pix_txid")
    parties = _record(
        "00100013", f"{index + 1:05d}", "J 0052",
        _identified_party(payment.payer, "payer"), _identified_party(payment.beneficiary, "beneficiary"),
        complement,
    )
    return detail, parties, paid


def _darf_amounts(payment: DarfPayment | DarfSimplesPayment) -> tuple[int, int, int, int]:
    principal = _cents(payment.principal_amount, "principal_amount")
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True)
    interest = _cents(payment.interest_amount, "interest_amount", allow_zero=True)
    total = principal + penalty + interest
    if total >= 10**15:
        raise _InvalidField("total", "Total do DARF excede 15 posições em centavos.")
    return principal, penalty, interest, total


def _darf_segment(payment: DarfPayment, index: int) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    reference = _digits(payment.reference, 17, "reference")
    principal, penalty, interest, total = _darf_amounts(payment)
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"),
        _text(payment.our_number, 20, "our_number"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue, document_type, document, "16", _date_field(payment.period, "period"), reference,
        f"{principal:015d}", f"{penalty:015d}", f"{interest:015d}",
        _date_field(payment.due_date, "due_date"), " " * 18, "0" * 10,
    )
    return detail, total


def _darf_simples_segment(payment: DarfSimplesPayment, index: int) -> tuple[str, int]:
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    gross_revenue = _cents(payment.gross_revenue, "gross_revenue", allow_zero=True)
    percentage = _percentage_hundredths(payment.percentage)
    principal, penalty, interest, total = _darf_amounts(payment)
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"),
        _text(payment.our_number, 20, "our_number"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        "006106", document_type, document, "18", _date_field(payment.period, "period"),
        f"{gross_revenue:015d}", f"{percentage:07d}", f"{principal:015d}", f"{penalty:015d}", f"{interest:015d}",
        " " * 21, "0" * 10,
    )
    return detail, total


def _gps_segment(payment: GpsPayment, index: int) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    contributor_type = payment.contributor_type
    if not isinstance(contributor_type, str) or contributor_type not in _GPS_CONTRIBUTOR_CODES:
        raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para GPS.")
    contributor_code = _GPS_CONTRIBUTOR_CODES[contributor_type]
    contributor_id = _digits(payment.contributor_id, 14, "contributor_id")
    competence = _digits(payment.competence, 6, "competence", exact=True)
    if not "01" <= competence[:2] <= "12":
        raise _InvalidField("competence", "Informe a competência MMAAAA com mês de 01 a 12.")
    tax = _cents(payment.tax_amount, "tax_amount")
    other_entities = _cents(payment.other_entities_amount, "other_entities_amount", allow_zero=True)
    monetary_update = _cents(payment.monetary_update_amount, "monetary_update_amount", allow_zero=True)
    total = tax + other_entities + monetary_update
    if total >= 10**15:
        raise _InvalidField("total", "Total da GPS excede 15 posições em centavos.")
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"),
        _text(payment.our_number, 20, "our_number"),
        _text(payment.contributor_name, 30, "contributor_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue, contributor_code, contributor_id, "17", competence,
        f"{tax:015d}", f"{other_entities:015d}", f"{monetary_update:015d}", " " * 45, "0" * 10,
    )
    return detail, total


def _gare_sp_segment(payment: GareSpPayment, index: int, tax_code: str) -> tuple[str, int]:
    revenue_code = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    reference = _digits(payment.reference, 6, "reference", exact=True)
    if not "01" <= reference[:2] <= "12" or reference[2:] == "0000":
        raise _InvalidField("reference", "Informe uma referência MMAAAA com mês de 01 a 12 e ano diferente de 0000.")
    revenue = _cents(payment.revenue_amount, "revenue_amount")
    interest = _cents(payment.interest_amount, "interest_amount", allow_zero=True, integer_digits=12)
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    total = revenue + interest + penalty
    if total >= 10**15:
        raise _InvalidField("total", "Total da GARE-SP excede 15 posições em centavos.")
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"), _text(payment.our_number, 20, "our_number"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue_code, document_type, document, tax_code, _date_field(payment.due_date, "due_date"),
        _digits(payment.state_registration, 12, "state_registration"), _digits(payment.label_number, 13, "label_number"),
        reference, _digits(payment.installment_number, 13, "installment_number"),
        f"{revenue:015d}", f"{interest:014d}", f"{penalty:014d}", " ", "0" * 10,
    )
    return detail, total


def _darj_segment(payment: DarjPayment, index: int) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    registration = _digits(payment.state_registration, 8, "state_registration", exact=True)
    origin = _digits(payment.origin_document, 16, "origin_document")
    period = _digits(payment.period_or_installment, 6, "period_or_installment", exact=True)
    if not "01" <= period[:2] <= "12":
        raise _InvalidField("period_or_installment", "Informe o período MMAAAA com mês de 01 a 12.")
    principal = _cents(payment.principal_amount, "principal_amount")
    monetary_update = _cents(payment.monetary_update_amount, "monetary_update_amount", allow_zero=True)
    mora = _cents(payment.mora_amount, "mora_amount", allow_zero=True)
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True)
    total = principal + monetary_update + mora + penalty
    if total >= 10**15:
        raise _InvalidField("total", "Total do DARJ excede 15 posições em centavos.")
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"), _text(payment.our_number, 20, "our_number"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue, document_type, document, registration, origin,
        f"{principal:015d}", f"{monetary_update:015d}", f"{mora:015d}", f"{penalty:015d}",
        _date_field(payment.due_date, "due_date"), period, "0" * 10,
    )
    return detail, total


def _vehicle_tax_segment(
    payment: IpvaPayment | DpvatPayment | LicensingPayment, index: int, form: str,
) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    cents = _cents(payment.amount)
    withdrawal_option = (
        _text(payment.withdrawal_option, 1, "withdrawal_option") if isinstance(payment, LicensingPayment) else ""
    )
    detail = _record(
        "00100013", f"{index:05d}", "N000",
        _text(payment.payer_reference, 20, "payer_reference"), _text(payment.our_number, 20, "our_number"),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{cents:015d}",
        revenue, document_type, document, form, _digits(payment.exercise, 4, "exercise", exact=True),
        _digits(payment.renavam, 9, "renavam"), _text(payment.state, 2, "state"),
        _digits(payment.municipality, 5, "municipality"), _text(payment.plate, 7, "plate"),
        _text(payment.payment_option, 1, "payment_option") if isinstance(payment, IpvaPayment) else "5",
        withdrawal_option, _digits(payment.new_renavam, 12, "new_renavam"),
        # A posição 230 completa a reserva antes das ocorrências nas posições 231 a 240.
        " " * (55 - len(withdrawal_option)), " ", "0" * 10,
    )
    return detail, cents


def _build(remittance: PaymentRemittance) -> bytes:
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    if not isinstance(remittance.test_mode, bool):
        raise _InvalidField("test_mode", "O modo de teste deve ser booleano.")
    if not isinstance(remittance.payments, tuple) or not 1 <= len(remittance.payments) <= 99999:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 99999 pagamentos.")
    company_fields = _company_fields(remittance)
    header = _record(
        "00100000", " " * 9, company_fields, "BANCO DO BRASIL".ljust(30),
        " " * 10, "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "003", "0" * 5, " " * 54, "0" * 15,
    )
    first_payment = remittance.payments[0]
    if isinstance(first_payment, BoletoPayment):
        if len(remittance.payments) * 2 > 99999:
            raise _InvalidField("payments", "O lote de boletos excede 99999 registros de detalhe.")
        batch_type, batch_service, batch_method = BoletoPayment, "98", "31"
    elif isinstance(first_payment, DarfPayment):
        batch_type, batch_service, batch_method = DarfPayment, "98", "16"
    elif isinstance(first_payment, DarfSimplesPayment):
        batch_type, batch_service, batch_method = DarfSimplesPayment, "98", "18"
    elif isinstance(first_payment, DarjPayment):
        batch_type, batch_service, batch_method = DarjPayment, "98", "21"
    elif isinstance(first_payment, DpvatPayment):
        batch_type, batch_service, batch_method = DpvatPayment, "98", "27"
    elif isinstance(first_payment, IpvaPayment):
        batch_type, batch_service, batch_method = IpvaPayment, "98", "25"
    elif isinstance(first_payment, LicensingPayment):
        batch_type, batch_service, batch_method = LicensingPayment, "98", "26"
    elif isinstance(first_payment, GpsPayment):
        batch_type, batch_service, batch_method = GpsPayment, "98", "17"
    elif isinstance(first_payment, GareSpPayment):
        batch_type, batch_service, batch_method = GareSpPayment, "98", ""
    else:
        batch_type, batch_service, batch_method = AccountPayment, "20", ""
    details = []
    total = 0
    for index, payment in enumerate(remittance.payments, start=1):
        if not isinstance(
            payment,
            (AccountPayment, BoletoPayment, DarfPayment, DarfSimplesPayment, DarjPayment, DpvatPayment,
             GareSpPayment, GpsPayment, IpvaPayment, LicensingPayment),
        ):
            raise _InvalidField("payments", f"Pagamento {index} ausente ou inválido.")
        reference = payment.reference if isinstance(payment, AccountPayment) else payment.payer_reference
        try:
            if not isinstance(payment, batch_type):
                if batch_type is LicensingPayment or isinstance(payment, LicensingPayment):
                    if isinstance(first_payment, LicensingPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias de licenciamento exigem um lote exclusivo.")
                if batch_type is DpvatPayment or isinstance(payment, DpvatPayment):
                    if isinstance(first_payment, DpvatPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias DPVAT exigem um lote exclusivo.")
                if batch_type is IpvaPayment or isinstance(payment, IpvaPayment):
                    if isinstance(first_payment, IpvaPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias IPVA exigem um lote exclusivo.")
                if batch_type is DarjPayment or isinstance(payment, DarjPayment):
                    if isinstance(first_payment, DarjPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias DARJ exigem um lote exclusivo.")
                if isinstance(payment, GareSpPayment) or batch_type is GareSpPayment:
                    raise _InvalidField("payments", "Guias GARE-SP exigem um lote exclusivo.")
                if isinstance(payment, DarfSimplesPayment) or batch_type is DarfSimplesPayment:
                    raise _InvalidField("payments", "Guias de DARF Simples exigem um lote exclusivo.")
                if isinstance(payment, GpsPayment) or batch_type is GpsPayment:
                    raise _InvalidField("payments", "Guias GPS exigem um lote exclusivo.")
                if isinstance(payment, DarfPayment) or batch_type is DarfPayment:
                    raise _InvalidField("payments", "DARFs exigem um lote exclusivo.")
                raise _InvalidField("payments", "Boletos e pagamentos em conta exigem lotes distintos.")
            if isinstance(payment, BoletoPayment):
                detail, parties, cents = _boleto_segments(payment, len(details) + 1)
                details.extend((detail, parties))
            elif isinstance(payment, DarfPayment):
                detail, cents = _darf_segment(payment, index)
                details.append(detail)
            elif isinstance(payment, DarfSimplesPayment):
                detail, cents = _darf_simples_segment(payment, index)
                details.append(detail)
            elif isinstance(payment, DarjPayment):
                detail, cents = _darj_segment(payment, index)
                details.append(detail)
            elif isinstance(payment, (IpvaPayment, DpvatPayment, LicensingPayment)):
                detail, cents = _vehicle_tax_segment(payment, index, batch_method)
                details.append(detail)
            elif isinstance(payment, GpsPayment):
                detail, cents = _gps_segment(payment, index)
                details.append(detail)
            elif isinstance(payment, GareSpPayment):
                tax_type = payment.tax_type
                if not isinstance(tax_type, str) or tax_type not in _GARE_SP_TAX_CODES:
                    raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para GARE-SP.")
                tax_code = _GARE_SP_TAX_CODES[tax_type]
                if batch_method and tax_code != batch_method:
                    raise _InvalidField("payments", "Guias GARE-SP de tributos diferentes exigem lotes distintos.")
                batch_method = tax_code
                detail, cents = _gare_sp_segment(payment, index, tax_code)
                details.append(detail)
            else:
                detail, cents, method = _segment(payment, index)
                if batch_method and method != batch_method:
                    raise _InvalidField("transfer_method", "Crédito interno e TED/DOC exigem lotes distintos.")
                batch_method = method
                details.append(detail)
        except _InvalidField as error:
            error.reference = reference
            raise
        total += cents
    if total >= 10**18:
        raise _InvalidField("total", "Total do lote excede 18 posições em centavos.")
    count = len(details)
    batch_header = _record(
        "00100011C", batch_service, batch_method, "003 ", company_fields,
        " " * 70, "0" * 5, " " * 35, "0" * 8, " " * 10, "0" * 10,
    )
    batch_trailer = _record(
        "00100015", " " * 9, f"{count + 2:06d}", f"{total:018d}",
        "0" * 24, " " * 165, "0" * 10,
    )
    trailer = _record(
        "00199999", " " * 9, "000001", f"{count + 4:06d}", "000000", " " * 205,
    )
    return "\r\n".join((header, batch_header, *details, batch_trailer, trailer, "")).encode("ascii")


def generate(remittance: PaymentRemittance | None) -> GenerationResult:
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
        return GenerationResult(content=_build(remittance))
    except _InvalidField as error:
        return GenerationResult(errors=(
            Diagnostic("invalid_field", str(error), error.field, error.reference),
        ))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
