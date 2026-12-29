"""Remessa Sicredi CNAB 240, versões 082 de arquivo e 042 de lote."""

from dataclasses import dataclass, replace
from datetime import datetime
import re

from ._account_return import aligned_identifier
from ._cnab240_transfer_042 import _TransferBatch042
from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits, _identifier,
    _record, _registration, _registration_alphanumeric, _require_account_representation, _require_batch_remittances, _tax_id, _tax_id_alphanumeric, _text, _zero_padded_reference,
)
from ._cnab240_darj import _darj_segment
from ._cnab240_acbr_vehicle_tax import _VEHICLE_TAX_PAYMENTS, _vehicle_tax_segment
from ._cnab240_federal_tax import _acbr_federal_tax_profile, _darf_contributor, _federal_tax_segment, _resolve_acbr_federal_tax_compatibility
from ._cnab240_supplier import (
    _acbr_supplier_segment_b_address, _acbr_supplier_segment_b_record, _append_acbr_supplier_segment_c,
    _concession_segment, _preflight_acbr_supplier_details, _supplier_document_warnings,
    _unpack_acbr_supplier_payment,
)
from ._cnab240_boleto import _account_or_boleto_details, _boleto_segments, _conventional_boleto, _payer_reference
from ._pix import _CNPJ, _SISPAG_STATIC_KEY, _pix_address_kind, _pix_banking_data, _transfer_b_fields
from ._sicredi_cancellation import cancellation, cancellation_batches
from ._sicredi_legacy_cancellation import legacy_cancellation
from .sicredi_account_return import _SICREDI_TED_PURPOSES
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AccountPayment, AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarfContributorPayment, DarfPayment, DarfSimplesPayment,
    DarjPayment, DpvatPayment, GpsPayment, IdentifiedParty, IpvaPayment, LicensingPayment, PaymentRemittance,
    PixTransferPayment, PostalAddress, SicrediAccountDocument,
)


def _bank_reference(value: str, width: int, field: str) -> str:
    if value not in ("", " " * width):
        raise _InvalidField(field, "Deixe em branco o número do documento do banco na remessa.")
    return " " * width


def _boleto(payment: BoletoPayment, sequence: int, *, j52_movement: str = "01", tax_id_formatter=_tax_id_alphanumeric) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(
            payment, sequence, "748", our_number_formatter=_bank_reference, j52_movement=j52_movement,
            tax_id_formatter=tax_id_formatter,
        )
    if _pix_address_kind(payment.pix_key, allow_https=True) != "dynamic":
        raise _InvalidField("pix_key", "Informe a URL de uma cobrança Pix dinâmica.")
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "O J52 Pix reserva esse campo para a URL.")
    txid = payment.pix_txid
    if txid not in (None, "") and not (
        isinstance(txid, str) and txid.isascii() and txid.isalnum() and 26 <= len(txid) <= 30
    ):
        raise _InvalidField("pix_txid", "Omita o TXID ou informe 26 a 30 caracteres alfanuméricos.")
    records, cents = _boleto_segments(
        payment, sequence, "748", payer_reference_formatter=_payer_reference,
        our_number_formatter=_bank_reference, optional_txid=True, j52_movement=j52_movement, qr_blank_barcode=True,
        tax_id_formatter=tax_id_formatter,
    )
    return records, "47", cents


def _current_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    return _boleto(payment, sequence, j52_movement="00", tax_id_formatter=_tax_id_alphanumeric)


_TAX_FORMS = {ConcessionPayment: "11", GpsPayment: "17", DarfPayment: "16", DarfSimplesPayment: "18",
              DarjPayment: "21", IpvaPayment: "25", DpvatPayment: "27", LicensingPayment: "26"}
_CURRENT_TAX_PAYMENTS = (GpsPayment, DarfPayment, DarfSimplesPayment, DarfContributorPayment)
_CURRENT_PIX_KEYS = re.compile(_SISPAG_STATIC_KEY.pattern + "|" + _CNPJ.pattern)


class _SicrediLegacySupplierLayout:
    bank = "748"
    name = "Sicredi legado"
    acbr_supplier_segment_b = True
    acbr_supplier_segment_c = True

    @staticmethod
    def acbr_supplier_segment_b_tail(segment, form, government_unit):
        notice = _digits(segment.beneficiary_notice, 1, "beneficiary_notice", exact=True)
        ispb = "00000000" if segment.ispb is None else _digits(segment.ispb, 8, "ispb", exact=True)
        return notice + government_unit + ispb


_LEGACY_SUPPLIER_LAYOUT = _SicrediLegacySupplierLayout()


class _SicrediRichSegmentRegistration:
    """Aplica a inscrição alfanumérica somente na montagem do A/B rico."""

    def __init__(self, batch):
        self.batch = batch

    def __getattr__(self, name):
        return getattr(self.batch, name)

    _registration_field = staticmethod(_registration_alphanumeric)


def _has_rich_b(entry):
    if isinstance(entry, AcbrSupplierSegmentCPayment):
        entry = entry.payment
    return isinstance(entry, AcbrSupplierSegmentBPayment)


def _current_identifier(value: str, width: int, field: str) -> None:
    if not aligned_identifier(_text(value, width, field)):
        raise _InvalidField(field, "Informe um texto identificável e alinhado à esquerda.")


def _current_payer_reference(value: str) -> None:
    if value != "" and not aligned_identifier(_identifier(value, 20, "payer_reference")):
        raise _InvalidField("payer_reference", "Informe um Seu Número identificável e alinhado à esquerda.")


def _underlying_tax(payment):
    """Mantém a modalidade ao descrever um contribuinte alternativo."""
    return payment.payment if type(payment) is DarfContributorPayment else payment


