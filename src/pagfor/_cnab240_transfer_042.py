"""Gerador compartilhado de lotes CNAB 240 com perfil legado 042."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _tax_id_alphanumeric, _text, _transfer,
)
from .diagnostics import Diagnostic, GenerationResult
from ._cnab240_boleto import _account_or_boleto_details, _append_j53, _preflight_dda
from ._cnab240_supplier import _append_acbr_supplier_segment_c, _prepare_acbr_supplier_segment_c
from .models import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, PaymentRemittance, PixTransferPayment


@dataclass(frozen=True, slots=True)
class _TransferBatch042:
    bank_code: str
    bank_name: str
    file_layout: str
    reject_same_holder_ted: bool = False
    boleto_segments: Callable[[BoletoPayment, int], tuple[list[str], str, int]] | None = None
    pix_segments: Callable[["_TransferBatch042", PixTransferPayment, int], tuple[str, str, str, int]] | None = None
    boleto_service: str = "20"
    boleto_limit: int = 49999
    payment_limit: int = 49999
    batch_layout: str = "042"
    batch_tail: str = " " * 20
    batch_reserved: str = "0" * 24 + " " * 175
    acbr_supplier_segment_c: bool = False

    def _registration_field(self, tax_id: str) -> str:
        return _registration(tax_id)

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False) -> GenerationResult:
        try:
            return GenerationResult(content=self._build(remittance, dda))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def _company_fields(self, company: Company) -> str:
        if not isinstance(company, Company):
            raise _InvalidField("company", "Informe a empresa.")
        account = company.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
        if account.bank_code != self.bank_code:
            raise _InvalidField("bank_code", f"Informe uma conta de origem {self.bank_name} ({self.bank_code}).")
        if account.branch_account_digit not in (None, " "):
            raise _InvalidField("branch_account_digit", "O DV combinado da conta da empresa deve ficar em branco.")
        return "".join((
            self._registration_field(company.tax_id),
            _identifier(company.agreement_code, 20, "agreement_code"),
            _account(account, None, allow_blank_branch_digit=True),
            _text(company.name, 30, "name"),
        ))

    def _segments(self, payment: AccountPayment, sequence: int, company_tax_id: str) -> tuple[str, str, str, int]:
        beneficiary = payment.beneficiary
        if not isinstance(beneficiary, Beneficiary):
            raise _InvalidField("beneficiary", "Informe o favorecido.")
        account = beneficiary.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")

        destination = _digits(account.bank_code, 3, "bank_code", exact=True)
        form, doc, ted = _transfer(payment, destination, self.bank_code)
        if form == "01" and payment.clearing_house_code != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
        cents = _cents(payment.amount)
        if payment.transfer_method == "DOC" and cents >= 500000:
            raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
        if payment.transfer_method == "TED":
            if self.reject_same_holder_ted and beneficiary.tax_id == company_tax_id:
                raise _InvalidField(
                    "transfer_method", f"TED de mesma titularidade não é suportada pelo adaptador {self.bank_name}.",
                )
            form = "41"

        combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
        destination_fields = destination + _account(account, combined_digit, allow_blank_branch_digit=True)
        a = self._segment_a(payment, sequence, cents, payment.clearing_house_code, destination_fields, doc + ted)
        b = _record(
            self.bank_code, "00013", f"{sequence + 1:05d}", "B   ", self._registration_field(beneficiary.tax_id),
            " " * 30, "00000", " " * 50, "00000000", "  ", "0" * 83, " " * 15, "0",
            " " * 14,
        )
        return a, b, form, cents

    def _segment_a(self, payment: AccountPayment | PixTransferPayment, sequence: int, cents: int,
                   chamber: str, destination_fields: str, purpose: str) -> str:
        return _record(
            self.bank_code, "00013", f"{sequence:05d}", "A000", chamber, destination_fields,
            _text(payment.beneficiary.name, 30, "name"), _identifier(payment.reference, 16, "reference"), " " * 4,
            _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
            " " * 20, "0" * 23, " " * 40, purpose, " " * 5, "0", " " * 10,
        )

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        prepared_segment_c = _prepare_acbr_supplier_segment_c(
            remittance.payments, name=self.bank_name, supported=self.acbr_supplier_segment_c,
            direct_account_only=True,
        )
        payments = tuple(payment for payment, _retentions in prepared_segment_c)
        boleto_batch = self.boleto_segments is not None and isinstance(payments[0], BoletoPayment)
        if boleto_batch and len(payments) > self.boleto_limit:
            raise _InvalidField("payments", f"O lote de cobranças admite até {self.boleto_limit} pagamentos.")
        boleto_segments = self.boleto_segments
        if boleto_segments is None:
            serialize_boleto = None
        else:
            def serialize_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
                records, form, cents = boleto_segments(payment, sequence)
                _append_j53(records, payment, sequence, self.bank_code, remittance.company, dda,
                            tax_id_formatter=_tax_id_alphanumeric)
                return records, form, cents

        if self.pix_segments is None:
            serialize_pix = None
        else:
            def serialize_pix(payment: PixTransferPayment, sequence: int) -> tuple[str, str, str, int]:
                return self.pix_segments(self, payment, sequence)

        def append_segment_c(records, _payment, sequence, index):
            return _append_acbr_supplier_segment_c(
                records, self.bank_code, sequence, prepared_segment_c[index][1],
            )

        details, form, total = _account_or_boleto_details(
            payments, partial(self._segments, company_tax_id=remittance.company.tax_id), serialize_boleto,
            pix_segments=serialize_pix, account_record_extension=append_segment_c,
        )
        return details, self.boleto_service if boleto_batch else "20", form, total

    def _build(self, remittance: PaymentRemittance | None, dda: bool) -> bytes:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa.")
        if remittance.test_mode is not False:
            raise _InvalidField("test_mode", f"O leiaute {self.bank_name} não identifica o ambiente de teste.")
        if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
            raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
        generated = remittance.generated_at
        if not isinstance(generated, datetime):
            raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
        payments = remittance.payments
        if not isinstance(payments, tuple) or not 1 <= len(payments) <= self.payment_limit:
            raise _InvalidField("payments", f"Informe um lote com 1 a {self.payment_limit} pagamentos.")

        _preflight_dda(payments, dda)
        company_fields = self._company_fields(remittance.company)
        details, service, batch_form, total = self._batch_details(remittance, dda)

        header = _record(
            self.bank_code, "00000", " " * 9, company_fields, self.bank_name.upper().ljust(30), " " * 10, "1",
            _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
            f"{remittance.sequence:06d}", self.file_layout, "01600", " " * 69,
        )
        batch = _record(
            self.bank_code, "00011C", service, batch_form, self.batch_layout + " ", company_fields,
            " " * 70, "00000", " " * 35, "00000000", self.batch_tail,
        )
        return _finish_transfer_file(self.bank_code, header, batch, details, total, batch_reserved=self.batch_reserved)
