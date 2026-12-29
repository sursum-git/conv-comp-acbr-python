"""Lote de fornecedores com pagamentos em conta, boletos e concessionárias."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _require_account_representation,
    _tax_id_alphanumeric, _text, _transfer, _zero_padded_reference,
)
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from .diagnostics import Diagnostic, GenerationResult
from ._cnab240_federal_tax import (
    _acbr_federal_tax_batch_details, _acbr_tax_batch_details,
    _require_acbr_federal_tax_payments, _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_segment_c import _segment_c
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment, AccountPayment, BankAccount,
    Beneficiary, BoletoPayment, Cnab240Retention, Company, ConcessionPayment, PaymentRemittance,
    PixTransferPayment, PostalAddress,
)


_ACBR_CONCESSION_COMPATIBILITY_PROFILE = "acbr_compatibility"
_ACBR_SERVICE_CODES = (
    "01", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "20", "22",
    "23", "25", "26", "29", "30", "32", "33", "34", "40", "41", "50", "60", "70", "75", "77", "80",
    "90", "98", "  ",
)
_ACBR_FORM_CODES = (
    "01", "02", "03", "04", "05", "06", "07", "10", "11", "13", "16", "17", "18", "19", "20", "21",
    "22", "23", "24", "25", "26", "27", "30", "31", "32", "33", "35", "40", "41", "43", "44", "50",
    "60", "70", "71", "72", "73", "91", "45", "47", "  ",
)


@dataclass(frozen=True, slots=True)
class _AcbrConcessionCompatibilityOptions:
    service: str
    form: str
    debit_indicator: str


def _account_fields(account: BankAccount) -> str:
    combined_digit = account.branch_account_digit
    return _account(account, None if combined_digit == " " else combined_digit, allow_blank_branch_digit=True)


def _account_detail(
    payment: AccountPayment, sequence: int, layout: "_SupplierBatch",
) -> tuple[str, Beneficiary, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, layout.bank, ted_chambers=layout.ted_chambers)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    if payment.transfer_method == "TED":
        form = layout.ted_form
    layout.validate_account_payment(payment, form)

    cents = _cents(payment.amount)
    if payment.transfer_method == "DOC" and cents >= 500000:
        raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
    detail = _record(
        layout.bank, "00013", f"{sequence:05d}", "A000", payment.clearing_house_code, destination,
        _account_fields(account), _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )
    return detail, beneficiary, form, cents


def _neutral_account_segment_b(
    payment: AccountPayment, beneficiary: Beneficiary, sequence: int, layout: "_SupplierBatch", form: str,
) -> str:
    return _record(
        layout.bank, "00013", f"{sequence + 1:05d}", "B   ", layout.registration_fn(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "00000000", "  ", "0" * 83, " " * 15, layout.segment_b_tail(payment, form),
    )


def _account_segments(payment: AccountPayment, sequence: int, layout: "_SupplierBatch") -> tuple[str, str, str, int]:
    detail, beneficiary, form, cents = _account_detail(payment, sequence, layout)
    return detail, _neutral_account_segment_b(payment, beneficiary, sequence, layout, form), form, cents


def _acbr_supplier_segment_b_optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _acbr_supplier_segment_b_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str]:
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço do segmento B de compatibilidade ACBr.")
    postal_code = "0" * 8 if address.postal_code == "" else _digits(address.postal_code, 8, "address.postal_code")
    return (
        _acbr_supplier_segment_b_optional_text(address.street, 30, "address.street"),
        _zero_padded_reference(address.number, 5, "address.number"),
        _acbr_supplier_segment_b_optional_text(address.complement, 15, "address.complement"),
        _acbr_supplier_segment_b_optional_text(address.neighborhood, 15, "address.neighborhood"),
        _acbr_supplier_segment_b_optional_text(address.city, 20, "address.city"),
        postal_code,
        _acbr_supplier_segment_b_optional_text(address.state, 2, "address.state"),
    )


def _acbr_supplier_segment_b_amount(value, field: str) -> str:
    return f"{_cents(value, field, allow_zero=True, integer_digits=13):015d}"


def _acbr_supplier_segment_b_government_unit(value: int) -> str:
    if type(value) is not int or not 0 <= value < 1_000_000:
        raise _InvalidField("government_unit_code", "Informe um inteiro de até 6 posições.")
    return f"{value:06d}"


def _acbr_supplier_segment_b_record(
    segment: AcbrSupplierSegmentB, sequence: int, layout: "_SupplierBatch", form: str,
    *, registration_fn: Callable[[str], str] = _registration,
) -> str:
    if not isinstance(segment, AcbrSupplierSegmentB):
        raise _InvalidField("segments_b", "Informe um segmento B de compatibilidade ACBr válido.")
    street, number, complement, neighborhood, city, postal_code, state = _acbr_supplier_segment_b_address(segment.address)
    due_date = "0" * 8 if segment.due_date is None else _date_field(segment.due_date, "due_date")
    document = " " * 15 if segment.document_code == "" else _identifier(segment.document_code, 15, "document_code")
    government_unit = _acbr_supplier_segment_b_government_unit(segment.government_unit_code)
    return _record(
        layout.bank, "00013", f"{sequence:05d}", "B   ", registration_fn(segment.tax_id),
        street, number, complement, neighborhood, city, postal_code, state, due_date,
        _acbr_supplier_segment_b_amount(segment.amount, "amount"),
        _acbr_supplier_segment_b_amount(segment.abatement, "abatement"),
        _acbr_supplier_segment_b_amount(segment.discount, "discount"),
        _acbr_supplier_segment_b_amount(segment.interest, "interest"),
        _acbr_supplier_segment_b_amount(segment.penalty, "penalty"),
        document, layout.acbr_supplier_segment_b_tail(segment, form, government_unit),
    )


def _acbr_supplier_segment_b_records(
    segments_b: tuple[AcbrSupplierSegmentB, ...], sequence: int, layout: "_SupplierBatch", form: str,
) -> tuple[str, ...]:
    return tuple(
        _acbr_supplier_segment_b_record(segment, sequence + 1 + offset, layout, form,
                                        registration_fn=layout.registration_fn)
        for offset, segment in enumerate(segments_b)
    )


def _payment_reference(payment: object) -> str | None:
    return getattr(payment, "reference", getattr(payment, "payer_reference", None))


def _supplier_document_warnings(
    remittance: PaymentRemittance, *, registration_fn: Callable[[str], str] = _registration,
) -> tuple[Diagnostic, ...]:
    """Avisa quando o B escolhido não contém a inscrição informada no pagamento."""
    warnings = []
    for entry in remittance.payments:
        if isinstance(entry, AcbrSupplierSegmentCPayment):
            entry = entry.payment
        if not isinstance(entry, AcbrSupplierSegmentBPayment):
            continue
        payment = entry.payment
        try:
            registration = registration_fn(payment.beneficiary.tax_id)
            transmitted = any(registration_fn(segment.tax_id) == registration for segment in entry.segments_b)
        except _InvalidField:
            # O A não contém inscrição e o B pode ter sido omitido; não mudamos
            # o contrato de geração que já aceitava esse caso.
            transmitted = False
        if not transmitted:
            warnings.append(Diagnostic(
                "beneficiary_document_not_transmitted",
                "O CPF/CNPJ do favorecido não consta em nenhum segmento B do pagamento.",
                "tax_id", payment.reference,
            ))
    return tuple(warnings)


def _segment_c_payment(entry: object) -> object:
    return entry.payment if isinstance(entry, AcbrSupplierSegmentBPayment) else entry


def _unpack_acbr_supplier_segment_c(
    entry: object, *, name: str, supported: bool,
) -> tuple[object, tuple[Cnab240Retention, ...]]:
    if not isinstance(entry, AcbrSupplierSegmentCPayment):
        return entry, ()
    payment = entry.payment
    base = _segment_c_payment(payment)
    reference = _payment_reference(base)
    if not supported:
        error = _InvalidField("payments", f"O lote {name} não aceita segmento C de compatibilidade ACBr.")
        error.reference = reference
        raise error
    if not isinstance(base, AccountPayment):
        error = _InvalidField("payment", "O segmento C de compatibilidade ACBr exige um pagamento em conta.")
        error.reference = reference
        raise error
    retentions = entry.retentions
    if (not isinstance(retentions, tuple) or not retentions
            or not all(isinstance(retention, Cnab240Retention) for retention in retentions)):
        error = _InvalidField("retentions", "Informe uma tupla não vazia de retenções CNAB 240.")
        error.reference = reference
        raise error
    return payment, retentions


def _prepare_acbr_supplier_segment_c(
    entries: tuple[object, ...], *, name: str, supported: bool, direct_account_only: bool = False,
) -> tuple[tuple[object, tuple[Cnab240Retention, ...]], ...]:
    """Desempacota o C e antecipa as restrições físicas dos perfis A/B/C."""
    prepared = tuple(
        _unpack_acbr_supplier_segment_c(entry, name=name, supported=supported)
        for entry in entries
    )
    if direct_account_only:
        for payment, retentions in prepared:
            if retentions and isinstance(payment, AcbrSupplierSegmentBPayment):
                error = _InvalidField("payment", f"O segmento C {name} aceita somente o AccountPayment interno.")
                error.reference = _payment_reference(payment.payment)
                raise error
    if any(retentions for _payment, retentions in prepared):
        _preflight_acbr_supplier_details(tuple(
            (payment, None, retentions) for payment, retentions in prepared
        ))
    return prepared


def _unpack_acbr_supplier_payment(
    entry: object, layout: "_SupplierBatch",
) -> tuple[object, tuple[AcbrSupplierSegmentB, ...] | None, tuple[Cnab240Retention, ...]]:
    payment, retentions = _unpack_acbr_supplier_segment_c(
        entry, name=layout.name, supported=layout.acbr_supplier_segment_c,
    )
    payment, segments_b = _unpack_acbr_supplier_segment_b(payment, layout)
    return payment, segments_b, retentions


def _unpack_acbr_supplier_segment_b(
    entry: object, layout: "_SupplierBatch",
) -> tuple[object, tuple[AcbrSupplierSegmentB, ...] | None]:
    if not isinstance(entry, AcbrSupplierSegmentBPayment):
        return entry, None
    payment, segments_b = entry.payment, entry.segments_b
    if not layout.acbr_supplier_segment_b:
        error = _InvalidField("payments", f"O lote {layout.name} não aceita segmento B rico de compatibilidade ACBr.")
        error.reference = _payment_reference(payment)
        raise error
    if not isinstance(payment, AccountPayment):
        error = _InvalidField("payment", "O segmento B de compatibilidade ACBr exige um pagamento em conta.")
        error.reference = _payment_reference(payment)
        raise error
    if not isinstance(segments_b, tuple) or not all(isinstance(segment, AcbrSupplierSegmentB) for segment in segments_b):
        error = _InvalidField("segments_b", "Informe uma tupla de segmentos B de compatibilidade ACBr.")
        error.reference = payment.reference
        raise error
    return payment, segments_b


def _preflight_acbr_supplier_details(
    prepared: tuple[tuple[object, tuple[AcbrSupplierSegmentB, ...] | None, tuple[Cnab240Retention, ...]], ...],
) -> None:
    details = sum(
        1 + (1 if segments_b is None else len(segments_b)) + len(retentions)
        for payment, segments_b, retentions in prepared if isinstance(payment, AccountPayment)
    )
    if details > 99999:
        raise _InvalidField("payments", "Os segmentos A/B/C não podem ultrapassar 99999 detalhes físicos.")


def _append_acbr_supplier_segment_c(
    records: tuple[str, ...], bank: str, sequence: int, retentions: tuple[Cnab240Retention, ...],
) -> tuple[str, ...]:
    return (*records, *(
        _segment_c(bank, 1, sequence + len(records) + offset, retention)
        for offset, retention in enumerate(retentions)
    ))


def _concession_segment(
    payment: ConcessionPayment, sequence: int, bank: str, *,
    payer_reference: str | None = None, our_number: str | None = None, occurrences: str = " " * 10,
    movement: str = "000",
) -> tuple[str, int]:
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if not barcode.startswith("8"):
        raise _InvalidField("barcode", "O código de barras de arrecadação deve iniciar com 8.")
    cents = _cents(payment.payment_amount, "payment_amount")
    if our_number is None:
        our_number = " " * 20 if payment.our_number == "" else _identifier(payment.our_number, 20, "our_number")
    if payer_reference is None:
        payer_reference = _identifier(payment.payer_reference, 20, "payer_reference")
    detail = _record(
        bank, "00013", f"{sequence:05d}", "O", movement, barcode,
        _text(payment.concessionaire_name, 30, "concessionaire_name"),
        _date_field(payment.due_date, "due_date"), _date_field(payment.payment_date, "payment_date"),
        f"{cents:015d}", payer_reference, our_number, " " * 68, occurrences,
    )
    return detail, cents


@dataclass(frozen=True, slots=True)
class _SupplierBatch:
    bank: str
    name: str
    file_version: str
    batch_version: str
    debit_indicator: str
    ted_form: str
    ted_chambers: tuple[str, ...] = ("018",)
    boleto_segments: Callable[[BoletoPayment, int], tuple[list[str], str, int]] | None = None
    pix_detail_count: int = 2
    allow_empty_agreement: bool = False
    allow_concession: bool = False
    pix_segments: Callable[[PixTransferPayment, int], tuple[tuple[str, str], str, int]] | None = None
    service: str = "20"
    concession_form: str = "11"
    concession_only: bool = False
    acbr_tax_only: bool = False
    acbr_federal_tax_only: bool = False
    acbr_darj_only: bool = False
    compatibility_debit_indicators: tuple[str, ...] = ()
    acbr_supplier_segment_b: bool = False
    acbr_supplier_segment_c: bool = False
    registration_fn: Callable[[str], str] = _registration

    finish_file = staticmethod(_finish_transfer_file)

    def company_fields(self, company: Company) -> str:
        if not isinstance(company, Company):
            raise _InvalidField("company", "Informe a empresa.")
        account = company.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
        if account.bank_code != self.bank:
            raise _InvalidField("bank_code", f"Informe uma conta de origem {self.name} ({self.bank}).")
        return "".join((
            self.registration_and_agreement(company),
            self.origin_account_fields(account), _text(company.name, 30, "name"),
        ))

    def registration_and_agreement(self, company: Company) -> str:
        agreement = company.agreement_code
        agreement_field = (" " * 20 if self.allow_empty_agreement and agreement == ""
                           else _identifier(agreement, 20, "agreement_code"))
        return self.registration_fn(company.tax_id) + agreement_field

    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        return _account_fields(account)

    @staticmethod
    def validate_account_payment(payment: AccountPayment, form: str) -> None:
        _require_account_representation(payment.beneficiary.bank_account, allowed_types=(None, "01"))
        if payment.ispb is not None:
            raise _InvalidField("ispb", "Este perfil de pagamento em conta não transmite ISPB.")

    @staticmethod
    def validate_account_segments(payment: AccountPayment, segments: tuple[AcbrSupplierSegmentB, ...]) -> None:
        pass

    @staticmethod
    def segment_b_tail(payment: AccountPayment, form: str) -> str:
        return "0" * 7 + " " * 8

    @staticmethod
    def acbr_supplier_segment_b_tail(
        segment: AcbrSupplierSegmentB, form: str, government_unit: str,
    ) -> str:
        return "0" + government_unit + " " * 8

    def batch_fields(self, form: str) -> tuple[str, str]:
        return self.batch_version, self.debit_indicator

    def _build(self, remittance: PaymentRemittance | None, dda: bool) -> bytes:
        # O módulo de boletos reutiliza o segmento O deste módulo.
        from ._cnab240_boleto import _append_j53, _preflight_dda

        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa.")
        if remittance.test_mode is not False:
            raise _InvalidField("test_mode", f"O leiaute {self.name} não identifica o ambiente de teste.")
        if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
            raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
        generated = remittance.generated_at
        if not isinstance(generated, datetime):
            raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
        payments = remittance.payments
        prepared = (
            tuple(_unpack_acbr_supplier_payment(payment, self) for payment in payments)
            if isinstance(payments, tuple) and payments else ()
        )
        first_payment = prepared[0][0] if prepared else None
        if self.acbr_tax_only or self.acbr_federal_tax_only or self.acbr_darj_only:
            if dda:
                raise _InvalidField("dda", "O perfil tributário de compatibilidade ACBr não usa DDA.")
            if self.acbr_darj_only:
                payments = _require_acbr_darj_payments(
                    payments, mixed_message=f"O perfil {self.name} aceita somente DARJ de compatibilidade ACBr.",
                )
            elif self.acbr_federal_tax_only:
                payments = _require_acbr_federal_tax_payments(
                    payments, mixed_message=f"O perfil {self.name} aceita somente tributos federais de compatibilidade ACBr.",
                )
            else:
                payments = _require_acbr_tax_payments(
                    payments, mixed_message=f"O perfil {self.name} aceita somente tributos de compatibilidade ACBr.",
                )
            prepared = tuple((payment, None, ()) for payment in payments)
            first_payment = prepared[0][0]
        elif self.concession_only:
            if not isinstance(payments, tuple) or not 1 <= len(payments) <= 99999:
                raise _InvalidField("payments", "O lote de concessionárias admite até 99999 pagamentos.")
            for payment, _segments_b, _retentions in prepared:
                if not isinstance(payment, ConcessionPayment):
                    error = _InvalidField("payments", f"O perfil {self.name} aceita somente contas de arrecadação.")
                    error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
                    raise error
        elif self.allow_concession and isinstance(first_payment, ConcessionPayment):
            if len(payments) > 99999:
                raise _InvalidField("payments", "O lote de concessionárias admite até 99999 pagamentos.")
        elif not isinstance(payments, tuple) or not 1 <= len(payments) <= 49999:
            description = "pagamentos" if self.boleto_segments else "pagamentos em conta"
            raise _InvalidField("payments", f"Informe um lote com 1 a 49999 {description}.")

        if not self.acbr_tax_only and not self.acbr_federal_tax_only and not self.acbr_darj_only:
            _preflight_dda(
                tuple(payment for payment, _segments_b, _retentions in prepared), dda,
                pix_detail_count=self.pix_detail_count,
            )
            if any(segments_b is not None or retentions for _payment, segments_b, retentions in prepared):
                _preflight_acbr_supplier_details(prepared)
        company = self.company_fields(remittance.company)
        header = _record(
            self.bank, "00000", " " * 9, company, self.name.upper().ljust(30), " " * 10, "1",
            _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
            f"{remittance.sequence:06d}", self.file_version, "01600", " " * 69,
        )
        if self.acbr_federal_tax_only:
            details, batch_form, total = _acbr_federal_tax_batch_details(
                payments, self.bank, mixed_message="Informe um único tipo de tributo federal por lote.",
            )
        elif self.acbr_tax_only:
            details, batch_form, total = _acbr_tax_batch_details(
                payments, self.bank, mixed_message="Informe um único tipo de tributo por lote.",
            )
        elif self.acbr_darj_only:
            details, batch_form, total = _acbr_darj_batch_details(
                payments, self.bank, mixed_message="Informe DARJ exclusivamente neste lote.",
            )
        else:
            details = []
            batch_form = None
            total = 0
            for payment, segments_b, retentions in prepared:
                sequence = len(details) + 1
                reference = None
                try:
                    if isinstance(first_payment, PixTransferPayment) and not isinstance(payment, PixTransferPayment):
                        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
                        raise _InvalidField("payments", "Separe as transferências Pix por chave em um lote próprio.")
                    if isinstance(payment, AccountPayment):
                        reference = payment.reference
                        if not isinstance(first_payment, AccountPayment):
                            raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
                        if segments_b is None:
                            first, second, form, cents = _account_segments(payment, sequence, self)
                            records = (first, second)
                        else:
                            first, beneficiary, form, cents = _account_detail(payment, sequence, self)
                            self.validate_account_segments(payment, segments_b)
                            records = (first, *_acbr_supplier_segment_b_records(segments_b, sequence, self, form))
                        records = _append_acbr_supplier_segment_c(records, self.bank, sequence, retentions)
                        # DOC e TED podem compartilhar a forma 03, mas exigem lotes distintos.
                        if payment.transfer_method != first_payment.transfer_method:
                            raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
                    elif self.pix_segments is not None and isinstance(payment, PixTransferPayment):
                        reference = payment.reference
                        if not isinstance(first_payment, PixTransferPayment):
                            raise _InvalidField("payments", "Separe as transferências Pix por chave em um lote próprio.")
                        records, form, cents = self.pix_segments(payment, sequence)
                    elif self.boleto_segments is not None and isinstance(payment, BoletoPayment):
                        reference = payment.payer_reference
                        if not isinstance(first_payment, BoletoPayment):
                            raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
                        records, form, cents = self.boleto_segments(payment, sequence)
                        _append_j53(records, payment, sequence, self.bank, remittance.company, dda,
                                    tax_id_formatter=_tax_id_alphanumeric)
                        if batch_form is not None and form != batch_form:
                            raise _InvalidField("barcode", "Separe boletos próprios, de outros bancos e PIX em lotes distintos.")
                    elif self.allow_concession and isinstance(payment, ConcessionPayment):
                        reference = payment.payer_reference
                        if not isinstance(first_payment, ConcessionPayment):
                            raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
                        detail, cents = _concession_segment(payment, sequence, self.bank)
                        records, form = (detail,), self.concession_form
                    else:
                        if self.allow_concession:
                            raise _InvalidField("payments", f"Tipo de pagamento não suportado pelo lote {self.name}.")
                        accepted = "pagamentos em conta e boletos" if self.boleto_segments else "pagamentos em conta"
                        raise _InvalidField("payments", f"O lote {self.name} aceita somente {accepted}.")
                except _InvalidField as error:
                    error.reference = reference
                    raise
                details.extend(records)
                batch_form = form
                total += cents
        version, debit = self.batch_fields(batch_form)
        batch = _record(
            self.bank, "00011C" + self.service, batch_form, version, " ", company,
            " " * 70, "00000", " " * 35, "00000000", "  ", debit, " " * 16,
        )
        return self.finish_file(self.bank, header, batch, details, total)

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False) -> GenerationResult:
        try:
            content = self._build(remittance, dda)
            warnings = (_supplier_document_warnings(remittance, registration_fn=self.registration_fn)
                        if self.acbr_supplier_segment_b else ())
            return GenerationResult(content=content, warnings=warnings)
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def _resolve_acbr_concession_compatibility(
    *, concession_profile: str | None, concession_service: str | None, concession_form: str | None,
    concession_debit_indicator: str | None, default_debit_indicator: str,
    compatibility_debit_indicators: tuple[str, ...] = (),
) -> _AcbrConcessionCompatibilityOptions | Diagnostic | None:
    """Valida as opções do O herdado pelo ACBr ou mantém o perfil padrão."""
    if concession_profile is None:
        if any(value is not None for value in (concession_service, concession_form, concession_debit_indicator)):
            return Diagnostic(
                "invalid_field", "Informe concession_profile para usar as opções de arrecadação.", "concession_profile",
            )
        return None
    if concession_profile != _ACBR_CONCESSION_COMPATIBILITY_PROFILE:
        return Diagnostic(
            "invalid_field", "Informe concession_profile como acbr_compatibility.", "concession_profile",
        )
    if not isinstance(concession_service, str) or concession_service not in _ACBR_SERVICE_CODES:
        return Diagnostic(
            "invalid_field", "Informe um código de serviço válido do ACBr.", "concession_service",
        )
    if not isinstance(concession_form, str) or concession_form not in _ACBR_FORM_CODES:
        return Diagnostic(
            "invalid_field", "Informe uma forma de lançamento válida do ACBr.", "concession_form",
        )
    if compatibility_debit_indicators:
        if concession_debit_indicator is None:
            debit_indicator = default_debit_indicator
        elif (not isinstance(concession_debit_indicator, str)
              or concession_debit_indicator not in compatibility_debit_indicators):
            choices = ", ".join(compatibility_debit_indicators[:-1])
            choices = f"{choices} ou {compatibility_debit_indicators[-1]}" if choices else compatibility_debit_indicators[0]
            return Diagnostic(
                "invalid_field", f"Informe concession_debit_indicator como {choices}.", "concession_debit_indicator",
            )
        else:
            debit_indicator = concession_debit_indicator
    elif concession_debit_indicator is not None:
        return Diagnostic(
            "invalid_field", "Este perfil não usa concession_debit_indicator.", "concession_debit_indicator",
        )
    else:
        debit_indicator = default_debit_indicator
    return _AcbrConcessionCompatibilityOptions(concession_service, concession_form, debit_indicator)


def _generate_acbr_concession_compatibility(
    layout: _SupplierBatch, remittance: PaymentRemittance | None, *, dda: bool,
    concession_profile: str | None, concession_service: str | None, concession_form: str | None,
    concession_debit_indicator: str | None,
) -> GenerationResult:
    """Habilita o O herdado do ACBr sem afirmá-lo como perfil bancário homologado."""
    options = _resolve_acbr_concession_compatibility(
        concession_profile=concession_profile, concession_service=concession_service,
        concession_form=concession_form, concession_debit_indicator=concession_debit_indicator,
        default_debit_indicator=layout.debit_indicator,
        compatibility_debit_indicators=layout.compatibility_debit_indicators,
    )
    if isinstance(options, Diagnostic):
        return GenerationResult(errors=(options,))
    if options is None:
        return layout.generate(remittance, dda=dda)
    return replace(
        layout, allow_concession=True, concession_only=True, service=options.service,
        concession_form=options.form, debit_indicator=options.debit_indicator,
    ).generate(remittance, dda=dda)


def _generate_acbr_supplier_compatibility(
    layout: _SupplierBatch, remittance: PaymentRemittance | None, *, dda: bool,
    concession_profile: str | None, concession_service: str | None, concession_form: str | None,
    concession_debit_indicator: str | None, tax_profile: str | None, darj_profile: str | None = None,
) -> GenerationResult:
    """Seleciona O configurável ou perfis N fixos sem misturar os perfis."""
    tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
    if isinstance(tax, Diagnostic):
        return GenerationResult(errors=(tax,))
    darj = _resolve_acbr_darj_compatibility(darj_profile)
    if isinstance(darj, Diagnostic):
        return GenerationResult(errors=(darj,))
    if tax:
        if darj or any(value is not None for value in (
            concession_profile, concession_service, concession_form, concession_debit_indicator,
        )):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine tax_profile com outros perfis de compatibilidade.", "tax_profile",
            ),))
        return replace(layout, acbr_tax_only=True, service="22").generate(remittance, dda=dda)
    if darj:
        if any(value is not None for value in (
            concession_profile, concession_service, concession_form, concession_debit_indicator,
        )):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine darj_profile com opções de arrecadação.", "darj_profile",
            ),))
        return replace(layout, acbr_darj_only=True, service="22").generate(remittance, dda=dda)
    return _generate_acbr_concession_compatibility(
        layout, remittance, dda=dda, concession_profile=concession_profile,
        concession_service=concession_service, concession_form=concession_form,
        concession_debit_indicator=concession_debit_indicator,
    )


def _generate_acbr_federal_tax_compatibility(
    layout: _SupplierBatch, remittance: PaymentRemittance | None, *, dda: bool, tax_profile: str | None,
) -> GenerationResult | None:
    """Gera somente N1--N3 quando o adaptador expõe esse perfil ACBr."""
    tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
    if isinstance(tax, Diagnostic):
        return GenerationResult(errors=(tax,))
    if not tax:
        return None
    return replace(layout, acbr_tax_only=False, acbr_federal_tax_only=True, service="22").generate(
        remittance, dda=dda,
    )