def _tax_segment(
    payment: ConcessionPayment | GpsPayment | DarfPayment | DarfSimplesPayment | DarjPayment |
             IpvaPayment | DpvatPayment | LicensingPayment, sequence: int,
    *, allow_alphanumeric_cnpj: bool = False,
) -> tuple[str, int]:
    contributor = None
    if type(payment) is DarfContributorPayment:
        payment, contributor = _darf_contributor(payment)
    reference = (" " * 20 if payment.payer_reference == ""
                 else _identifier(payment.payer_reference, 20, "payer_reference"))
    our_number = _bank_reference(payment.our_number, 20, "our_number")
    if isinstance(payment, ConcessionPayment):
        return _concession_segment(payment, sequence, "748", payer_reference=reference, our_number=our_number)
    if isinstance(payment, _VEHICLE_TAX_PAYMENTS):
        detail, cents = _vehicle_tax_segment(payment, sequence, "748", reference, our_number, " " * 10)
        revenue = f"{int(_digits(payment.revenue_code, 6, 'revenue_code')):04d}".ljust(6)
        return detail[:110] + revenue + detail[116:], cents
    if isinstance(payment, DarjPayment):
        revenue_number = int(_digits(payment.revenue_code, 6, "revenue_code"))
        return _darj_segment(
            payment, sequence, "748", revenue=f"{revenue_number:04d}".ljust(6), payer_reference=reference,
            our_number=our_number,
            registration=_zero_padded_reference(payment.state_registration, 8, "state_registration"),
            origin=_zero_padded_reference(payment.origin_document, 16, "origin_document"),
            period=_digits(payment.period_or_installment, 6, "period_or_installment"), occurrences=" " * 10,
        )
    revenue = "6106" if isinstance(payment, DarfSimplesPayment) else _digits(payment.revenue_code, 4, "revenue_code")
    segment = _federal_tax_segment(payment, sequence, "748", revenue + "  ", reference, our_number, " " * 10,
                                  allow_thirteenth_salary=True, darf_contributor_override=contributor,
                                  allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    if isinstance(payment, GpsPayment):
        if payment.other_entities_amount != 0:
            raise _InvalidField("other_entities_amount", "A GPS Sicredi exige zero para outras entidades.")
        if payment.monetary_update_amount != 0:
            raise _InvalidField("monetary_update_amount", "A GPS Sicredi exige atualização monetária zero.")
        for kind, width in (("CNPJ", 14), ("CPF", 11), ("NIT_PIS_PASEP", 11), ("CEI", 12)):
            if payment.contributor_type == kind:
                if (allow_alphanumeric_cnpj and kind == "CNPJ" and isinstance(payment.contributor_id, str)
                        and any(char.isalpha() for char in payment.contributor_id)):
                    _tax_id_alphanumeric(payment.contributor_id, "contributor_id")
                else:
                    _digits(payment.contributor_id, width, "contributor_id", exact=True)
                break
    return segment


def _pix_destination(account: BankAccount, *, substitute_blank_digit: bool = True) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    bank_code = _digits(account.bank_code, 3, "bank_code", exact=True)
    branch_number = _digits(account.branch_number, 5, "branch_number")
    account_number = _digits(account.account_number, 12, "account_number")
    for field, value in (("bank_code", bank_code), ("branch_number", branch_number), ("account_number", account_number)):
        if not value.strip("0"):
            raise _InvalidField(field, "Informe dados bancários identificáveis do favorecido.")
    if account.account_digit == " " and substitute_blank_digit:
        account = replace(account, account_digit="0")
    combined = None if account.branch_account_digit == " " else account.branch_account_digit
    return bank_code + _account(
        account, combined, allow_blank_branch_digit=True,
    )


def _pix_fields(payment: PixTransferPayment, *, registration_fn=_registration,
                allow_missing_tax_id: bool = False,
                substitute_blank_banking_digit: bool = True) -> tuple[IdentifiedParty | Beneficiary, str, str | None, str | None]:
    beneficiary = payment.beneficiary
    if (isinstance(beneficiary, Beneficiary) and isinstance(beneficiary.bank_account, BankAccount)
            and beneficiary.bank_account.payment_account_number is not None):
        raise _InvalidField("payment_account_number", "O Pix Sicredi não representa um número de conta de pagamento separado.")
    if payment.pix_key is None:
        if not isinstance(beneficiary, Beneficiary):
            raise _InvalidField("beneficiary", "Informe um favorecido com conta bancária para o Pix por dados bancários.")
        account = beneficiary.bank_account
        destination = _pix_destination(account, substitute_blank_digit=substitute_blank_banking_digit)
        registration, banking_block = _pix_banking_data(beneficiary.tax_id, payment.ispb, account.account_type,
                                                         registration_fn=registration_fn)
        return beneficiary, registration, destination, banking_block
    if not isinstance(beneficiary, (IdentifiedParty, Beneficiary)):
        raise _InvalidField("beneficiary", "Informe o favorecido da chave Pix.")
    if allow_missing_tax_id and beneficiary.tax_id == "":
        # O segmento B classifica e valida a chave; chave CPF/CNPJ não pode ser vazia.
        return beneficiary, "0" * 15, None, None
    return beneficiary, registration_fn(beneficiary.tax_id), None, None


def _pix_segment_b(payment: PixTransferPayment, sequence: int, registration: str, banking_block: str | None,
                   *, static_keys=_SISPAG_STATIC_KEY) -> str:
    if banking_block is None:
        fields = _transfer_b_fields(
            payment, registration, static_keys=static_keys, reserved_width=30,
            message_width=65, key_width=99, allow_txid=True, document_in_registration_only=True,
        )
        return _record("74800013", f"{sequence + 1:05d}", fields, " " * 14)
    if payment.message != "":
        raise _InvalidField("message", "Deixe a mensagem vazia no Pix por dados bancários.")
    txid = " " * 30 if payment.pix_txid in (None, "") else _identifier(payment.pix_txid, 30, "pix_txid")
    return _record("74800013", f"{sequence + 1:05d}", "B05 ", registration, txid, " " * 5, banking_block, " " * 149)


@dataclass(frozen=True)
class _SicrediBatch(_TransferBatch042):
    historical_taxes: bool = False
    allow_alphanumeric_tax_cnpj: bool = False

    def _company_fields(self, company: Company) -> str:
        fields = super()._company_fields(company)
        _require_account_representation(company.bank_account, allowed_types=(None, "01"))
        return fields

    def _pix_segments(self, payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], int]:
        beneficiary, registration, destination, banking_block = _pix_fields(payment)
        if destination is None:
            destination = "0" * 8 + " " + "0" * 13 + " "
            if isinstance(beneficiary, Beneficiary):
                destination = _pix_destination(beneficiary.bank_account)

        cents = _cents(payment.amount)
        a = self._segment_a(payment, sequence, cents, "009", destination, " " * 7)
        return (a, _pix_segment_b(payment, sequence, registration, banking_block)), cents

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        payments = remittance.payments
        if self.file_layout == "082" and self.batch_layout == "042" and any(map(_has_rich_b, payments)):
            return self._rich_supplier_details(remittance)
        first_payment = _underlying_tax(payments[0])
        first_type = next((kind for kind in (PixTransferPayment, *_TAX_FORMS) if isinstance(first_payment, kind)), None)
        if first_type is None:
            return super()._batch_details(remittance, dda)
        if first_type in (DarjPayment, *_VEHICLE_TAX_PAYMENTS) and not self.historical_taxes:
            raise _InvalidField("payments", "DARJ e tributos veiculares Sicredi exigem historical_taxes=True para o leiaute histórico.")
        if len(payments) > 10000:
            raise _InvalidField("payments", "O lote Sicredi admite até 10000 pagamentos desta modalidade.")
        records = []
        total = 0
        for payment in payments:
            try:
                if not isinstance(_underlying_tax(payment), first_type):
                    raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
                sequence = len(records) + 1
                if isinstance(payment, PixTransferPayment):
                    details, cents = self._pix_segments(payment, sequence)
                    records.extend(details)
                else:
                    record, cents = _tax_segment(payment, sequence, allow_alphanumeric_cnpj=self.allow_alphanumeric_tax_cnpj)
                    records.append(record)
            except _InvalidField as error:
                original = _underlying_tax(payment)
                error.reference = getattr(original, "payer_reference", getattr(original, "reference", None))
                raise
            total += cents
        if first_type is PixTransferPayment:
            return records, "20", "45", total
        return records, "22", _TAX_FORMS[first_type], total

    def _rich_supplier_details(self, remittance: PaymentRemittance) -> tuple[list[str], str, str, int]:
        prepared = tuple(_unpack_acbr_supplier_payment(entry, _LEGACY_SUPPLIER_LAYOUT)
                         for entry in remittance.payments)
        _preflight_acbr_supplier_details(prepared)
        entries = iter(prepared)
        rich_registration = _SicrediRichSegmentRegistration(self)

        def account_segments(payment, sequence):
            _payment, segments_b, _retentions = next(entries)
            if segments_b is None:
                return self._segments(payment, sequence, remittance.company.tax_id)
            return _TransferBatch042._segments(rich_registration, payment, sequence, remittance.company.tax_id)

        def append_details(records, payment, sequence, index):
            _payment, segments_b, retentions = prepared[index]
            if segments_b is not None:
                if payment.ispb is not None and (not segments_b or any(s.ispb != payment.ispb for s in segments_b)):
                    raise _InvalidField("ispb", "Informe o ISPB do pagamento em todos os segmentos B.")
                records = (records[0], *(
                    _acbr_supplier_segment_b_record(
                        segment, sequence + offset + 1, _LEGACY_SUPPLIER_LAYOUT, "",
                        registration_fn=_registration_alphanumeric,
                    ) for offset, segment in enumerate(segments_b)
                ))
            return _append_acbr_supplier_segment_c(records, self.bank_code, sequence, retentions)

        details, form, total = _account_or_boleto_details(
            tuple(payment for payment, _segments, _retentions in prepared),
            account_segments, None,
            account_record_extension=append_details,
        )
        return details, "20", form, total


