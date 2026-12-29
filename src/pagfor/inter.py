"""Remessa Banco Inter CNAB 240 para pagamentos em conta, cobranças e concessionárias."""

from dataclasses import replace
from datetime import datetime
from functools import partial
import re

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _require_account_representation,
    _require_batch_remittances, _tax_id_alphanumeric, _text,
)
from ._cnab240_boleto import _boleto_segments, _validate_dda_flag
from ._cnab240_darj import _resolve_acbr_darj_compatibility
from ._cnab240_federal_tax import _ACBR_TAX_PAYMENTS, _resolve_acbr_federal_tax_compatibility
from ._cnab240_supplier import (
    _SupplierBatch, _acbr_supplier_segment_b_optional_text, _concession_segment,
)
from .diagnostics import Diagnostic, GenerationResult
from .inter_payroll import InterPayrollPayment, generate_inter_payroll
from ._pix import _STATIC_KEY_WITH_ALPHANUMERIC_CNPJ, _pix_address_kind, _pix_banking_data, _pix_registration, _transfer_b_fields
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment,
    IdentifiedParty, PaymentRemittance, PixTransferPayment, PostalAddress,
)


class _InterBatch(_SupplierBatch):
    def company_fields(self, company: Company) -> str:
        fields = super().company_fields(company)
        _require_account_representation(company.bank_account, allowed_types=(None, "01"))
        return fields


class _InterPixBatch(_InterBatch):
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
    _digits(account.branch_digit, 1, "branch_digit", exact=True)
    _digits(account.account_digit, 1, "account_digit", exact=True)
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
                                       j52_sacador_avalista=payment.sacador_avalista,
                                       tax_id_formatter=_tax_id_alphanumeric)
    form = "30" if payment.barcode.startswith("077") else "31"
    return records, "47" if payment.pix_key is not None else form, cents


_LAYOUT = _InterBatch(
    bank="077", name="Banco Inter", file_version="103", batch_version="000", debit_indicator="  ",
    ted_form="03", ted_chambers=("000", "018"), boleto_segments=_inter_boleto, allow_empty_agreement=True,
    allow_concession=True, pix_detail_count=3, pix_segments=_pix_segments, acbr_supplier_segment_c=True,
    registration_fn=_registration_alphanumeric,
)
_PIX_LAYOUT = _InterPixBatch(bank="077", name="Banco Inter", file_version="107", batch_version="046",
                             debit_indicator="  ", ted_form="03", pix_segments=_pix_segments)


def _current_reference(value: str, width: int, field: str) -> str:
    """Referências numéricas de J são alinhadas à direita com zeros."""
    return _digits("0" if value == "" else value, width, field)


def _current_company_address(result: GenerationResult, address: PostalAddress | None) -> GenerationResult:
    """Grava os dados opcionais da empresa no header do lote Inter atual."""
    if result.errors or address is None:
        return result
    try:
        if not isinstance(address, PostalAddress):
            raise _InvalidField("company_address", "Informe PostalAddress ou None para a empresa.")
        if address.neighborhood != "":
            raise _InvalidField("company_address.neighborhood", "O header Inter não tem campo para bairro.")
        optional = _acbr_supplier_segment_b_optional_text
        fields = "".join((
            optional(address.street, 30, "company_address.street"),
            "0" * 5 if address.number == "" else _digits(address.number, 5, "company_address.number"),
            optional(address.complement, 15, "company_address.complement"),
            optional(address.city, 20, "company_address.city"),
            "0" * 8 if address.postal_code == "" else _digits(address.postal_code, 8, "company_address.postal_code"),
            optional(address.state, 2, "company_address.state"),
        ))
        rows = result.content.decode("ascii").splitlines()
        rows[1] = rows[1][:142] + fields + rows[1][222:]
        return GenerationResult(content=("\r\n".join(rows) + "\r\n").encode("ascii"))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))


