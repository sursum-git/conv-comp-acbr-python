"""Remessas Safra CNAB 240: fornecedor 103/000 e folha Produto 590 103/046."""

from dataclasses import replace
from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _assemble_batches, _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _require_account_representation, _require_batch_remittances,
    _required_postal_address, _tax_id_alphanumeric, _text,
)
from ._cnab240_boleto import _boleto_segments, _conventional_boleto, _our_number, _payer_reference
from ._cnab240_supplier import _SupplierBatch, _account_fields, _generate_acbr_supplier_compatibility
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, PaymentRemittance,
    PostalAddress, SafraPayrollPayment,
)
from ._pix import _pix_address_kind, _static_txid


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(payment, sequence, "422", j52_movement="00", tax_id_formatter=_tax_id_alphanumeric)
    if _pix_address_kind(payment.pix_key, allow_https=True) == "static":
        payment = replace(payment, pix_txid=_static_txid(payment.pix_txid))
    records, cents = _boleto_segments(
        payment, sequence, "422", additional_pix_j52=True, optional_txid=True,
        qr_blank_barcode=True, qr_optional_nominal=True, j52_sacador_avalista=payment.sacador_avalista,
        payer_reference_formatter=_payer_reference, our_number_formatter=_our_number, tax_id_formatter=_tax_id_alphanumeric,
    )
    return records, "47", cents


class _SafraBatch(_SupplierBatch):
    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        kind = _digits(account.account_type, 6, "account_type")
        # O tipo já validado ocupa seis posições; não há campo para outra conta.
        _require_account_representation(account, allowed_types=(account.account_type,))
        number = _digits(account.account_number, 6, "account_number")
        return _account_fields(replace(account, account_number=kind + number))

    @staticmethod
    def validate_account_payment(payment: AccountPayment, form: str) -> None:
        _require_account_representation(payment.beneficiary.bank_account, allowed_types=(None, "01"))
        if form == "03" and payment.ispb is not None:
            raise _InvalidField("ispb", "A forma 03 Safra não aceita ISPB.")

    @staticmethod
    def validate_account_segments(payment: AccountPayment, segments: tuple[AcbrSupplierSegmentB, ...]) -> None:
        if payment.ispb is None:
            return
        expected = _digits(payment.ispb, 8, "ispb")
        if not segments or any(segment.ispb is None or _digits(segment.ispb, 8, "ispb") != expected for segment in segments):
            raise _InvalidField("ispb", "O ISPB do pagamento deve constar igualmente em cada segmento B Safra.")

    @staticmethod
    def segment_b_tail(payment: AccountPayment, form: str) -> str:
        if form == "03":
            ispb = " " * 8
        elif payment.ispb is None:
            ispb = "0" * 8
        else:
            ispb = _digits(payment.ispb, 8, "ispb")
        return " " + "000000" + ispb

    @staticmethod
    def acbr_supplier_segment_b_tail(
        segment: AcbrSupplierSegmentB, form: str, government_unit: str,
    ) -> str:
        if segment.beneficiary_notice != "0":
            raise _InvalidField("beneficiary_notice", "O segmento B Safra não usa aviso ao favorecido.")
        if form == "03":
            if segment.ispb is not None:
                raise _InvalidField("ispb", "A forma 03 Safra não aceita ISPB.")
            ispb = " " * 8
        elif segment.ispb is None:
            ispb = "0" * 8
        else:
            ispb = _digits(segment.ispb, 8, "ispb")
        return " " + government_unit + ispb


_LAYOUT = _SafraBatch(
    bank="422", name="Banco Safra S.A", file_version="103", batch_version="000", debit_indicator="  ", ted_form="03",
    boleto_segments=_boleto, pix_detail_count=3, acbr_supplier_segment_b=True,
    acbr_supplier_segment_c=True, registration_fn=_registration_alphanumeric,
)


_BANK = "422"
_PAYROLL_BANK_NAME = "BANCO SAFRA S/A"