@dataclass(frozen=True)
class _SicrediCurrentBatch(_SicrediBatch):
    """Campos de origem compartilhados pelos perfis atuais Sicredi."""

    def _registration_field(self, tax_id: str) -> str:
        return _registration_alphanumeric(tax_id)

    def _company_fields(self, company: Company) -> str:
        fields = super()._company_fields(company)
        agreement = _identifier(company.agreement_code, 4, "agreement_code")
        for field, value in (
            ("tax_id", fields[1:15].strip("0")),
            ("agreement_code", aligned_identifier(agreement)),
            ("branch_number", fields[35:40].strip("0")),
            ("account_number", fields[41:53].strip("0")),
            ("account_digit", fields[53].isdigit()),
            ("name", aligned_identifier(fields[55:85])),
        ):
            if not value:
                raise _InvalidField(field, "Informe dados de origem identificáveis no perfil atual Sicredi.")
        return fields[:15] + agreement.ljust(20) + fields[35:]


@dataclass(frozen=True)
class _SicrediCurrentBoletoBatch(_SicrediCurrentBatch):
    """Perfil 089/040, com J e J52 para boleto ou QR dinâmico."""

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        if dda:
            raise _InvalidField("dda", "O perfil atual Sicredi não possui J53 documentado.")
        for payment in remittance.payments:
            if not isinstance(payment, BoletoPayment):
                raise _InvalidField("payments", "O perfil 089/040 aceita somente boletos ou QR dinâmico.")
            try:
                if payment.dda_linked:
                    raise _InvalidField("dda_linked", "O perfil atual Sicredi não possui J53 documentado.")
                _current_identifier(payment.beneficiary_name, 30, "beneficiary_name")
                _current_payer_reference(payment.payer_reference)
                for party, field in ((payment.payer, "payer"), (payment.beneficiary, "beneficiary")):
                    if not isinstance(party, IdentifiedParty):
                        raise _InvalidField(field, "Informe o nome e CPF ou CNPJ.")
                    _current_identifier(party.name, 40, f"{field}.name")
            except _InvalidField as error:
                error.reference = payment.payer_reference
                raise
        return super()._batch_details(remittance, dda)


@dataclass(frozen=True)
class _SicrediCurrentConcessionBatch(_SicrediCurrentBatch):
    """Perfil atual Sicredi 089/012 para arrecadação O-only."""

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        for payment in remittance.payments:
            if not isinstance(payment, ConcessionPayment):
                raise _InvalidField("payments", "O perfil Sicredi 089/012 aceita somente contas de arrecadação.")
            try:
                _current_identifier(payment.concessionaire_name, 30, "concessionaire_name")
                _current_payer_reference(payment.payer_reference)
            except _InvalidField as error:
                error.reference = payment.payer_reference
                raise
        return super()._batch_details(remittance, dda)


@dataclass(frozen=True)
class _SicrediCurrentTaxBatch(_SicrediCurrentBatch):
    """Perfil atual Sicredi 089/012 para GPS, DARF e DARF Simples."""

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        for entry in remittance.payments:
            payment = _underlying_tax(entry)
            reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            try:
                if type(entry) is DarfContributorPayment:
                    payment, _ = _darf_contributor(entry)
                if not isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment)):
                    raise _InvalidField(
                        "payments", "O perfil atual Sicredi 089/012 aceita somente GPS, DARF ou DARF Simples.",
                    )
                _acbr_federal_tax_profile(payment)
                name = payment.contributor_name if isinstance(payment, GpsPayment) else payment.taxpayer_name
                _current_identifier(name, 30, "contributor_name" if isinstance(payment, GpsPayment) else "taxpayer_name")
                _current_payer_reference(payment.payer_reference)
            except _InvalidField as error:
                error.reference = reference
                raise
        return super()._batch_details(remittance, dda)


