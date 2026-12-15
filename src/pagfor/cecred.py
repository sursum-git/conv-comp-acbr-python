"""Remessa CECRED (Ailos) CNAB 240, arquivo 088 e lote 045."""

from datetime import datetime
from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _account_or_boleto_details, _conventional_boleto, _identified_party
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, IdentifiedParty, PaymentRemittance,
)


_BANK = "085"
_MAX_DETAILS = 99999


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
    if account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem CECRED (085).")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado da conta da empresa deve ficar em branco.")
    return "".join((
        _registration(company.tax_id), _identifier(company.agreement_code, 20, "agreement_code"),
        _account(account, None, allow_blank_branch_digit=True), _text(company.name, 30, "name"),
    ))


def _segments(payment: AccountPayment, sequence: int) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, _BANK)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    if payment.transfer_method == "TED":
        form = "41"

    cents = _cents(payment.amount)
    if payment.transfer_method == "DOC" and cents >= 500000:
        raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
    combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
    detail = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", payment.clearing_house_code, destination,
        _account(account, combined_digit, allow_blank_branch_digit=True), _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 194, "0" * 14,
    )
    return detail, identification, form, cents


def _boleto(
    payment: BoletoPayment, sequence: int, *, final_payer: IdentifiedParty, dda: bool,
) -> tuple[list[str], str, int]:
    records, form, cents = _conventional_boleto(payment, sequence, _BANK, j52_movement="00")
    if dda or payment.dda_linked:
        records.append(_record(
            _BANK, "00013", f"{sequence + 2:05d}", "J 0053",
            _identified_party(final_payer, "company"), _identified_party(payment.payer, "payer"), " " * 109,
        ))
    return records, form, cents


def _validate_detail_limit(payments: tuple[object, ...], j53_count: int) -> None:
    if 2 * len(payments) + j53_count <= _MAX_DETAILS:
        return

    # Preserve o diagnóstico de modalidade sem serializar um prefixo que também pode exceder o limite.
    modality = BoletoPayment if isinstance(payments[0], BoletoPayment) else AccountPayment
    for payment in payments:
        if isinstance(payment, modality):
            continue
        if isinstance(payment, BoletoPayment):
            error = _InvalidField("payments", "Separe os boletos em um lote próprio.")
            error.reference = payment.payer_reference
        elif isinstance(payment, AccountPayment):
            error = _InvalidField("payments", "Separe os pagamentos em conta em um lote próprio.")
            error.reference = payment.reference
        else:
            error = _InvalidField("payments", "Informe um tipo de pagamento aceito pelo lote.")
        raise error
    raise _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")


def _build(remittance: PaymentRemittance | None, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute CECRED não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if type(dda) is not bool:
        raise _InvalidField("dda", "Informe um booleano para o vínculo DDA.")
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= _MAX_DETAILS // 2:
        limit = _MAX_DETAILS // (3 if dda else 2)
        raise _InvalidField("payments", f"Informe um lote com 1 a {limit} pagamentos.")
    if dda and not isinstance(payments[0], BoletoPayment):
        raise _InvalidField("payments", "O vínculo DDA exige um lote de boletos.")

    j53_count = 0
    for payment in payments:
        if not isinstance(payment, BoletoPayment):
            continue
        if type(payment.dda_linked) is not bool:
            error = _InvalidField("dda_linked", "Informe um booleano para o vínculo DDA.")
            error.reference = payment.payer_reference
            raise error
        j53_count += dda or payment.dda_linked
    _validate_detail_limit(payments, j53_count)

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "088", "01600", " " * 69,
    )
    final_payer = IdentifiedParty(remittance.company.name, remittance.company.tax_id)
    serialize_boleto = partial(_boleto, final_payer=final_payer, dda=dda)
    details, batch_form, total = _account_or_boleto_details(payments, _segments, serialize_boleto)
    batch = _record(
        _BANK, "00011C20", batch_form, "045 ", company, " " * 110, "00000000", " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


class CecredPagForGenerator:
    """Gera um lote CECRED de pagamentos em conta ou de boletos."""

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False) -> GenerationResult:
        """Gera J53 por boleto com dda_linked=True ou para todos os boletos com dda=True."""
        try:
            return GenerationResult(content=_build(remittance, dda))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