def _payroll_account(account: BankAccount) -> str:
    """Conta Produto 590: agência e dígito combinado reservados em branco."""
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    _require_account_representation(account, allowed_types=(None, "01"))
    if account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta Safra (422).")
    if account.branch_digit != " ":
        raise _InvalidField("branch_digit", "A folha Safra exige o dígito da agência em branco.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "A folha Safra exige o dígito combinado em branco.")
    return _account(account, None, allow_blank_branch_digit=True)


def _payroll_company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    return "".join((
        _registration(company.tax_id), _identifier(company.agreement_code, 20, "agreement_code"),
        _payroll_account(company.bank_account), _text(company.name, 30, "name"),
    ))


def _payroll_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str, str]:
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço do empregado.")
    if not isinstance(address.complement, str) or not address.complement.strip():
        raise _InvalidField("complement", "Informe o complemento do endereço do empregado.")
    if not isinstance(address.neighborhood, str) or not address.neighborhood.strip():
        raise _InvalidField("neighborhood", "Informe o bairro do empregado.")
    street, _number, complement, neighborhood, city, postal_code, state = _required_postal_address(address)
    number = _digits(address.number, 5, "number")
    return street, number, complement, neighborhood, city, postal_code[:5], postal_code[5:], state


def _optional_identifier(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _payroll_reference(entry: object) -> str | None:
    payment = entry.payment if isinstance(entry, SafraPayrollPayment) else entry
    return getattr(payment, "reference", getattr(payment, "payer_reference", None))


def _payroll_segments(entry: object, sequence: int) -> tuple[str, str, int]:
    if not isinstance(entry, SafraPayrollPayment):
        raise _InvalidField("payments", "A folha Safra aceita somente SafraPayrollPayment.")
    payment = entry.payment
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payment", "Informe o pagamento em conta do empregado.")
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    if payment.transfer_method is not None:
        raise _InvalidField("transfer_method", "A folha Safra não admite TED/DOC.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "A folha Safra não admite finalidade TED/DOC.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A folha Safra não admite ISPB.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "A folha Safra não admite o complemento exclusivo do BB.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o empregado favorecido.")
    account = _payroll_account(beneficiary.bank_account)
    street, number, complement, neighborhood, city, postal_code, postal_suffix, state = _payroll_address(entry.address)
    cents = _cents(payment.amount)
    segment_a = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", "000", _BANK, account,
        _text(beneficiary.name, 30, "beneficiary.name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 8, "0" * 15, " " * 4, " " * 30, " " * 6, " " * 2,
        "0" * 5, " " * 5, "0", " " * 10,
    )
    mobile = " " * 11 if entry.mobile_phone == "" else _digits(entry.mobile_phone, 11, "mobile_phone", exact=True)
    segment_b = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        street, number, complement, neighborhood, city, postal_code, postal_suffix, state,
        _optional_identifier(entry.employee_registration, 10, "employee_registration"), " " * 10,
        _optional_identifier(entry.email, 50, "email"), " " * 10, mobile,
        "0" * 7, "0", "0" * 6, "0" * 8,
    )
    return segment_a, segment_b, cents


def _payroll_details(payments: tuple[object, ...]) -> tuple[list[str], int]:
    details: list[str] = []
    total = 0
    seen_references: set[tuple[object, str]] = set()
    for entry in payments:
        reference = _payroll_reference(entry)
        try:
            if isinstance(entry, SafraPayrollPayment) and isinstance(entry.payment, AccountPayment):
                payment_date = entry.payment.payment_date
                _date_field(payment_date, "payment_date")
                company_reference = _identifier(entry.payment.reference, 20, "reference")
                key = payment_date, company_reference
                if key in seen_references:
                    raise _InvalidField("reference", "O Seu Número deve ser único para a data de pagamento.")
                seen_references.add(key)
            segment_a, segment_b, cents = _payroll_segments(entry, len(details) + 1)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((segment_a, segment_b))
        total += cents
    return details, total