@dataclass(frozen=True)
class _SicrediCurrentPixBatch(_SicrediCurrentBatch):
    """Perfil atual Sicredi 089/045 para Pix A/B por chave ou dados bancários."""

    def _pix_segments(self, payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], int]:
        beneficiary, registration, destination, banking_block = _pix_fields(
            payment, registration_fn=_registration_alphanumeric, allow_missing_tax_id=True,
            substitute_blank_banking_digit=False,
        )
        if destination is None:
            destination = "0" * 8 + " " + "0" * 13 + " "
            if isinstance(beneficiary, Beneficiary):
                destination = _pix_destination(beneficiary.bank_account, substitute_blank_digit=False)
                if beneficiary.bank_account.account_type is not None:
                    raise _InvalidField("account_type", "O tipo de conta não é representado no Pix por chave Sicredi.")
        reference = _identifier(payment.reference, 20, "reference")
        if not aligned_identifier(reference):
            raise _InvalidField("reference", "Informe um Seu Número identificável e alinhado à esquerda.")
        cents = _cents(payment.amount)
        a = _record(
            self.bank_code, "00013", f"{sequence:05d}", "A000", "009", destination,
            _text(beneficiary.name, 30, "name"), reference,
            _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
            " " * 20, "0" * 23, " " * 42, " " * 5, " " * 5, "0", " " * 10,
        )
        return (a, _pix_segment_b(payment, sequence, registration, banking_block,
                                  static_keys=_CURRENT_PIX_KEYS)), cents


@dataclass(frozen=True)
class _SicrediCurrentAccountBatch(_SicrediCurrentBatch):
    """Perfil atual Sicredi 089/045 para crédito, TED ou Ordem de Pagamento A/B."""

    def _beneficiary_fields(self, payment: AccountPayment) -> tuple[Beneficiary, str, str, str, str, str, int]:
        if payment.bb_conventional_b is not False:
            raise _InvalidField("bb_conventional_b", "O perfil Sicredi não aceita complemento exclusivo do Banco do Brasil.")
        beneficiary = payment.beneficiary
        if not isinstance(beneficiary, Beneficiary):
            raise _InvalidField("beneficiary", "Informe o favorecido.")
        account = beneficiary.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
        if account.account_type not in (None, "01"):
            raise _InvalidField("account_type", "O perfil atual Sicredi aceita somente conta corrente.")
        if account.payment_account_number is not None:
            raise _InvalidField("payment_account_number", "O perfil atual Sicredi não aceita número de conta de pagamento.")
        name = _text(beneficiary.name, 30, "name")
        if not name.strip(" 0"):
            raise _InvalidField("name", "Informe o nome do favorecido.")
        destination = _digits(account.bank_code, 3, "bank_code", exact=True)
        branch_number = _digits(account.branch_number, 5, "branch_number")
        account_number = _digits(account.account_number, 12, "account_number")
        for field, value in (("bank_code", destination), ("branch_number", branch_number),
                             ("account_number", account_number)):
            if not value.strip("0"):
                raise _InvalidField(field, "Informe dados bancários identificáveis do favorecido.")
        combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
        destination_fields = destination + _account(account, combined_digit, allow_blank_branch_digit=True)
        reference = _identifier(payment.reference, 20, "reference")
        if not aligned_identifier(reference):
            raise _InvalidField("reference", "Informe um Seu Número identificável e alinhado à esquerda.")
        return beneficiary, name, destination, account_number, destination_fields, reference, _cents(payment.amount)

    def _records(self, payment: AccountPayment, sequence: int, beneficiary: Beneficiary, chamber: str,
                 name: str, destination_fields: str, reference: str, cents: int, purpose: str,
                 ispb: str | None = None) -> tuple[str, str]:
        a = _record(
            self.bank_code, "00013", f"{sequence:05d}", "A000", chamber, destination_fields,
            name, reference,
            _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
            " " * 20, "0" * 23, " " * 42, purpose, " " * 5, "0", " " * 10,
        )
        b = _record(
            self.bank_code, "00013", f"{sequence + 1:05d}", "B   ", self._registration_field(beneficiary.tax_id),
            " " * 30, "00000", " " * 50, "00000000", "  ", "0" * 83, " " * 15, "0",
            " " * 6 + (" " * 8 if ispb is None else ispb),
        )
        return a, b

    def _segments(self, payment: AccountPayment, sequence: int) -> tuple[str, str, str, int]:
        if payment.transfer_method == "OP":
            if payment.clearing_house_code != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para Ordem de Pagamento.")
            if payment.transfer_code is not None:
                raise _InvalidField("transfer_code", "Ordem de Pagamento não admite finalidade TED/DOC.")
            if payment.ispb is not None:
                raise _InvalidField("ispb", "Ordem de Pagamento não admite ISPB.")
            beneficiary, name, _, _, destination_fields, reference, cents = self._beneficiary_fields(payment)
            if cents > 1_000_000:
                raise _InvalidField("amount", "O valor da Ordem de Pagamento não pode exceder R$ 10.000,00.")
            a, b = self._records(payment, sequence, beneficiary, "000", name, destination_fields, reference, cents, " " * 5)
            return a, b, "10", cents

        beneficiary, name, destination, account_number, destination_fields, reference, cents = self._beneficiary_fields(payment)
        if destination == self.bank_code:
            if payment.transfer_method is not None:
                raise _InvalidField("transfer_method", "Crédito interno não admite modalidade TED/DOC.")
            if payment.clearing_house_code != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
            if payment.transfer_code is not None:
                raise _InvalidField("transfer_code", "Crédito interno não admite finalidade TED/DOC.")
            if payment.ispb is not None:
                raise _InvalidField("ispb", "Crédito interno não admite ISPB.")
            if len(account_number.lstrip("0")) > 6:
                raise _InvalidField("account_number", "O crédito em conta Sicredi aceita até seis dígitos significativos.")
            a, b = self._records(payment, sequence, beneficiary, "000", name, destination_fields, reference, cents, " " * 5)
            return a, b, "01", cents

        if payment.transfer_method != "TED":
            raise _InvalidField("transfer_method", "O perfil Sicredi 089/045 aceita TED para outro banco.")
        if payment.clearing_house_code == "018":
            if payment.ispb is not None:
                raise _InvalidField("clearing_house_code", "Informe a câmara 888 para TED por ISPB.")
            chamber, ispb = "018", None
        elif payment.clearing_house_code == "888":
            if payment.ispb is None:
                raise _InvalidField("ispb", "Informe o ISPB para TED na câmara 888.")
            ispb = _digits(payment.ispb, 8, "ispb", exact=True)
            if not ispb.strip("0"):
                raise _InvalidField("ispb", "Informe um ISPB diferente de zero para TED na câmara 888.")
            chamber = "888"
        else:
            raise _InvalidField("clearing_house_code", "Informe a câmara 018 para TED por COMPE ou 888 por ISPB.")
        purpose = _digits(payment.transfer_code, 5, "transfer_code", exact=True)
        if purpose not in _SICREDI_TED_PURPOSES:
            raise _InvalidField("transfer_code", "Informe uma finalidade TED aceita pelo Sicredi.")
        a, b = self._records(payment, sequence, beneficiary, chamber, name, destination_fields, reference, cents, purpose, ispb)
        return a, b, "41", cents

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        first = remittance.payments[0]

        def account_segments(payment: AccountPayment, sequence: int) -> tuple[str, str, str, int]:
            if isinstance(first, AccountPayment) and payment.transfer_method != first.transfer_method:
                raise _InvalidField("transfer_method", "Separe crédito interno, TED e Ordem de Pagamento em lotes distintos.")
            return self._segments(payment, sequence)

        details, form, total = _account_or_boleto_details(remittance.payments, account_segments, None)
        return details, "20", form, total


