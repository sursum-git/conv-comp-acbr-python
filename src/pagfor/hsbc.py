"""Pagamentos a fornecedores no leiaute legado HSBC 020 do ACBr."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _cents, _check_digit, _date_field, _digits, _identifier,
    _record, _registration, _text, _transfer,
)
from ._cnab240_boleto import _conventional_complement, _j52_segments, _reject_unsupported_dda
from ._cnab240_federal_tax import (
    _acbr_tax_batch_details, _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_supplier import _append_acbr_supplier_segment_c, _prepare_acbr_supplier_segment_c
from ._cnab240_unit_batches import _generate_unit_batches
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, PaymentRemittance,
)


_BANK = "269"  # BancoToStr(pagHSBC) em ACBrPagForConversao.


def _account_fields(account: BankAccount) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    return "".join((_digits(account.branch_number, 5, "branch_number"), " ",
                    _digits(account.account_number, 12, "account_number"), _check_digit(account.account_digit, "account_digit"), " "))


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    if company.bank_account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem HSBC (269).")
    return "".join((_registration(company.tax_id), _identifier(company.agreement_code, 20, "agreement_code"),
                    account, _text(company.name, 30, "name")))


def _account_details(payment: AccountPayment, seq: int) -> tuple[list[str], str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = _account_fields(beneficiary.bank_account)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, _BANK)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    amount = _cents(payment.amount, integer_digits=11)
    if payment.transfer_method == "DOC" and amount >= 500000:
        raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "O segmento B HSBC não possui campo ISPB.")
    a = _record(
        _BANK, "00013", f"{seq:05d}", "A000", payment.clearing_house_code, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 16, "reference"), " " * 4,
        _date_field(payment.payment_date, "payment_date"), "R$ ", " " * 17, f"{amount:013d}", "N",
        " " * 82, doc, ted, " " * 5, "0", " " * 10,
    )
    b = _record(
        _BANK, "00013", f"{seq + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "00000000", " " * 115,
    )
    return [a, b], form, amount


def _boleto_details(payment: BoletoPayment, seq: int) -> tuple[list[str], str, int]:
    _reject_unsupported_dda(payment, "HSBC")
    for field in ("pix_key", "pix_txid"):
        if getattr(payment, field) is not None:
            raise _InvalidField(field, "O adaptador legado HSBC aceita apenas o boleto convencional.")
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    title = _cents(payment.title_amount, "title_amount", integer_digits=11)
    discount = _cents(payment.discount, "discount", allow_zero=True, integer_digits=11)
    addition = _cents(payment.addition, "addition", allow_zero=True, integer_digits=11)
    amount = _cents(payment.payment_amount, "payment_amount", integer_digits=11)
    j = _record(
        _BANK, "00013", f"{seq:05d}", "J000", barcode, _text(payment.beneficiary_name, 30, "beneficiary_name"),
        _date_field(payment.due_date, "due_date"), f"  {title:013d}  {discount:013d}  {addition:013d}",
        _date_field(payment.payment_date, "payment_date"), f"  {amount:013d}  ", "0" * 13,
        _identifier(payment.payer_reference, 20, "payer_reference"), " " * 22, "N", " " * 15,
    )
    complement = _conventional_complement(payment.sacador_avalista)
    return [j, *_j52_segments(payment, seq + 1, _BANK, (complement,))], "30" if barcode.startswith(_BANK) else "31", amount


def _concession_detail(payment: ConcessionPayment, seq: int) -> tuple[list[str], str, int]:
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if not barcode.startswith("8"):
        raise _InvalidField("barcode", "O código de barras de arrecadação deve iniciar com 8.")
    amount = _cents(payment.payment_amount, "payment_amount")
    our_number = " " * 19 if payment.our_number == "" else _identifier(payment.our_number, 19, "our_number")
    o = _record(
        _BANK, "00013", f"{seq:05d}", "O000", barcode, _identifier(payment.concessionaire_name, 30, "concessionaire_name"),
        _date_field(payment.due_date, "due_date"), _date_field(payment.payment_date, "payment_date"),
        f"{amount:015d}", _identifier(payment.payer_reference, 20, "payer_reference"), our_number, "N", " " * 78,
    )
    return [o], "13", amount


def _build(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute legado HSBC não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote de pagamentos.")
    prepared_segment_c = _prepare_acbr_supplier_segment_c(
        payments, name="HSBC", supported=True, direct_account_only=True,
    )
    payments = tuple(payment for payment, _retentions in prepared_segment_c)
    first = payments[0]
    serializers = {AccountPayment: _account_details, BoletoPayment: _boleto_details, ConcessionPayment: _concession_detail}
    serialize = serializers.get(type(first))
    if serialize is None:
        raise _InvalidField("payments", "Tipo de pagamento não suportado no lote HSBC.")
    maximum = 99999 if isinstance(first, ConcessionPayment) else 49999
    if len(payments) > maximum:
        raise _InvalidField("payments", f"O lote admite até {maximum} pagamentos desta modalidade.")

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "HSBC BANCO DE INVESTIMENTO".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), f"{remittance.sequence:06d}",
        "02001600CPGY2K", " " * 63,
    )
    details = []
    batch_form = None
    total = 0
    for index, payment in enumerate(payments):
        try:
            if type(payment) is not type(first):
                raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
            if isinstance(payment, AccountPayment) and payment.transfer_method != first.transfer_method:
                raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
            sequence = len(details) + 1
            records, form, amount = serialize(payment, sequence)
            if isinstance(payment, AccountPayment):
                records = _append_acbr_supplier_segment_c(
                    records, _BANK, sequence, prepared_segment_c[index][1],
                )
            if batch_form is not None and form != batch_form:
                raise _InvalidField("barcode", "Separe boletos próprios e de outros bancos em lotes distintos.")
        except _InvalidField as error:
            error.reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
            raise
        details.extend(records)
        batch_form = form
        total += amount
    if total >= 10**15:
        raise _InvalidField("total", "Total do lote HSBC excede 15 posições em centavos.")
    batch = _record(
        _BANK, "00011C20", batch_form, "020 ", company, " " * 70, "00000", " " * 35, "00000000  S", " " * 17,
    )
    subtotal = _record(_BANK, "00015", " " * 9, f"{len(details) + 2:06d}   {total:015d}", " " * 199)
    trailer = _record(_BANK, "99999", " " * 9, "000001", f"{len(details) + 4:06d}", " " * 211)
    return "\r\n".join((header, batch, *details, subtotal, trailer, "")).encode("ascii")


def _build_acbr_tax(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute legado HSBC não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = _require_acbr_tax_payments(
        remittance.payments, mixed_message="Separe os tributos de compatibilidade ACBr em um lote próprio.",
    )

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "HSBC BANCO DE INVESTIMENTO".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), f"{remittance.sequence:06d}",
        "02001600CPGY2K", " " * 63,
    )
    details, batch_form, total = _acbr_tax_batch_details(
        payments, _BANK, mixed_message="Informe um único tipo de tributo por lote HSBC.",
    )
    if total >= 10**15:
        raise _InvalidField("total", "Total do lote HSBC excede 15 posições em centavos.")
    batch = _record(
        _BANK, "00011C22", batch_form, "020 ", company, " " * 70, "00000", " " * 35, "00000000  S", " " * 17,
    )
    subtotal = _record(_BANK, "00015", " " * 9, f"{len(details) + 2:06d}   {total:015d}", " " * 199)
    trailer = _record(_BANK, "99999", " " * 9, "000001", f"{len(details) + 4:06d}", " " * 211)
    return "\r\n".join((header, batch, *details, subtotal, trailer, "")).encode("ascii")


def _build_acbr_darj(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute legado HSBC não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = _require_acbr_darj_payments(
        remittance.payments, mixed_message="Informe DARJ exclusivamente no lote HSBC.",
    )

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "HSBC BANCO DE INVESTIMENTO".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), f"{remittance.sequence:06d}",
        "02001600CPGY2K", " " * 63,
    )
    details, batch_form, total = _acbr_darj_batch_details(
        payments, _BANK, mixed_message="Informe DARJ exclusivamente no lote HSBC.",
    )
    if total >= 10**15:
        raise _InvalidField("total", "Total do lote HSBC excede 15 posições em centavos.")
    batch = _record(
        _BANK, "00011C22", batch_form, "020 ", company, " " * 70, "00000", " " * 35, "00000000  S", " " * 17,
    )
    subtotal = _record(_BANK, "00015", " " * 9, f"{len(details) + 2:06d}   {total:015d}", " " * 199)
    trailer = _record(_BANK, "99999", " " * 9, "000001", f"{len(details) + 4:06d}", " " * 211)
    return "\r\n".join((header, batch, *details, subtotal, trailer, "")).encode("ascii")


class HsbcPagForGenerator:
    """Gera um lote de fornecedores ou DARJ no leiaute HSBC 020."""

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        batch_options: tuple[dict[str, object], ...] | None = None,
    ) -> GenerationResult:
        """Reúne lotes HSBC legados validados individualmente no mesmo arquivo."""
        return _generate_unit_batches(
            remittances, batch_options, generate=self.generate, bank=_BANK, name="HSBC",
            allowed=frozenset({"tax_profile", "darj_profile"}),
        )

    def generate(
        self, remittance: PaymentRemittance | None, *, tax_profile: str | None = None,
        darj_profile: str | None = None,
    ) -> GenerationResult:
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if tax and darj:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile",
            ),))
        try:
            build = _build_acbr_tax if tax else _build_acbr_darj if darj else _build
            return GenerationResult(content=build(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
