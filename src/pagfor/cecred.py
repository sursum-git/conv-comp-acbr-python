"""Remessa CECRED (Ailos) CNAB 240, arquivo 088 e lote 045."""

from dataclasses import replace
from datetime import datetime
from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration_alphanumeric, _tax_id_alphanumeric, _text, _transfer, _unique_schedule_number,
    _require_account_representation, _require_batch_remittances,
)
from ._cnab240_boleto import (
    _SEPARATE_ACCOUNT_PAYMENTS, _account_or_boleto_details, _append_j53, _conventional_boleto, _preflight_dda,
    _validate_dda_flag,
)
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_federal_tax import (
    _acbr_tax_batch_details, _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_supplier import (
    _AcbrConcessionCompatibilityOptions, _acbr_supplier_segment_b_government_unit, _append_acbr_supplier_segment_c, _concession_segment,
    _preflight_acbr_supplier_details, _resolve_acbr_concession_compatibility,
    _unpack_acbr_supplier_segment_c,
)
from .diagnostics import Diagnostic, GenerationResult
from .cecred_pix import build_pix, build_pix_batches
from .models import (
    AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment, AccountPayment, BankAccount, Beneficiary, BoletoPayment, CecredSupplierSegmentB, CecredSupplierSegmentBPayment, Company,
    ConcessionPayment, PaymentRemittance,
)


_BANK = "085"
_MAX_DETAILS = 99999


def _prepare_supplier_entry(entry):
    wrapped = entry.payment if isinstance(entry, AcbrSupplierSegmentCPayment) else entry
    if isinstance(wrapped, AcbrSupplierSegmentBPayment):
        error = _InvalidField("payment", "O B CECRED exige CecredSupplierSegmentBPayment.")
        error.reference = getattr(wrapped.payment, "reference", None)
        raise error
    if isinstance(wrapped, CecredSupplierSegmentBPayment):
        payment, segments_b = wrapped.payment, wrapped.segments_b
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payment", "O B CECRED exige um pagamento em conta.")
        if not isinstance(segments_b, tuple) or not all(isinstance(b, CecredSupplierSegmentB) for b in segments_b):
            error = _InvalidField("segments_b", "Informe uma tupla de segmentos B CECRED.")
            error.reference = payment.reference
            raise error
        if isinstance(entry, AcbrSupplierSegmentCPayment):
            _, retentions = _unpack_acbr_supplier_segment_c(replace(entry, payment=payment), name="CECRED", supported=True)
        else:
            retentions = ()
        return payment, segments_b, retentions
    payment, retentions = _unpack_acbr_supplier_segment_c(entry, name="CECRED", supported=True)
    return payment, None, retentions


def _supplier_b(segment, sequence):
    def optional(value, width, field):
        return " " * width if value == "" else _identifier(value, width, field)

    return _record(
        _BANK, "00013", f"{sequence:05d}", "B   ", _registration_alphanumeric(segment.tax_id),
        optional(segment.information_10, 35, "information_10"),
        optional(segment.information_11, 60, "information_11"),
        optional(segment.information_12, 99, "information_12"),
        _acbr_supplier_segment_b_government_unit(segment.government_unit_code),
        "0" * 8 if segment.ispb is None else _digits(segment.ispb, 8, "ispb"),
    )


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
    _require_account_representation(account, allowed_types=(None, "01"))
    if account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem CECRED (085).")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado da conta da empresa deve ficar em branco.")
    return "".join((
        _registration_alphanumeric(company.tax_id), _identifier(company.agreement_code, 20, "agreement_code"),
        _account(account, None, allow_blank_branch_digit=True), _text(company.name, 30, "name"),
    ))


def _segments(payment: AccountPayment, sequence: int, *, include_neutral_b: bool = True) -> tuple[str, str | None, str, int]:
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
    registration = _registration_alphanumeric(beneficiary.tax_id)
    identification = None
    if include_neutral_b:
        identification = _record(
            _BANK, "00013", f"{sequence + 1:05d}", "B   ", registration,
            " " * 194, "0" * 14,
        )
    return detail, identification, form, cents


def _boleto(
    payment: BoletoPayment, sequence: int, *, company: Company, dda: bool, movement: str = "000",
) -> tuple[list[str], str, int]:
    records, form, cents = _conventional_boleto(payment, sequence, _BANK, j52_movement="00", movement=movement,
                                                tax_id_formatter=_tax_id_alphanumeric)
    _append_j53(records, payment, sequence, _BANK, company, dda, tax_id_formatter=_tax_id_alphanumeric)
    return records, form, cents