def _current_account(payment: AccountPayment, sequence: int,
                     address: PostalAddress | None) -> tuple[tuple[str, str], str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary) or not isinstance(beneficiary.bank_account, BankAccount):
        raise _InvalidField("beneficiary", "Informe o favorecido com conta bancária.")
    account = beneficiary.bank_account
    _require_account_representation(account, allowed_types=(None, "01", "02", "03"))
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "Deixe o DV combinado em branco no perfil atual Inter.")
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    if not bank.strip("0") or not _digits(account.account_number, 12, "account_number").strip("0"):
        raise _InvalidField("bank_account", "Informe banco e conta identificáveis do favorecido.")
    # A tabela atual exige DVs numéricos e a câmara 000 para crédito e TED.
    branch = _digits(account.branch_number, 5, "branch_number")
    branch_digit = _digits(account.branch_digit, 1, "branch_digit", exact=True)
    number = _digits(account.account_number, 12, "account_number")
    digit = _digits(account.account_digit, 1, "account_digit", exact=True)
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe câmara 000 no perfil atual Inter.")
    if payment.bb_conventional_b:
        raise _InvalidField("bb_conventional_b", "O complemento exclusivo do BB não é usado no Inter.")
    if bank == "077":
        if payment.transfer_method is not None or payment.transfer_code not in (None, "00010"):
            raise _InvalidField("transfer_method", "Crédito Inter usa finalidade 00010 e não admite TED ou DOC.")
        form, purpose = "01", "00010"
    else:
        if payment.transfer_method != "TED" or payment.transfer_code not in ("00004", "00005", "00010"):
            raise _InvalidField("transfer_code", "TED Inter exige finalidade 00004, 00005 ou 00010.")
        form, purpose = "03", payment.transfer_code
    ispb = "0" * 8 if payment.ispb is None else _digits(payment.ispb, 8, "ispb", exact=True)
    reference = " " * 20 if payment.reference == "" else _identifier(payment.reference, 20, "reference")
    cents = _cents(payment.amount)
    if address is None:
        address_fields = " " * 85 + "0" * 8 + " " * 2
    else:
        if not isinstance(address, PostalAddress):
            raise _InvalidField("beneficiary_addresses", "Informe PostalAddress ou None para cada favorecido.")
        optional = _acbr_supplier_segment_b_optional_text
        address_fields = "".join((
            optional(address.street, 35, "address.street"), optional(address.number, 5, "address.number"),
            optional(address.complement, 15, "address.complement"),
            optional(address.neighborhood, 15, "address.neighborhood"), optional(address.city, 15, "address.city"),
            "0" * 8 if address.postal_code == "" else _digits(address.postal_code, 8, "address.postal_code"),
            optional(address.state, 2, "address.state"),
        ))
    a = _record(
        "07700013", f"{sequence:05d}", "A000000", bank, branch, branch_digit, number, digit, " ",
        _text(beneficiary.name, 30, "name"), reference, _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 22,
        account.account_type or "01", " " * 18, purpose, " " * 6, " " * 10,
    )
    b = _record(
        "07700013", f"{sequence + 1:05d}", "B   ", _registration(beneficiary.tax_id),
        address_fields, " " * 105, ispb,
    )
    return (a, b), form, cents


def _current_boleto(payment: BoletoPayment, sequence: int, company: Company, document: str) -> tuple[list[str], str, int]:
    if payment.dda_linked:
        raise _InvalidField("dda_linked", "O manual Inter atual não documenta J53 no lote de pagamento.")
    if payment.pix_key is not None or payment.pix_txid is not None:
        _pix_address_kind(payment.pix_key, allow_https=True, static_keys=_STATIC_KEY_WITH_ALPHANUMERIC_CNPJ)
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "O J52 atual Inter reserva esta área em branco.")
    if not isinstance(payment.payer, IdentifiedParty) or payment.payer.tax_id != company.tax_id:
        raise _InvalidField("payer", "Informe a empresa pagadora no J52 atual Inter.")
    if len(company.tax_id) != 14:
        raise _InvalidField("company", "O J52 atual Inter exige CNPJ da empresa pagadora.")
    records, cents = _boleto_segments(
        payment, sequence, "077", payer_reference_formatter=_current_reference,
        our_number_formatter=_current_reference, additional_pix_j52=True, optional_txid=True,
    )
    # J52.188–240 recebe o documento explicitamente informado pelo integrador.
    records[0] = records[0][:222] + " " * 8 + records[0][230:]
    records[1] = records[1][:131] + " " * 56 + _digits(document, 53, "boleto_documents")
    form = "47" if payment.pix_key is not None else "30" if payment.barcode.startswith("077") else "31"
    return records, form, cents


