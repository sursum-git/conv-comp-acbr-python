"""Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

from dataclasses import replace
from functools import partial
import re

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _require_batch_remittances, _text,
)
from ._cnab240_boleto import _boleto_segments
from ._cnab240_darj import _resolve_acbr_darj_compatibility
from ._cnab240_federal_tax import _resolve_acbr_federal_tax_compatibility
from ._cnab240_supplier import _SupplierBatch, _generate_acbr_federal_tax_compatibility
from .diagnostics import Diagnostic, GenerationResult
from ._pix import _STATIC_KEY_WITH_ALPHANUMERIC_CNPJ, _pix_banking_data, _pix_registration, _transfer_b_fields
from .models import (
    BankAccount, Beneficiary, BoletoPayment, Company, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment,
    IdentifiedParty, PaymentRemittance, PixTransferPayment,
)


class _InterPixBatch(_SupplierBatch):
    """Cabeçalhos e trailers do manual Inter V1.21, seção 6."""

    finish_file = staticmethod(partial(_finish_transfer_file, batch_reserved="0" * 18 + " " * 181,
                                       file_reserved=" " * 211))

    def registration_and_agreement(self, company: Company) -> str:
        registration = _pix_registration(company.tax_id)
        if registration[0] != "2":
            raise _InvalidField("tax_id", "Informe o CNPJ da empresa titular da conta Inter.")
        if company.agreement_code != "":
            raise _InvalidField("agreement_code", "Deixe o convênio em branco na remessa Pix Inter.")
        return registration + " " * 20

    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        if _digits(account.branch_number, 5, "branch_number") != "00001":
            raise _InvalidField("branch_number", "Informe a agência 00001 do Inter.")
        if account.branch_digit != "9":
            raise _InvalidField("branch_digit", "Informe o dígito 9 da agência do Inter.")
        number = _digits(account.account_number, 12, "account_number")
        digit = _digits(account.account_digit, 1, "account_digit", exact=True)
        if account.branch_account_digit not in (None, " "):
            raise _InvalidField("branch_account_digit", "Deixe o DV combinado em branco na remessa Pix Inter.")
        return "000019" + number + digit + " "


def _pix_detail(
    payment: PixTransferPayment, sequence: int, *, destination: str, beneficiary_name: str, document: str, complement: str,
) -> tuple[str, int]:
    """Monta o A Pix comum, variando somente o destino definido pelo manual."""
    reference = " " * 20 if payment.reference == "" else _identifier(payment.reference, 20, "reference")
    cents = _cents(payment.amount)
    return _record(
        "07700013", f"{sequence:05d}", "A000", destination, beneficiary_name,
        reference, _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, document, complement,
    ), cents


def _pix_banking_destination(account: BankAccount) -> tuple[str, str]:
    """Valida e formata o destino B05 nas posições A.21--43 do Inter."""
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    branch = _digits(account.branch_number, 5, "branch_number")
    number = _digits(account.account_number, 12, "account_number")
    for field, value in (("bank_code", bank), ("branch_number", branch), ("account_number", number)):
        if not value.strip("0"):
            raise _InvalidField(field, "Informe os dados bancários identificáveis do favorecido.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "Deixe o DV combinado em branco no Pix Inter.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "O Pix Inter informa a conta de pagamento nos campos bancários do segmento A.")
    return bank, _account(account, None)


def _pix_banking_segments(payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], str, int]:
    if not isinstance(payment.beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido com conta bancária para o Pix por dados bancários.")
    bank, account = _pix_banking_destination(payment.beneficiary.bank_account)
    registration, banking = _pix_banking_data(
        payment.beneficiary.tax_id, payment.ispb, payment.beneficiary.bank_account.account_type,
    )
    document, ispb, account_type = banking[:14], banking[14:22], banking[22:]
    detail, cents = _pix_detail(
        payment, sequence, destination="000" + bank + account, beneficiary_name=_text(payment.beneficiary.name, 30, "name"),
        document=document, complement=ispb + account_type + " " * 39,
    )
    txid = " " * 35 if payment.pix_txid in (None, "") else _identifier(payment.pix_txid, 35, "pix_txid")
    identification = _record("07700013", f"{sequence + 1:05d}", "B05 ", registration, txid, " " * 159, " " * 6, ispb)
    return (detail, identification), "45", cents


def _pix_segments(payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], str, int]:
    if payment.message != "":
        raise _InvalidField("message", "O Inter reserva o campo da mensagem em branco.")
    for field, value in (("reference", payment.reference), ("pix_txid", payment.pix_txid)):
        if isinstance(value, str) and re.search(r"[^A-Za-z0-9 ]", value):
            raise _InvalidField(field, "Informe apenas letras ASCII, dígitos e espaços na remessa Pix Inter.")
    if payment.pix_key is None:
        return _pix_banking_segments(payment, sequence)
    if not isinstance(payment.beneficiary, (IdentifiedParty, Beneficiary)):
        raise _InvalidField("beneficiary", "Informe o favorecido da chave Pix.")
    registration = _pix_registration(payment.beneficiary.tax_id)
    detail, cents = _pix_detail(
        payment, sequence, destination="0" * 25 + " ", beneficiary_name="0" * 30,
        document=registration[1:], complement="0" * 10 + " " * 39,
    )
    fields = _transfer_b_fields(payment, registration, static_keys=_STATIC_KEY_WITH_ALPHANUMERIC_CNPJ, reserved_width=35,
                                message_width=60, key_width=99, allow_txid=True, allow_ispb=True,
                                document_in_registration_only=True, registration_number_only_for_document_key=True)
    ispb = "0" * 8 if payment.ispb is None else _digits(payment.ispb, 8, "ispb", exact=True)
    identification = _record("07700013", f"{sequence + 1:05d}", fields, " " * 6, ispb)
    return (detail, identification), "45", cents


def _inter_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    records, cents = _boleto_segments(payment, sequence, "077", additional_pix_j52=True, optional_txid=True,
                                       j52_sacador_avalista=payment.sacador_avalista)
    form = "30" if payment.barcode.startswith("077") else "31"
    return records, "47" if payment.pix_key is not None else form, cents


_LAYOUT = _SupplierBatch(
    bank="077", name="Banco Inter", file_version="103", batch_version="000", debit_indicator="  ",
    ted_form="03", ted_chambers=("000", "018"), boleto_segments=_inter_boleto, allow_empty_agreement=True,
    allow_concession=True, pix_detail_count=3, pix_segments=_pix_segments, acbr_supplier_segment_c=True,
)
_PIX_LAYOUT = _InterPixBatch(bank="077", name="Banco Inter", file_version="107", batch_version="046",
                             debit_indicator="  ", ted_form="03", pix_segments=_pix_segments)


class InterPagForGenerator:
    """Remessa Banco Inter CNAB 240 para pagamentos, cobrança, arrecadação e tributos."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False, tax_profile: str | None = None,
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
        if darj:
            return replace(_LAYOUT, acbr_darj_only=True, service="22").generate(remittance, dda=dda)
        tax_result = _generate_acbr_federal_tax_compatibility(
            _LAYOUT, remittance, dda=dda, tax_profile=tax_profile,
        )
        if tax_result is not None:
            return tax_result
        if (isinstance(remittance, PaymentRemittance) and isinstance(remittance.payments, tuple)
                and remittance.payments and isinstance(remittance.payments[0], PixTransferPayment)):
            return _PIX_LAYOUT.generate(remittance, dda=dda)
        return _LAYOUT.generate(remittance, dda=dda)

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, dda: bool = False,
        tax_profile: str | None = None, darj_profile: str | None = None,
    ) -> GenerationResult:
        """Monta lotes Inter de um mesmo contexto e cabeçalho, após validar cada lote."""
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        try:
            remittances = _require_batch_remittances(remittances)
            def first_is(remittance, types):
                return (isinstance(remittance.payments, tuple) and bool(remittance.payments)
                        and isinstance(remittance.payments[0], types))

            tax_types = (GpsPayment, DarfPayment, DarfSimplesPayment)
            if tax and not any(first_is(remittance, tax_types) for remittance in remittances):
                raise _InvalidField("tax_profile", "O perfil tributário exige um lote de GPS ou DARF.")
            if darj and not any(first_is(remittance, DarjPayment) for remittance in remittances):
                raise _InvalidField("darj_profile", "O perfil DARJ exige um lote de DARJ.")
            files = []
            for remittance in remittances:
                result = self.generate(
                    remittance, dda=dda,
                    tax_profile=tax_profile if first_is(remittance, tax_types) else None,
                    darj_profile=darj_profile if first_is(remittance, DarjPayment) else None,
                )
                if result.errors:
                    return result
                files.append(result.content.decode("ascii").splitlines())
            header, reserved = files[0][0], files[0][-1][29:]
            if any(rows[0] != header or rows[-1][29:] != reserved for rows in files[1:]):
                raise _InvalidField("remittances", "Os lotes Inter devem usar o mesmo perfil e cabeçalho de arquivo.")
            return GenerationResult(content=_assemble_batches("077", header, [rows[1:-1] for rows in files], reserved))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