def _build_payroll(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute Safra não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um empregado.")
    if len(payments) > 49999:
        raise _InvalidField("payments", "O lote de folha comporta até 49999 empregados.")
    company = _payroll_company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, _PAYROLL_BANK_NAME.ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), f"{remittance.sequence:06d}",
        "103", "00000", " " * 69,
    )
    details, total = _payroll_details(payments)
    batch = _record(
        _BANK, "00011C", "30", "01", "046", " ", company, "HD01", " " * 116, "01", " " * 16,
    )
    return _finish_transfer_file(
        _BANK, header, batch, details, total, batch_reserved=" " * 199,
    ) + b"\x1a"


class SafraPagForGenerator:
    """Gera A/B, J/J52 Safra, N8 DARJ ou O de compatibilidade explícita do ACBr."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
        tax_profile: str | None = None, darj_profile: str | None = None,
    ) -> GenerationResult:
        return _generate_acbr_supplier_compatibility(
            _LAYOUT, remittance, dda=dda, concession_profile=concession_profile,
            concession_service=concession_service, concession_form=concession_form,
            concession_debit_indicator=concession_debit_indicator, tax_profile=tax_profile, darj_profile=darj_profile,
        )

    def generate_payroll(self, remittance: PaymentRemittance | None) -> GenerationResult:
        """Gera a inclusão de folha Safra Produto 590 em ``C/30/01/046``."""
        try:
            return GenerationResult(content=_build_payroll(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        batch_options: tuple[dict[str, object], ...] | None = None,
    ) -> GenerationResult:
        """Monta lotes Safra após validar cada remessa e seu cabeçalho de arquivo.

        Cada opção corresponde a um lote. ``operation='payroll'`` seleciona a
        folha; as demais opções são as mesmas de ``generate``.
        """
        try:
            remittances = _require_batch_remittances(remittances)
            if batch_options is None:
                batch_options = ({},) * len(remittances)
            if not isinstance(batch_options, tuple) or len(batch_options) != len(remittances):
                raise _InvalidField("batch_options", "Informe uma opção para cada lote.")
            allowed = {
                "dda", "concession_profile", "concession_service", "concession_form",
                "concession_debit_indicator", "tax_profile", "darj_profile", "operation",
            }
            files: list[list[str]] = []
            eof_flags: list[bool] = []
            warnings: list[Diagnostic] = []
            for remittance, options in zip(remittances, batch_options):
                if not isinstance(options, dict) or any(key not in allowed for key in options):
                    raise _InvalidField("batch_options", "Informe apenas opções de lote Safra reconhecidas.")
                arguments = dict(options)
                operation = arguments.pop("operation", "supplier")
                if operation == "payroll":
                    if arguments:
                        raise _InvalidField("batch_options", "A folha não aceita opções de fornecedor.")
                    result = self.generate_payroll(remittance)
                elif operation == "supplier":
                    result = self.generate(remittance, **arguments)
                else:
                    raise _InvalidField("operation", "Informe supplier ou payroll para o lote Safra.")
                if result.errors:
                    return result
                warnings.extend(result.warnings)
                content = result.content
                eof = content.endswith(b"\x1a")
                if eof:
                    content = content[:-1]
                files.append(content.decode("ascii").splitlines())
                eof_flags.append(eof)
            header, reserved = files[0][0], files[0][-1][29:]
            if any(rows[0] != header or rows[-1][29:] != reserved for rows in files[1:]) or len(set(eof_flags)) != 1:
                raise _InvalidField("remittances", "Os lotes Safra devem usar o mesmo cabeçalho e perfil de arquivo.")
            if sum(len(rows) - 2 for rows in files) + 2 > 999999:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            content = _assemble_batches(_BANK, header, [rows[1:-1] for rows in files], reserved)
            return GenerationResult(content=content + (b"\x1a" if eof_flags[0] else b""), warnings=tuple(warnings))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