def _build(remittance: PaymentRemittance | None, dda: bool, *, boleto_cancellation: bool = False) -> bytes:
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
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= _MAX_DETAILS // 2:
        _validate_dda_flag(dda)
        limit = _MAX_DETAILS // (3 if dda else 2)
        raise _InvalidField("payments", f"Informe um lote com 1 a {limit} pagamentos.")
    if boleto_cancellation:
        if dda:
            raise _InvalidField("dda", "A exclusão de boleto CECRED não aceita vínculo DDA.")
        seen: set[str] = set()
        for payment in payments:
            reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            try:
                if not isinstance(payment, BoletoPayment):
                    raise _InvalidField("payments", "Informe somente boletos convencionais para exclusão.")
                if payment.dda_linked is not False:
                    raise _InvalidField("dda_linked", "A exclusão não aceita vínculo DDA.")
                _unique_schedule_number(payment.our_number, seen, "Ailos")
                if payment.our_number.startswith(" "):
                    raise _InvalidField("our_number", "Alinhe o Nosso Número atribuído pela Ailos à esquerda.")
            except _InvalidField as error:
                error.reference = reference
                raise
    prepared = tuple(
        _prepare_supplier_entry(payment)
        for payment in payments
    )
    payments = tuple(payment for payment, _segments_b, _retentions in prepared)
    _preflight_dda(payments, dda, mixed_account_message=_SEPARATE_ACCOUNT_PAYMENTS)
    _preflight_acbr_supplier_details(prepared)

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "088", "01600", " " * 69,
    )
    serialize_boleto = partial(_boleto, company=remittance.company, dda=dda,
                               movement="999" if boleto_cancellation else "000")

    account_index = 0

    def account_segments(payment, sequence):
        nonlocal account_index
        include_neutral_b = prepared[account_index][1] is None
        account_index += 1
        return _segments(payment, sequence, include_neutral_b=include_neutral_b)

    def append_complements(records, payment, sequence, index):
        segments_b, retentions = prepared[index][1:]
        if segments_b is not None:
            records = (records[0], *(
                _supplier_b(segment, sequence + 1 + offset)
                for offset, segment in enumerate(segments_b)
            ))
        return _append_acbr_supplier_segment_c(records, _BANK, sequence, retentions)

    details, batch_form, total = _account_or_boleto_details(
        payments, account_segments, serialize_boleto, account_record_extension=append_complements,
    )
    batch = _record(
        _BANK, "00011C20", batch_form, "045 ", company, " " * 110, "00000000", " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build_concession(
    remittance: PaymentRemittance | None, dda: bool, options: _AcbrConcessionCompatibilityOptions,
) -> bytes:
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
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= _MAX_DETAILS:
        _validate_dda_flag(dda)
        raise _InvalidField("payments", "O lote de concessionárias admite até 99999 pagamentos.")
    _preflight_dda(payments, dda)
    for payment in payments:
        if not isinstance(payment, ConcessionPayment):
            error = _InvalidField("payments", "O perfil CECRED aceita somente contas de arrecadação.")
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "088", "01600", " " * 69,
    )
    details = []
    total = 0
    for payment in payments:
        try:
            detail, cents = _concession_segment(payment, len(details) + 1, _BANK)
        except _InvalidField as error:
            error.reference = payment.payer_reference
            raise
        details.append(detail)
        total += cents
    batch = _record(
        _BANK, "00011C" + options.service, options.form, "045 ", company,
        " " * 110, "00000000", " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build_acbr_tax(remittance: PaymentRemittance | None, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if dda:
        raise _InvalidField("dda", "O perfil tributário de compatibilidade ACBr não usa DDA.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute CECRED não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = _require_acbr_tax_payments(
        remittance.payments, mixed_message="Separe os tributos de compatibilidade ACBr em um lote próprio.", limit=_MAX_DETAILS,
    )

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "088", "01600", " " * 69,
    )
    details, batch_form, total = _acbr_tax_batch_details(
        payments, _BANK, mixed_message="Informe um único tipo de tributo por lote CECRED.",
    )
    batch = _record(
        _BANK, "00011C22", batch_form, "045 ", company, " " * 110, "00000000", " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build_acbr_darj(remittance: PaymentRemittance | None, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if dda:
        raise _InvalidField("dda", "O perfil DARJ de compatibilidade ACBr não usa DDA.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute CECRED não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = _require_acbr_darj_payments(
        remittance.payments, mixed_message="Informe DARJ exclusivamente no lote CECRED.", limit=_MAX_DETAILS,
    )

    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "COOP CENTRAL AILOS".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "088", "01600", " " * 69,
    )
    details, batch_form, total = _acbr_darj_batch_details(
        payments, _BANK, mixed_message="Informe DARJ exclusivamente no lote CECRED.",
    )
    batch = _record(
        _BANK, "00011C22", batch_form, "045 ", company, " " * 110, "00000000", " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


class CecredPagForGenerator:
    """Gera A/B, J/J52 CECRED, N8 DARJ ou O de compatibilidade explícita do ACBr."""

    def generate_boleto_cancellation(self, remittance: PaymentRemittance | None) -> GenerationResult:
        """Solicita a exclusão de boletos com Nosso Número atribuído pela Ailos."""
        try:
            return GenerationResult(content=_build(remittance, False, boleto_cancellation=True))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_pix_batches(self, remittances: tuple[PaymentRemittance, ...]) -> GenerationResult:
        """Gera arquivo exclusivo de transferências Pix Ailos com múltiplos lotes."""
        try:
            return GenerationResult(content=build_pix_batches(remittances))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        batch_options: tuple[dict[str, object], ...] | None = None,
    ) -> GenerationResult:
        """Reúne lotes CECRED válidos de um mesmo contexto e perfil de arquivo."""
        try:
            remittances = _require_batch_remittances(remittances)
            if batch_options is None:
                batch_options = ({},) * len(remittances)
            if not isinstance(batch_options, tuple) or len(batch_options) != len(remittances):
                raise _InvalidField("batch_options", "Informe uma opção para cada lote.")
            allowed = {
                "dda", "concession_profile", "concession_service", "concession_form",
                "concession_debit_indicator", "tax_profile", "darj_profile", "pix_profile", "operation",
            }
            files = []
            cancellations: set[str] = set()
            for remittance, options in zip(remittances, batch_options):
                if not isinstance(options, dict) or any(key not in allowed for key in options):
                    raise _InvalidField("batch_options", "Informe apenas opções de lote CECRED reconhecidas.")
                arguments = dict(options)
                operation = arguments.pop("operation", "include")
                if operation == "include":
                    result = self.generate(remittance, **arguments)
                elif operation == "cancel_boleto":
                    if arguments:
                        raise _InvalidField("batch_options", "A exclusão de boleto não aceita outras opções.")
                    result = self.generate_boleto_cancellation(remittance)
                else:
                    raise _InvalidField("operation", "Informe include ou cancel_boleto para o lote CECRED.")
                if result.errors:
                    return result
                if operation == "cancel_boleto":
                    for payment in remittance.payments:
                        _unique_schedule_number(payment.our_number, cancellations, "Ailos")
                files.append(result.content.decode("ascii").splitlines())
            header, reserved = files[0][0], files[0][-1][29:]
            if any(rows[0] != header or rows[-1][29:] != reserved for rows in files[1:]):
                raise _InvalidField("remittances", "Os lotes CECRED devem usar o mesmo cabeçalho e perfil de arquivo.")
            if sum(len(rows) - 2 for rows in files) + 2 > 999999:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            return GenerationResult(content=_assemble_batches(_BANK, header, [rows[1:-1] for rows in files], reserved))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
        tax_profile: str | None = None, darj_profile: str | None = None, pix_profile: str | None = None,
    ) -> GenerationResult:
        """Gera J53 por boleto com dda_linked=True ou para todos os boletos com dda=True."""
        if pix_profile is not None:
            if pix_profile != "ailos_103":
                return GenerationResult(errors=(Diagnostic("invalid_field", "Informe pix_profile como ailos_103.", "pix_profile"),))
            if dda is not False or any(value is not None for value in (
                concession_profile, concession_service, concession_form, concession_debit_indicator,
                tax_profile, darj_profile,
            )):
                return GenerationResult(errors=(Diagnostic("invalid_field", "Pix Ailos exige lote próprio sem outros perfis.", "pix_profile"),))
            try:
                return GenerationResult(content=build_pix(remittance))
            except _InvalidField as error:
                return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
            except _InvalidRecordWidth as error:
                return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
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
            try:
                return GenerationResult(content=_build_acbr_tax(remittance, dda))
            except _InvalidField as error:
                return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
            except _InvalidRecordWidth as error:
                return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
        if darj:
            if any(value is not None for value in (
                concession_profile, concession_service, concession_form, concession_debit_indicator,
            )):
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "Não combine darj_profile com opções de arrecadação.", "darj_profile",
                ),))
            try:
                return GenerationResult(content=_build_acbr_darj(remittance, dda))
            except _InvalidField as error:
                return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
            except _InvalidRecordWidth as error:
                return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
        options = _resolve_acbr_concession_compatibility(
            concession_profile=concession_profile, concession_service=concession_service,
            concession_form=concession_form, concession_debit_indicator=concession_debit_indicator,
            default_debit_indicator="",
        )
        if isinstance(options, Diagnostic):
            return GenerationResult(errors=(options,))
        try:
            build = _build if options is None else _build_concession
            if options is None:
                return GenerationResult(content=build(remittance, dda))
            return GenerationResult(content=build(remittance, dda, options))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