@dataclass(frozen=True)
class _SicrediPayrollBatch(_SicrediBatch):
    """Perfil Sicredi de folha salarial 082/C/30/01/042."""

    cancellation: bool = False

    def _company_fields(self, company: Company) -> str:
        fields = super()._company_fields(company)
        agreement = _identifier(company.agreement_code, 7, "agreement_code")
        for field, value in (
            ("tax_id", fields[1:15].strip("0")),
            ("agreement_code", aligned_identifier(agreement)),
            ("branch_number", fields[35:40].strip("0")),
            ("account_number", fields[41:53].strip("0")),
            ("account_digit", fields[53].isdigit()),
            ("name", aligned_identifier(fields[55:85])),
        ):
            if not value:
                raise _InvalidField(field, "Informe dados de origem identificáveis para a folha Sicredi.")
        return fields[:15] + agreement + " " * 13 + fields[35:]

    @staticmethod
    def _reference(value: str) -> str:
        if value == "":
            return " " * 20
        reference = _identifier(value, 20, "reference")
        if not aligned_identifier(reference):
            raise _InvalidField("reference", "Informe uma referência identificável e alinhada à esquerda.")
        return reference

    def _records(self, payment: AccountPayment, sequence: int, reference: str) -> tuple[str, str, int]:
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payments", "A folha Sicredi aceita somente pagamentos em conta.")
        beneficiary = payment.beneficiary
        if not isinstance(beneficiary, Beneficiary):
            raise _InvalidField("beneficiary", "Informe o empregado com conta Sicredi.")
        account = beneficiary.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta salário do empregado.")
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "A folha Sicredi não aceita TED, DOC ou Ordem de Pagamento.")
        if payment.clearing_house_code != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para a folha Sicredi.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "A folha Sicredi não aceita finalidade de transferência.")
        if payment.ispb is not None:
            raise _InvalidField("ispb", "A folha Sicredi não aceita ISPB.")
        if payment.bb_conventional_b:
            raise _InvalidField("bb_conventional_b", "A folha Sicredi não aceita o segmento B convencional do Banco do Brasil.")
        if account.account_type not in (None, "01"):
            raise _InvalidField("account_type", "A folha Sicredi aceita somente conta corrente salário.")
        if account.payment_account_number is not None:
            raise _InvalidField("payment_account_number", "A folha Sicredi não aceita conta de pagamento.")

        destination = _digits(account.bank_code, 3, "bank_code", exact=True)
        if destination != self.bank_code:
            raise _InvalidField("bank_code", "Informe uma conta salário Sicredi (748) do empregado.")
        branch_number = _digits(account.branch_number, 5, "branch_number")
        account_number = _digits(account.account_number, 12, "account_number")
        for field, value in (("branch_number", branch_number), ("account_number", account_number)):
            if not value.strip("0"):
                raise _InvalidField(field, "Informe dados bancários identificáveis do empregado.")
        cpf = _digits(beneficiary.tax_id, 11, "tax_id", exact=True)
        if not cpf.strip("0"):
            raise _InvalidField("tax_id", "Informe o CPF identificável do empregado.")
        name = _text(beneficiary.name, 30, "name")
        if not aligned_identifier(name):
            raise _InvalidField("name", "Informe o nome identificável do empregado.")
        combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
        destination_fields = destination + _account(account, combined_digit, allow_blank_branch_digit=True)
        cents = _cents(payment.amount)
        command = "A999" if self.cancellation else "A000"
        a = _record(
            self.bank_code, "00013", f"{sequence:05d}", command, "000", destination_fields, name, reference,
            _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
            " " * 20, "0" * 23, " " * 40, " " * 7, " " * 5, " ", " " * 10,
        )
        b = _record(
            self.bank_code, "00013", f"{sequence + 1:05d}", "B   ", "1" + cpf.zfill(14),
            " " * 30, "00000", " " * 50, "00000000", "  ", "0" * 83, " " * 15, " ",
            "000000", "00000000",
        )
        return a, b, cents

    def _batch_details(self, remittance: PaymentRemittance, dda: bool) -> tuple[list[str], str, str, int]:
        details: list[str] = []
        total = 0
        references: set[str] = set()
        for payment in remittance.payments:
            try:
                if not isinstance(payment, AccountPayment):
                    raise _InvalidField("payments", "A folha Sicredi aceita somente pagamentos em conta.")
                reference = self._reference(payment.reference)
                if reference.strip():
                    if reference in references:
                        raise _InvalidField("reference", "A referência de folha não pode se repetir na mesma remessa.")
                    references.add(reference)
                a, b, cents = self._records(payment, len(details) + 1, reference)
            except _InvalidField as error:
                error.reference = getattr(payment, "reference", None)
                raise
            details.extend((a, b))
            total += cents
        return details, "30", "01", total


_GENERATOR = _SicrediBatch(
    bank_code="748", bank_name="Sicredi", file_layout="082",
    boleto_segments=_boleto, boleto_service="03", boleto_limit=10000, acbr_supplier_segment_c=True,
)
_HISTORICAL_GENERATOR = replace(_GENERATOR, historical_taxes=True)
_CURRENT_012_GENERATOR_OPTIONS = dict(
    bank_code="748", bank_name="Sicredi", file_layout="089",
    boleto_segments=_boleto, boleto_service="03", boleto_limit=10000,
    batch_layout="012", batch_tail="  01" + " " * 16, batch_reserved="0" * 18 + " " * 181,
)
_CURRENT_CONCESSION_GENERATOR = _SicrediCurrentConcessionBatch(**_CURRENT_012_GENERATOR_OPTIONS)
_CURRENT_TAX_GENERATOR = _SicrediCurrentTaxBatch(**_CURRENT_012_GENERATOR_OPTIONS)
_CURRENT_ACCOUNT_GENERATOR_OPTIONS = dict(
    bank_code="748", bank_name="Sicredi", file_layout="089", payment_limit=10000,
    batch_layout="045", batch_reserved="0" * 18 + " " * 181,
)
_CURRENT_ACCOUNT_GENERATOR = _SicrediCurrentAccountBatch(**_CURRENT_ACCOUNT_GENERATOR_OPTIONS)
_CURRENT_PIX_GENERATOR = _SicrediCurrentPixBatch(**_CURRENT_ACCOUNT_GENERATOR_OPTIONS)
_CURRENT_BOLETO_GENERATOR = _SicrediCurrentBoletoBatch(
    bank_code="748", bank_name="Sicredi", file_layout="089", payment_limit=10000, boleto_limit=10000,
    boleto_segments=_current_boleto, boleto_service="03", batch_layout="040",
    batch_reserved="0" * 18 + " " * 181,
)
_PAYROLL_GENERATOR = _SicrediPayrollBatch(
    bank_code="748", bank_name="Sicredi", file_layout="082", payment_limit=10000,
    batch_layout="042", batch_reserved="0" * 18 + " " * 181,
)
_PAYROLL_CANCELLATION_GENERATOR = replace(_PAYROLL_GENERATOR, cancellation=True)
_LEGACY_CONCESSION_LAYOUT = "legacy_082_042"
_CURRENT_CONCESSION_LAYOUT = "current_089_012"
_LEGACY_ACCOUNT_LAYOUT = "legacy_082_042"
_CURRENT_ACCOUNT_LAYOUT = "current_089_045"
_LEGACY_BOLETO_LAYOUT = "legacy_082_042"
_CURRENT_BOLETO_LAYOUT = "current_089_040"