def _current_build(remittance: PaymentRemittance | None, dda: bool,
                   boleto_documents: tuple[str, ...] | None,
                   beneficiary_addresses: tuple[PostalAddress | None, ...] | None) -> bytes:
    """Gera A/B, J/J52 ou O no layout Inter 107/046 do manual."""
    _validate_dda_flag(dda)
    if dda:
        raise _InvalidField("dda", "O manual Inter atual não documenta J53 no lote de pagamento.")
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute Inter não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe pelo menos um pagamento.")
    if isinstance(payments[0], BoletoPayment):
        record_count = sum(2 + (item.pix_key is not None or item.pix_txid is not None)
                           if isinstance(item, BoletoPayment) else 1 for item in payments)
    else:
        record_count = len(payments) * (2 if isinstance(payments[0], AccountPayment) else 1)
    if record_count > 99999:
        raise _InvalidField("payments", "O lote excede o limite de registros de detalhe.")
    if isinstance(payments[0], BoletoPayment):
        if not isinstance(boleto_documents, tuple) or len(boleto_documents) != len(payments):
            raise _InvalidField("boleto_documents", "Informe um documento numérico J52 para cada boleto.")
    elif boleto_documents is not None:
        raise _InvalidField("boleto_documents", "Documentos J52 exigem um lote de boletos convencionais.")
    if beneficiary_addresses is not None:
        if not isinstance(payments[0], AccountPayment):
            raise _InvalidField("beneficiary_addresses", "Endereços exigem um lote de pagamentos em conta ou TED.")
        if not isinstance(beneficiary_addresses, tuple) or len(beneficiary_addresses) != len(payments):
            raise _InvalidField("beneficiary_addresses", "Informe um endereço ou None para cada pagamento.")
    company = _PIX_LAYOUT.company_fields(remittance.company)
    details: list[str] = []
    total = 0
    form = None
    first_type = type(payments[0])
    for index, payment in enumerate(payments):
        try:
            if type(payment) is not first_type:
                raise _InvalidField("payments", "Separe modalidades de pagamento em lotes distintos.")
            if (isinstance(payment, (AccountPayment, ConcessionPayment)) or
                    (isinstance(payment, BoletoPayment) and payment.pix_key is None)):
                _date_field(payment.payment_date, "payment_date")
                if payment.payment_date.weekday() >= 5:
                    raise _InvalidField("payment_date", "Informe um dia útil e confira também os feriados.")
            sequence = len(details) + 1
            if isinstance(payment, AccountPayment):
                address = None if beneficiary_addresses is None else beneficiary_addresses[index]
                records, current_form, amount = _current_account(payment, sequence, address)
            elif isinstance(payment, BoletoPayment):
                records, current_form, amount = _current_boleto(payment, sequence, remittance.company,
                                                                 boleto_documents[index])
            elif isinstance(payment, ConcessionPayment):
                record, amount = _concession_segment(
                    payment, sequence, "077", our_number=_current_reference(payment.our_number, 20, "our_number"),
                )
                records, current_form = (record,), "11"
            else:
                raise _InvalidField("payments", "O perfil atual aceita conta, boleto convencional ou arrecadação.")
            if form is not None and form != current_form:
                raise _InvalidField("payments", "Separe as formas de lançamento em lotes distintos.")
            details.extend(records)
            total += amount
            form = current_form
        except _InvalidField as error:
            error.reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
            raise
    header = _record(
        "07700000", " " * 9, company, "BANCO INTER".ljust(30), " " * 10, "1",
        _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "107", "01600", " " * 69,
    )
    batch = _record("07700011C20", form, "046 ", company, " " * 70, "00000", " " * 35,
                    "00000000", "  ", "  ", " " * 16)
    return _PIX_LAYOUT.finish_file("077", header, batch, details, total)


class InterPagForGenerator:
    """Remessa Banco Inter CNAB 240 para pagamentos, cobrança, arrecadação e tributos."""

    def generate_payroll(self, remittance: PaymentRemittance | None, *,
                         company_address: PostalAddress | None = None) -> GenerationResult:
        """Gera folha Inter 107/046, com data de crédito explicitada por empregado."""
        return generate_inter_payroll(self, remittance, company_address=company_address)

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False, tax_profile: str | None = None,
        darj_profile: str | None = None, layout: str | None = None,
        boleto_documents: tuple[str, ...] | None = None,
        beneficiary_addresses: tuple[PostalAddress | None, ...] | None = None,
        company_address: PostalAddress | None = None,
    ) -> GenerationResult:
        if layout not in (None, "current_107"):
            return GenerationResult(errors=(Diagnostic("invalid_field", "Informe layout=current_107 ou omita a opção.", "layout"),))
        if boleto_documents is not None and layout != "current_107":
            return GenerationResult(errors=(Diagnostic("invalid_field", "Documentos J52 exigem layout=current_107.", "boleto_documents"),))
        if beneficiary_addresses is not None and layout != "current_107":
            return GenerationResult(errors=(Diagnostic("invalid_field", "Endereços exigem layout=current_107.", "beneficiary_addresses"),))
        if company_address is not None and layout != "current_107":
            return GenerationResult(errors=(Diagnostic("invalid_field", "Endereço da empresa exige layout=current_107.", "company_address"),))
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
        if layout == "current_107":
            if tax or darj:
                return GenerationResult(errors=(Diagnostic("invalid_field", "Tributos N exigem o perfil legado.", "layout"),))
            if (isinstance(remittance, PaymentRemittance) and isinstance(remittance.payments, tuple)
                    and remittance.payments and isinstance(remittance.payments[0], PixTransferPayment)):
                if boleto_documents is not None:
                    return GenerationResult(errors=(Diagnostic("invalid_field", "Documentos J52 exigem lote de boletos.", "boleto_documents"),))
                if beneficiary_addresses is not None:
                    return GenerationResult(errors=(Diagnostic("invalid_field", "Endereços exigem lote de conta ou TED.", "beneficiary_addresses"),))
                return _current_company_address(_PIX_LAYOUT.generate(remittance, dda=dda), company_address)
            try:
                return _current_company_address(
                    GenerationResult(content=_current_build(remittance, dda, boleto_documents, beneficiary_addresses)),
                    company_address,
                )
            except _InvalidField as error:
                return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
            except _InvalidRecordWidth as error:
                return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
        if darj:
            return replace(_LAYOUT, acbr_darj_only=True, service="22").generate(remittance, dda=dda)
        if tax:
            return replace(_LAYOUT, acbr_tax_only=True, service="22").generate(remittance, dda=dda)
        if (isinstance(remittance, PaymentRemittance) and isinstance(remittance.payments, tuple)
                and remittance.payments and isinstance(remittance.payments[0], PixTransferPayment)):
            return _PIX_LAYOUT.generate(remittance, dda=dda)
        return _LAYOUT.generate(remittance, dda=dda)

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, dda: bool = False,
        tax_profile: str | None = None, darj_profile: str | None = None, layout: str | None = None,
        boleto_documents: tuple[tuple[str, ...] | None, ...] | None = None,
        beneficiary_addresses: tuple[tuple[PostalAddress | None, ...] | None, ...] | None = None,
        company_addresses: tuple[PostalAddress | None, ...] | None = None,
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
            if boleto_documents is not None and (not isinstance(boleto_documents, tuple)
                                                  or len(boleto_documents) != len(remittances)):
                raise _InvalidField("boleto_documents", "Informe uma entrada de documentos J52 por lote.")
            if beneficiary_addresses is not None and (not isinstance(beneficiary_addresses, tuple)
                                                       or len(beneficiary_addresses) != len(remittances)):
                raise _InvalidField("beneficiary_addresses", "Informe uma entrada de endereços por lote.")
            if company_addresses is not None and (not isinstance(company_addresses, tuple)
                                                    or len(company_addresses) != len(remittances)):
                raise _InvalidField("company_addresses", "Informe um endereço de empresa ou None por lote.")
            def first_is(remittance, types):
                return (isinstance(remittance.payments, tuple) and bool(remittance.payments)
                        and isinstance(remittance.payments[0], types))

            tax_types = _ACBR_TAX_PAYMENTS
            if tax and not any(first_is(remittance, tax_types) for remittance in remittances):
                raise _InvalidField("tax_profile", "O perfil tributário exige um lote de GPS ou DARF.")
            if darj and not any(first_is(remittance, DarjPayment) for remittance in remittances):
                raise _InvalidField("darj_profile", "O perfil DARJ exige um lote de DARJ.")
            files = []
            for index, remittance in enumerate(remittances):
                if first_is(remittance, InterPayrollPayment):
                    if dda or layout != "current_107" or (boleto_documents is not None and boleto_documents[index] is not None) or (beneficiary_addresses is not None and beneficiary_addresses[index] is not None):
                        raise _InvalidField("payments", "Folha exige layout atual e dados próprios, sem DDA ou opções de boleto/fornecedor.")
                    result = self.generate_payroll(remittance, company_address=None if company_addresses is None else company_addresses[index])
                else:
                    result = self.generate(
                        remittance, dda=dda,
                        tax_profile=tax_profile if first_is(remittance, tax_types) else None,
                        darj_profile=darj_profile if first_is(remittance, DarjPayment) else None,
                        layout=layout,
                        boleto_documents=None if boleto_documents is None else boleto_documents[index],
                        beneficiary_addresses=None if beneficiary_addresses is None else beneficiary_addresses[index],
                        company_address=None if company_addresses is None else company_addresses[index],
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