def _account_messages(result: GenerationResult, remittance: PaymentRemittance, batch_message: str | None,
                      payment_messages: tuple[str, ...] | None) -> GenerationResult:
    """Preenche a informação 1 no lote e a informação 2 em cada A, ambas opcionais."""
    if result.errors or (batch_message is None and payment_messages is None):
        return result
    try:
        if not all(isinstance(payment, (AccountPayment, PixTransferPayment)) for payment in remittance.payments):
            raise _InvalidField("payments", "As mensagens exigem um lote de pagamentos em conta ou Pix.")
        if batch_message is not None:
            batch_message = " " * 40 if batch_message == "" else _text(batch_message, 40, "batch_message")
        if payment_messages is not None:
            if not isinstance(payment_messages, tuple) or len(payment_messages) != len(remittance.payments):
                raise _InvalidField("payment_messages", "Informe uma mensagem para cada pagamento do lote.")
            formatted = []
            for payment, message in zip(remittance.payments, payment_messages):
                try:
                    formatted.append(_text(message, 40, "payment_messages") if message != "" else " " * 40)
                except _InvalidField as error:
                    error.reference = payment.reference
                    raise
        rows = result.content.decode("ascii").splitlines()
        if batch_message is not None:
            rows[1] = rows[1][:102] + batch_message + rows[1][142:]
        if payment_messages is not None:
            for index, message in enumerate(formatted):
                row_index = 2 + index * 2
                rows[row_index] = rows[row_index][:177] + message + rows[row_index][217:]
        return GenerationResult(content=("\r\n".join(rows) + "\r\n").encode("ascii"))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))


def _account_addresses(result: GenerationResult, remittance: PaymentRemittance,
                       beneficiary_addresses: tuple[PostalAddress | None, ...] | None) -> GenerationResult:
    """Acrescenta endereços opcionais ao B convencional de conta ou folha."""
    if result.errors or beneficiary_addresses is None:
        return result
    try:
        if not all(isinstance(payment, AccountPayment) for payment in remittance.payments):
            raise _InvalidField("beneficiary_addresses", "Endereços exigem um lote de pagamentos convencionais em conta.")
        if not isinstance(beneficiary_addresses, tuple) or len(beneficiary_addresses) != len(remittance.payments):
            raise _InvalidField("beneficiary_addresses", "Informe um endereço ou None para cada pagamento.")
        rows = result.content.decode("ascii").splitlines()
        for index, (payment, address) in enumerate(zip(remittance.payments, beneficiary_addresses)):
            if address is None:
                continue
            try:
                fields = list(_acbr_supplier_segment_b_address(address))
                fields[1] = _digits(address.number or "0", 5, "address.number")
            except _InvalidField as error:
                error.reference = payment.reference
                raise
            row_index = 3 + index * 2
            rows[row_index] = rows[row_index][:32] + "".join(fields) + rows[row_index][127:]
        return GenerationResult(content=("\r\n".join(rows) + "\r\n").encode("ascii"))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))


def _payroll_options(result: GenerationResult, remittance: PaymentRemittance, batch_message: str | None,
                     payment_messages: tuple[str, ...] | None,
                     beneficiary_addresses: tuple[PostalAddress | None, ...] | None) -> GenerationResult:
    """Acrescenta mensagens e endereços opcionais aos registros existentes da folha."""
    result = _account_messages(result, remittance, batch_message, payment_messages)
    return _account_addresses(result, remittance, beneficiary_addresses)


def _account_documents(result: GenerationResult, remittance: PaymentRemittance,
                       account_documents: tuple[SicrediAccountDocument | None, ...] | None) -> GenerationResult:
    """Preenche vencimento e valor opcionais no B convencional do Sicredi atual."""
    if result.errors or account_documents is None:
        return result
    try:
        if not all(isinstance(payment, AccountPayment) for payment in remittance.payments):
            raise _InvalidField("account_documents", "Documentos exigem pagamentos convencionais em conta.")
        if not isinstance(account_documents, tuple) or len(account_documents) != len(remittance.payments):
            raise _InvalidField("account_documents", "Informe um documento ou None para cada pagamento.")
        rows = result.content.decode("ascii").splitlines()
        for index, (payment, document) in enumerate(zip(remittance.payments, account_documents)):
            if document is None:
                continue
            try:
                if not isinstance(document, SicrediAccountDocument):
                    raise _InvalidField("account_documents", "Informe SicrediAccountDocument ou None.")
                due_date = "0" * 8 if document.due_date is None else _date_field(document.due_date, "due_date")
                amount = _cents(document.document_amount, "document_amount", allow_zero=True)
            except _InvalidField as error:
                error.reference = payment.reference
                raise
            row_index = 3 + index * 2
            rows[row_index] = rows[row_index][:127] + due_date + f"{amount:015d}" + rows[row_index][150:]
        return GenerationResult(content=("\r\n".join(rows) + "\r\n").encode("ascii"))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))


class SicrediPagForGenerator:
    """Gera um lote Sicredi de pagamentos em conta, títulos, QR dinâmico ou tributos."""

    def generate(self, remittance: PaymentRemittance | None, *, dda: bool = False, historical_taxes: bool = False,
                 concession_layout: str = _LEGACY_CONCESSION_LAYOUT,
                 account_layout: str = _LEGACY_ACCOUNT_LAYOUT,
                 boleto_layout: str = _LEGACY_BOLETO_LAYOUT, batch_message: str | None = None,
                 payment_messages: tuple[str, ...] | None = None,
                 beneficiary_addresses: tuple[PostalAddress | None, ...] | None = None,
                 account_documents: tuple[SicrediAccountDocument | None, ...] | None = None,
                 tax_profile: str | None = None) -> GenerationResult:
        """Ative os perfis atuais O/N ou A/B, ou ``historical_taxes`` nos caminhos específicos."""
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if (batch_message is not None or payment_messages is not None) and account_layout != _CURRENT_ACCOUNT_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Mensagens exigem account_layout=current_089_045.", "account_layout",
            ),))
        if beneficiary_addresses is not None and account_layout != _CURRENT_ACCOUNT_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Endereços exigem account_layout=current_089_045.", "beneficiary_addresses",
            ),))
        if account_documents is not None and account_layout != _CURRENT_ACCOUNT_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Documentos exigem account_layout=current_089_045.", "account_documents",
            ),))
        if boleto_layout == _CURRENT_BOLETO_LAYOUT:
            if account_layout != _LEGACY_ACCOUNT_LAYOUT or concession_layout != _LEGACY_CONCESSION_LAYOUT or historical_taxes is True:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "O perfil atual de boleto não aceita outros perfis ou tributos históricos.", "boleto_layout",
                ),))
            return _CURRENT_BOLETO_GENERATOR.generate(remittance, dda=dda)
        if boleto_layout != _LEGACY_BOLETO_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe boleto_layout como legacy_082_042 ou current_089_040.", "boleto_layout",
            ),))
        if account_layout == _CURRENT_ACCOUNT_LAYOUT:
            if historical_taxes is True:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "O perfil atual de pagamentos em conta não aceita historical_taxes=True.", "historical_taxes",
                ),))
            if concession_layout != _LEGACY_CONCESSION_LAYOUT:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "O perfil atual de pagamentos em conta não aceita concession_layout.", "concession_layout",
                ),))
            if isinstance(remittance, PaymentRemittance) and remittance.payments and isinstance(remittance.payments[0], PixTransferPayment):
                if beneficiary_addresses is not None:
                    return GenerationResult(errors=(Diagnostic(
                        "invalid_field", "Endereços exigem pagamentos convencionais em conta.", "beneficiary_addresses",
                    ),))
                if account_documents is not None:
                    return GenerationResult(errors=(Diagnostic(
                        "invalid_field", "Documentos exigem pagamentos convencionais em conta.", "account_documents",
                    ),))
                return _account_messages(_CURRENT_PIX_GENERATOR.generate(remittance, dda=dda), remittance,
                                         batch_message, payment_messages)
            result = _account_messages(_CURRENT_ACCOUNT_GENERATOR.generate(remittance, dda=dda), remittance,
                                       batch_message, payment_messages)
            result = _account_addresses(result, remittance, beneficiary_addresses)
            return _account_documents(result, remittance, account_documents)
        if account_layout != _LEGACY_ACCOUNT_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe account_layout como legacy_082_042 ou current_089_045.", "account_layout",
            ),))
        if concession_layout == _CURRENT_CONCESSION_LAYOUT:
            if historical_taxes is True:
                return GenerationResult(errors=(Diagnostic(
                    "invalid_field", "O perfil atual de arrecadação não aceita historical_taxes=True.", "historical_taxes",
                ),))
            if (isinstance(remittance, PaymentRemittance) and remittance.payments
                    and isinstance(remittance.payments[0], _CURRENT_TAX_PAYMENTS)):
                return replace(_CURRENT_TAX_GENERATOR, allow_alphanumeric_tax_cnpj=tax).generate(remittance, dda=dda)
            return _CURRENT_CONCESSION_GENERATOR.generate(remittance, dda=dda)
        if concession_layout != _LEGACY_CONCESSION_LAYOUT:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Informe concession_layout como legacy_082_042 ou current_089_012.", "concession_layout",
            ),))
        generator = _HISTORICAL_GENERATOR if historical_taxes is True else _GENERATOR
        if tax:
            generator = replace(generator, allow_alphanumeric_tax_cnpj=True)
        result = generator.generate(remittance, dda=dda)
        if result.errors:
            return result
        return replace(result, warnings=result.warnings + _supplier_document_warnings(
            remittance, registration_fn=_registration_alphanumeric,
        ))

    def generate_payroll(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                         payment_messages: tuple[str, ...] | None = None,
                         beneficiary_addresses: tuple[PostalAddress | None, ...] | None = None) -> GenerationResult:
        """Gera uma inclusão de folha Sicredi no perfil 082/C/30/01/042."""
        return _payroll_options(_PAYROLL_GENERATOR.generate(remittance), remittance, batch_message,
                                payment_messages, beneficiary_addresses)

    def generate_payroll_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, operations: tuple[str, ...] | None = None,
        batch_messages: tuple[str | None, ...] | None = None,
        payment_messages: tuple[tuple[str, ...] | None, ...] | None = None,
        beneficiary_addresses: tuple[tuple[PostalAddress | None, ...] | None, ...] | None = None,
    ) -> GenerationResult:
        """Gera folha Sicredi 082 com até 70 lotes de inclusões ou exclusões."""
        try:
            remittances = _require_batch_remittances(remittances)
            if len(remittances) > 70:
                raise _InvalidField("remittances", "A folha Sicredi comporta até 70 lotes por arquivo.")
            actions = ("include",) * len(remittances) if operations is None else operations
            if (not isinstance(actions, tuple) or len(actions) != len(remittances)
                    or any(action not in ("include", "cancel") for action in actions)):
                raise _InvalidField("operations", "Informe include ou cancel para cada lote de folha.")
            if len(set(actions)) > 1:
                raise _InvalidField("operations", "Separe inclusões e cancelamentos em arquivos distintos.")
            for values, field in ((batch_messages, "batch_messages"), (payment_messages, "payment_messages"),
                                  (beneficiary_addresses, "beneficiary_addresses")):
                if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
                    raise _InvalidField(field, "Informe uma entrada por lote de folha.")
            count = 2
            for remittance in remittances:
                if not isinstance(remittance.payments, tuple) or not 1 <= len(remittance.payments) <= 10000:
                    raise _InvalidField("payments", "Informe de 1 a 10000 empregados por lote.")
                count += 2 + 2 * len(remittance.payments)
            if count > 999999:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            header = None
            batches = []
            references: set[str] = set()
            for index, (remittance, action) in enumerate(zip(remittances, actions)):
                generator = _PAYROLL_GENERATOR if action == "include" else _PAYROLL_CANCELLATION_GENERATOR
                result = _payroll_options(generator.generate(remittance), remittance,
                                          None if batch_messages is None else batch_messages[index],
                                          None if payment_messages is None else payment_messages[index],
                                          None if beneficiary_addresses is None else beneficiary_addresses[index])
                if result.errors:
                    return result
                rows = result.content.decode("ascii").splitlines()
                if header is None:
                    header = rows[0]
                elif rows[0] != header:
                    raise _InvalidField("remittances", "Os lotes devem compartilhar o cabeçalho do arquivo.")
                batch = rows[1:-1]
                for row in batch[1:-1]:
                    if row[13] != "A":
                        continue
                    reference = row[73:93]
                    if reference.strip():
                        if reference in references:
                            error = _InvalidField("reference", "A referência de folha não pode se repetir no arquivo.")
                            error.reference = reference.rstrip()
                            raise error
                        references.add(reference)
                batches.append(batch)
            return GenerationResult(content=_assemble_batches("748", header, batches, "000000" + " " * 205))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, layout: str, channel: str,
        batch_messages: tuple[str | None, ...] | None = None,
        payment_messages: tuple[tuple[str, ...] | None, ...] | None = None,
        beneficiary_addresses: tuple[tuple[PostalAddress | None, ...] | None, ...] | None = None,
        account_documents: tuple[tuple[SicrediAccountDocument | None, ...] | None, ...] | None = None,
        tax_profile: str | None = None,
    ) -> GenerationResult:
        """Compõe lotes de conta, Pix, arrecadação ou tributos no arquivo Sicredi 089."""
        try:
            tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
            if isinstance(tax, Diagnostic):
                return GenerationResult(errors=(tax,))
            if layout != "current_089":
                raise _InvalidField("layout", "Informe o perfil atual current_089.")
            if channel not in ("internet", "van"):
                raise _InvalidField("channel", "Informe o canal internet ou van.")
            remittances = _require_batch_remittances(remittances)
            for values, field in ((batch_messages, "batch_messages"), (payment_messages, "payment_messages"),
                                  (beneficiary_addresses, "beneficiary_addresses"), (account_documents, "account_documents")):
                if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
                    raise _InvalidField(field, "Informe uma entrada por lote.")
            if len(remittances) > (30 if channel == "internet" else 70):
                raise _InvalidField("remittances", "Quantidade de lotes excede o limite do canal Sicredi.")
            # O trailer de arquivo tem seis posições para o total de registros físicos.
            count = 2
            for remittance in remittances:
                if not isinstance(remittance.payments, tuple) or not 1 <= len(remittance.payments) <= 10000:
                    raise _InvalidField("payments", "Informe de 1 a 10000 pagamentos por lote.")
                count += 2 + sum(2 if isinstance(payment, (AccountPayment, PixTransferPayment, BoletoPayment)) else 1
                                 for payment in remittance.payments)
            if count > 999999:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            files = []
            for index, remittance in enumerate(remittances):
                if not remittance.payments:
                    raise _InvalidField("payments", "Informe ao menos um pagamento em cada lote.")
                first = remittance.payments[0]
                batch_message = None if batch_messages is None else batch_messages[index]
                messages = None if payment_messages is None else payment_messages[index]
                addresses = None if beneficiary_addresses is None else beneficiary_addresses[index]
                documents = None if account_documents is None else account_documents[index]
                if isinstance(first, (AccountPayment, PixTransferPayment)):
                    result = self.generate(remittance, account_layout=_CURRENT_ACCOUNT_LAYOUT,
                                           batch_message=batch_message, payment_messages=messages,
                                           beneficiary_addresses=addresses, account_documents=documents)
                elif isinstance(first, BoletoPayment):
                    if documents is not None:
                        raise _InvalidField("account_documents", "Documentos exigem um lote de pagamentos convencionais em conta.")
                    if addresses is not None:
                        raise _InvalidField("beneficiary_addresses", "Endereços exigem um lote de pagamentos convencionais em conta.")
                    if batch_message is not None or messages is not None:
                        raise _InvalidField("payments", "As mensagens exigem um lote de pagamentos em conta ou Pix.")
                    result = self.generate(remittance, boleto_layout=_CURRENT_BOLETO_LAYOUT)
                elif isinstance(first, (ConcessionPayment, *_CURRENT_TAX_PAYMENTS)):
                    if documents is not None:
                        raise _InvalidField("account_documents", "Documentos exigem um lote de pagamentos convencionais em conta.")
                    if addresses is not None:
                        raise _InvalidField("beneficiary_addresses", "Endereços exigem um lote de pagamentos convencionais em conta.")
                    if batch_message is not None or messages is not None:
                        raise _InvalidField("payments", "As mensagens exigem um lote de pagamentos em conta ou Pix.")
                    result = self.generate(remittance, concession_layout=_CURRENT_CONCESSION_LAYOUT, tax_profile=tax_profile)
                else:
                    raise _InvalidField("payments", "O multilote atual aceita conta, Pix, boletos, arrecadação e tributos N1 a N3.")
                if result.errors:
                    return result
                files.append(result.content.decode("ascii").splitlines())
            header = files[0][0]
            if any(rows[0] != header for rows in files[1:]):
                raise _InvalidField("remittances", "As remessas devem compartilhar o cabeçalho de arquivo.")
            return GenerationResult(content=_assemble_batches("748", header, [rows[1:-1] for rows in files],
                                                               "000000" + " " * 205))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_cancellation(self, remittance: PaymentRemittance | None, *,
                                      batch_message: str | None = None,
                                      payment_messages: tuple[str, ...] | None = None,
                                      beneficiary_addresses: tuple[PostalAddress | None, ...] | None = None) -> GenerationResult:
        """Gera exclusão de folha; reenvie as mesmas opções usadas na inclusão."""
        return _payroll_options(_PAYROLL_CANCELLATION_GENERATOR.generate(remittance), remittance, batch_message,
                                payment_messages, beneficiary_addresses)

    def generate_cancellation(self, original_content: bytes, *, payer_references: tuple[str, ...],
                              last_file_sequence: int, generated_at: datetime) -> GenerationResult:
        """Reenvia A/B, J/J52, O ou N selecionados de uma inclusão aceita no perfil Sicredi 089."""
        try:
            return GenerationResult(content=cancellation(original_content, payer_references, last_file_sequence, generated_at))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field),))
        except (TypeError, ValueError) as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), "original_content"),))

    def generate_legacy_cancellation(self, original_content: bytes, *, payer_references: tuple[str, ...],
                                     last_file_sequence: int, generated_at: datetime) -> GenerationResult:
        """Exclui referências de uma inclusão Sicredi legada 082/042 fornecida pelo usuário."""
        try:
            return GenerationResult(content=legacy_cancellation(original_content, payer_references, last_file_sequence, generated_at))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field),))
        except (TypeError, ValueError) as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), "original_content"),))

    def generate_cancellation_batches(self, original_content: bytes, *, selections: tuple[tuple[int, str], ...],
                                      last_file_sequence: int, generated_at: datetime) -> GenerationResult:
        """Exclui pagamentos selecionados pelo número do lote de origem e referência."""
        try:
            return GenerationResult(content=cancellation_batches(original_content, selections, last_file_sequence, generated_at))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field),))
        except (_InvalidRecordWidth, TypeError, ValueError) as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), "original_content"),))
