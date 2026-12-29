"""Remessa Caixa CNAB 240 de pagamento a fornecedor, arquivo 080 e lote 041."""

from dataclasses import dataclass, replace
from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric,
    _required_postal_address, _tax_id, _tax_id_alphanumeric, _text, _transfer,
    _require_account_representation, _require_batch_remittances, _zero_padded_reference,
)
from ._cnab240_boleto import _boleto_segments, _conventional_boleto, _reject_unsupported_dda
from ._cnab240_batch_address import _batch_address_fields
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_acbr_vehicle_tax import _VEHICLE_TAX_PAYMENTS, _acbr_vehicle_tax_batch_details
from ._cnab240_federal_tax import _GPS_CONTRIBUTOR_CODES, _darf_contributor, _federal_tax_segment
from ._cnab240_gare_sp import generic_gare_sp_segment
from ._cnab240_segment_c import _segment_c
from ._cnab240_supplier import _acbr_supplier_segment_b_record, _concession_segment
from ._collection_barcode import _payment_value_matches
from ._pix import _is_cobv_location
from ._tax_return import valid_numeric_registration
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount, Beneficiary, BoletoPayment, CaixaInstallmentPayment, CaixaJudicialDepositPayment, CaixaLinkedFundsPayment, DarfContributorPayment,
    CaixaOrderPayment, CaixaPayrollPayment, CaixaRetentionPayment, CaixaTaxPrintPayment, Cnab240Retention, Company, ConcessionPayment, DarfPayment,
    DarfSimplesPayment, DarjPayment, FGTSPayment, GareSpPayment, GpsPayment, IdentifiedParty, PaymentRemittance,
    PostalAddress,
)


_CAIXA_GARE_SP_FORMS = {"ICMS": "22", "DR": "23", "ITCMD": "24"}


_CAIXA_ACBR_VEHICLE_TAX_PROFILE = "acbr_compatibility"


_CAIXA_FGTS_REVENUE_CODES = frozenset(("0418", "0604"))


_CAIXA_JUDICIAL_IDENTIFIER_PREFIXES = frozenset(("03", "04", "05", "07", "12"))


_MAX_ACCOUNT_DETAIL_RECORDS = 99999
_MAX_FILE_RECORDS = 999999


@dataclass(frozen=True, slots=True)
class CaixaPagForConfig:
    """Configuração Caixa; mensagem e endereço de empresa opcionais por arquivo."""

    transmission_parameter: str
    environment: str
    batch_message: str = ""
    company_address: PostalAddress | None = None


@dataclass(frozen=True, slots=True)
class _CaixaHeaderContext:
    account: str
    agreement: str
    registration: str
    name: str
    parameter: str
    generated: datetime


@dataclass(frozen=True, slots=True)
class _Cancellation:
    original_agreement_code: str
    last_file_sequence: int
    payment_type: type | tuple[type, ...]

    def validate(self, remittance: PaymentRemittance) -> None:
        agreement = _digits(self.original_agreement_code, 12, "original_agreement_code", exact=True)
        if not isinstance(remittance.company, Company):
            raise _InvalidField("company", "Informe a empresa.")
        if agreement != remittance.company.agreement_code:
            raise _InvalidField("original_agreement_code", "Use o mesmo convênio e compromisso da inclusão original.")
        if type(self.last_file_sequence) is not int or not 1 <= self.last_file_sequence < 999999:
            raise _InvalidField("last_file_sequence", "Informe o último NSA enviado à Caixa, de 1 a 999998.")
        if remittance.sequence != self.last_file_sequence + 1:
            raise _InvalidField("sequence", "Use o NSA imediatamente posterior ao último enviado à Caixa.")


def _account_fields(account: BankAccount) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado deve estar em branco no arquivo Caixa.")
    return _account(account, None, allow_blank_account_digit=account.bank_code != "104")


def _retention_payment(entry: CaixaRetentionPayment) -> tuple[AccountPayment, tuple[Cnab240Retention, ...], tuple[AcbrSupplierSegmentB, ...] | None]:
    payment = entry.payment
    segments_b = None
    if isinstance(payment, AcbrSupplierSegmentBPayment):
        payment, segments_b = _rich_b_payment(payment)
    if not isinstance(payment, AccountPayment):
        error = _InvalidField("payment", "Informe um pagamento em conta para as retenções Caixa.")
        error.reference = _diagnostic_reference(payment)
        raise error
    retentions = entry.retentions
    if (not isinstance(retentions, tuple) or not retentions
            or not all(isinstance(retention, Cnab240Retention) for retention in retentions)):
        error = _InvalidField("retentions", "Informe uma tupla não vazia de retenções CNAB 240.")
        error.reference = payment.reference
        raise error
    beneficiary = payment.beneficiary
    if isinstance(beneficiary, Beneficiary) and isinstance(beneficiary.bank_account, BankAccount):
        account = beneficiary.bank_account
        if account.account_type not in (None, "01", "03"):
            error = _InvalidField(
                "account_type", "As retenções Caixa aceitam conta corrente ou poupança nas formas contratadas.",
            )
            error.reference = payment.reference
            raise error
        if account.payment_account_number is not None:
            error = _InvalidField("payment_account_number", "As retenções Caixa não aceitam conta de pagamento.")
            error.reference = payment.reference
            raise error
    return payment, retentions, segments_b


def _rich_b_payment(entry: AcbrSupplierSegmentBPayment) -> tuple[AccountPayment, tuple[AcbrSupplierSegmentB, ...]]:
    if not isinstance(entry.payment, AccountPayment):
        error = _InvalidField("payment", "O segmento B Caixa exige um pagamento em conta.")
        error.reference = _diagnostic_reference(entry.payment)
        raise error
    segments = entry.segments_b
    if not isinstance(segments, tuple) or not segments or not all(isinstance(s, AcbrSupplierSegmentB) for s in segments):
        error = _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B para a Caixa.")
        error.reference = entry.payment.reference
        raise error
    return entry.payment, segments


def _unpack_caixa_payment(entry: object) -> tuple[object, tuple[Cnab240Retention, ...], tuple[AcbrSupplierSegmentB, ...] | None]:
    if isinstance(entry, CaixaRetentionPayment):
        return _retention_payment(entry)
    if isinstance(entry, AcbrSupplierSegmentBPayment):
        payment, segments = _rich_b_payment(entry)
        return payment, (), segments
    return entry, (), None


def _preflight_account_details(
    prepared: tuple[tuple[object, tuple[Cnab240Retention, ...], tuple[AcbrSupplierSegmentB, ...] | None], ...],
) -> None:
    """Conta A/B/C antes de qualquer cabeçalho Caixa ser formatado."""
    details = 0
    for payment, retentions, segments_b in prepared:
        if not isinstance(payment, AccountPayment):
            return
        details += 1 + (len(segments_b) if segments_b is not None else 1) + len(retentions)
        if details > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
            error.reference = payment.reference
            raise error


def _header_context(remittance: PaymentRemittance, config: CaixaPagForConfig, *,
                    commitments: tuple[str, ...], commitment_message: str,
                    account_alphanumeric: bool = False) -> _CaixaHeaderContext:
    company = remittance.company
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    _require_account_representation(company.bank_account, allowed_types=(None, "01"))
    if company.bank_account.bank_code != "104":
        raise _InvalidField("bank_code", "A conta da empresa deve pertencer à Caixa (104).")
    agreement = _digits(company.agreement_code, 12, "agreement_code", exact=True)
    if agreement[6:8] not in commitments:
        raise _InvalidField("agreement_code", commitment_message)
    registration = (_registration_alphanumeric(company.tax_id) if account_alphanumeric
                    else _registration(company.tax_id))
    name = _text(company.name, 30, "name")
    if not isinstance(config, CaixaPagForConfig):
        raise _InvalidField("config", "Informe a configuração da Caixa.")
    parameter = _digits(config.transmission_parameter, 2, "transmission_parameter", exact=True)
    if config.environment not in ("P", "T"):
        raise _InvalidField("environment", "Informe P para produção ou T para teste.")
    if remittance.test_mode is not (config.environment == "T"):
        raise _InvalidField("test_mode", "O modo de teste deve corresponder ao ambiente do convênio.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    return _CaixaHeaderContext(account, agreement, registration, name, parameter, generated)


def _headers(remittance: PaymentRemittance, config: CaixaPagForConfig, form: str, *,
             service: str | None = None, commitments: tuple[str, ...] = ("01",),
             commitment_message: str = "O tipo de compromisso deve ser 01 para fornecedores.",
             account_alphanumeric: bool = False) -> tuple[str, str]:
    context = _header_context(
        remittance, config, commitments=commitments, commitment_message=commitment_message,
        account_alphanumeric=account_alphanumeric,
    )
    if service is None:
        service = "22" if form in ("11", "16", "17", "18", "21", "22", "23", "24", "25", "26", "27") else "20"
    message = " " * 40 if config.batch_message == "" else _text(config.batch_message, 40, "batch_message")
    address = (" " * 30 + "00000" + " " * 35 + "0" * 8 + " " * 2
               if config.company_address is None else _batch_address_fields(config.company_address, numeric_number=False))
    header = _record(
        "10400000", " " * 9, context.registration, context.agreement[:6], context.parameter, config.environment,
        "    0000   ", context.account, context.name, "CAIXA".ljust(30), " " * 10, "1",
        _date_field(context.generated, "generated_at"), context.generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08001600", "PIX" if form == "47" else "   ", " " * 51, "000", " " * 12,
    )
    batch = _record(
        "10400011C", service, form, "041 ", context.registration, context.agreement, context.parameter, " " * 6,
        context.account, context.name, message, address, " " * 18,
    )
    return header, batch


def _batch_header_overrides(rows: list[str], message: str | None, address: PostalAddress | None) -> None:
    """Aplica opções do lote após o gerador validar seus demais registros."""
    if message is not None:
        field = " " * 40 if message == "" else _text(message, 40, "batch_message")
        rows[1] = rows[1][:102] + field + rows[1][142:]
    if address is not None:
        field = _batch_address_fields(address, numeric_number=False)
        rows[1] = rows[1][:142] + field + rows[1][222:]


def _batch_option_values(values: tuple | None, count: int, field: str) -> tuple:
    if values is None:
        return (None,) * count
    if not isinstance(values, tuple) or len(values) != count:
        raise _InvalidField(field, "Informe uma opção ou None para cada lote.")
    return values


def _payment_messages(content: bytes, payments: tuple, messages: tuple[str | None, ...] | None) -> bytes:
    """Preenche A.32 apenas nas modalidades de crédito em conta Caixa."""
    if messages is None:
        return content
    if not isinstance(messages, tuple) or len(messages) != len(payments):
        raise _InvalidField("payment_messages", "Informe uma mensagem ou None para cada pagamento do lote.")
    rows = content.decode("ascii").splitlines()
    if rows[1][9:11] != "20" or rows[1][11:13] not in ("01", "03", "05", "41"):
        if any(message is not None for message in messages):
            raise _InvalidField("payment_messages", "A informação individual exige pagamento em conta Caixa.")
        return content
    positions = [i for i, row in enumerate(rows) if row[7] == "3" and row[13] == "A"]
    if len(positions) != len(payments):
        raise _InvalidField("payment_messages", "A informação individual exige um segmento A por pagamento.")
    for position, message in zip(positions, messages):
        if message is None:
            continue
        if rows[position][177:217].strip():
            raise _InvalidField("payment_messages", "A informação 2 já está preenchida pelo pagamento.")
        field = " " * 40 if message == "" else _text(message, 40, "payment_messages")
        rows[position] = rows[position][:177] + field + rows[position][217:]
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def _transfer_fields(payment: AccountPayment, destination: str) -> tuple[str, str]:
    if payment.beneficiary.bank_account.account_type == "03":
        if (destination != "104" or payment.transfer_method is not None or payment.transfer_code is not None
                or payment.ispb is not None):
            raise _InvalidField("account_type", "Conta poupança Caixa aceita somente crédito interno na forma 05.")
        if payment.clearing_house_code != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno em poupança.")
        return "05", "00"
    if destination != "104" and payment.transfer_method == "TED":
        if payment.clearing_house_code != "018":
            raise _InvalidField("clearing_house_code", "Informe a câmara 018 para TED.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "A TED Caixa não possui campo para finalidade de transferência.")
        return "41", "00"
    form, doc, _ = _transfer(payment, destination, "104")
    if form == "01":
        if payment.clearing_house_code != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
        return form, "00"
    if not "01" <= doc <= "11":
        raise _InvalidField("transfer_code", "Informe uma finalidade DOC entre 01 e 11.")
    return form, doc


def _installment_fields(installment: CaixaInstallmentPayment) -> str:
    """Serializa A.25–A.29 sem calcular datas ou valores futuros."""
    if type(installment.installments) is not int or not 1 <= installment.installments <= 99:
        raise _InvalidField("installments", "Informe de 1 a 99 parcelas.")
    if type(installment.block_remaining) is not bool:
        raise _InvalidField("block_remaining", "Informe se as parcelas restantes serão bloqueadas.")
    if installment.frequency not in ("1", "2", "3"):
        raise _InvalidField("frequency", "Informe 1 (data fixa), 2 (periódico) ou 3 (dia útil).")
    if type(installment.day_or_period) is not int or not 1 <= installment.day_or_period <= 99:
        raise _InvalidField("day_or_period", "Informe o dia ou período de 1 a 99.")
    if installment.frequency in ("1", "3") and installment.day_or_period > 31:
        raise _InvalidField("day_or_period", "Informe um dia do mês de 1 a 31.")
    if type(installment.installment_number) is not int or not 0 <= installment.installment_number <= 99:
        raise _InvalidField("installment_number", "Informe um número de parcela entre 0 e 99.")
    if installment.installments == 1 and installment.installment_number != 0:
        raise _InvalidField("installment_number", "Para parcela única, informe número 0.")
    return (f"{installment.installments:02d}" + ("S" if installment.block_remaining else "N")
            + installment.frequency + f"{installment.day_or_period:02d}{installment.installment_number:02d}")


def _account_segments(payment: AccountPayment, sequence: int, document: str, *, purpose: str,
                      account_type: str, beneficiary_document: str = " " * 15,
                      movement: str = "000",
                      address: tuple[str, str, str, str, str, str, str, str] | None = None,
                      alphanumeric: bool = False, installment_fields: str | None = None) -> tuple[str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "O perfil Caixa não possui campo para ISPB.")
    if isinstance(beneficiary.bank_account, BankAccount):
        _require_account_representation(beneficiary.bank_account, allowed_types=(None, "01", "03"))
    account = _account_fields(beneficiary.bank_account)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    payment_date = _date_field(payment.payment_date, "payment_date")
    cents = _cents(payment.amount)
    detail = _record(
        "10400013", f"{sequence:05d}", "A", movement, payment.clearing_house_code, destination, account,
        _text(beneficiary.name, 30, "name"), document, " " * 13, account_type, payment_date, "BRL",
        "0" * 15, f"{cents:015d}", " " * 12, installment_fields if installment_fields is not None else "01N1" + payment_date[:2] + "00",
        "0" * 23, " " * 40, purpose, " " * 10, "0", " " * 10,
    )
    if address is None:
        address = (" " * 30, "00000", " " * 15, " " * 15, " " * 20, "00000", "000", "  ")
    street, number, complement, neighborhood, city, postal_code, postal_suffix, state = address
    identification = _record(
        "10400013", f"{sequence + 1:05d}", "B   ",
        _registration_alphanumeric(beneficiary.tax_id) if alphanumeric else _registration(beneficiary.tax_id),
        street, number, complement, neighborhood, city, postal_code, postal_suffix, state,
        payment_date, "0" * 75, beneficiary_document, " " * 15,
    )
    return detail, identification, cents


def _segments(payment: AccountPayment, sequence: int, document: str, *, movement: str = "000",
              installment_fields: str | None = None) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    if not isinstance(beneficiary.bank_account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    form, purpose = _transfer_fields(payment, destination)
    detail, identification, cents = _account_segments(
        payment, sequence, document, purpose=purpose,
        account_type="2" if form == "05" or purpose == "11" else "1", movement=movement, alphanumeric=True,
        installment_fields=installment_fields,
    )
    return detail, identification, form, cents


class _CaixaRichBLayout:
    bank = "104"

    @staticmethod
    def acbr_supplier_segment_b_tail(segment: AcbrSupplierSegmentB, form: str, government_unit: str) -> str:
        if segment.ispb is not None:
            raise _InvalidField("ispb", "O segmento B convencional Caixa não possui campo ISPB.")
        if government_unit != "000000":
            raise _InvalidField("government_unit_code", "O segmento B Caixa não possui unidade gestora.")
        if segment.beneficiary_notice != "0":
            raise _InvalidField("beneficiary_notice", "O segmento B Caixa não possui aviso ao favorecido.")
        return " " * 15


def _rich_b_records(payment: AccountPayment, segments: tuple[AcbrSupplierSegmentB, ...], sequence: int, form: str) -> tuple[str, ...]:
    records = []
    for segment in segments:
        if _registration_alphanumeric(segment.tax_id) != _registration_alphanumeric(payment.beneficiary.tax_id):
            raise _InvalidField("tax_id", "O documento do segmento B deve corresponder ao favorecido.")
        records.append(_acbr_supplier_segment_b_record(
            segment, sequence + 1 + len(records), _CaixaRichBLayout(), form,
            registration_fn=_registration_alphanumeric,
        ))
    return tuple(records)


def _payroll_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str, str]:
    street, _number, complement, neighborhood, city, postal_code, state = _required_postal_address(address)
    return (
        street, _zero_padded_reference(address.number, 5, "number"), complement, neighborhood, city,
        postal_code[:5], postal_code[5:], state,
    )


def _payroll_segments(entry: CaixaPayrollPayment, sequence: int, document: str, *, movement: str = "000") -> tuple[str, str, int]:
    """Reaproveita A/B Caixa para folha, restringindo o crédito à conta-salário interna."""
    if not isinstance(entry, CaixaPayrollPayment):
        raise _InvalidField("payments", "A folha Caixa aceita somente CaixaPayrollPayment.")
    payment = entry.payment
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payment", "Informe o pagamento em conta do empregado.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o empregado favorecido.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do empregado.")
    if account.bank_code != "104":
        raise _InvalidField("bank_code", "A folha Caixa aceita somente conta-salário Caixa (104).")
    if account.account_type not in (None, "01"):
        raise _InvalidField("account_type", "A folha Caixa não aceita conta poupança ou de pagamento.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "A folha Caixa não aceita conta de pagamento.")
    if payment.transfer_method is not None:
        raise _InvalidField("transfer_method", "A folha Caixa não admite TED, DOC ou OP.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "A folha Caixa não admite finalidade de transferência.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A folha Caixa não admite ISPB.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "A folha Caixa não admite complemento exclusivo do BB.")
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito em conta-salário.")
    return _account_segments(
        payment, sequence, document, purpose="00", account_type="1", address=_payroll_address(entry.address), movement=movement,
    )


def _order_payment_segments(order: CaixaOrderPayment, sequence: int, document: str, *,
                            movement: str = "000", installment_fields: str | None = None) -> tuple[str, str, int]:
    payment = order.payment
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payment", "Informe um AccountPayment para a Ordem de Pagamento Caixa.")
    if (isinstance(payment.beneficiary, Beneficiary)
            and isinstance(payment.beneficiary.bank_account, BankAccount)
            and payment.beneficiary.bank_account.account_type == "03"):
        raise _InvalidField("account_type", "A Ordem de Pagamento Caixa não aceita conta poupança.")
    if payment.transfer_method != "OP":
        raise _InvalidField("transfer_method", "Informe OP para a Ordem de Pagamento Caixa.")
    if payment.clearing_house_code != "700":
        raise _InvalidField("clearing_house_code", "Informe a câmara 700 para Ordem de Pagamento Caixa.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "A Ordem de Pagamento Caixa não aceita finalidade DOC.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A Ordem de Pagamento Caixa não aceita ISPB.")
    beneficiary_document = _identifier(order.beneficiary_document, 15, "beneficiary_document")
    if beneficiary_document.startswith(" "):
        raise _InvalidField("beneficiary_document", "Informe o código do favorecido alinhado à esquerda.")
    if order.destination_account_type not in ("0", "1", "2"):
        raise _InvalidField("destination_account_type", "Informe 0, 1 ou 2 para o tipo de conta da OP Caixa.")
    return _account_segments(
        payment, sequence, document, purpose="  ",
        account_type=order.destination_account_type, beneficiary_document=beneficiary_document, movement=movement,
        installment_fields=installment_fields,
    )


def _judicial_deposit_segments(payment: CaixaJudicialDepositPayment, sequence: int, document: str, *,
                               movement: str = "000", installment_fields: str | None = None) -> tuple[str, str, int]:
    """Monta A/B da guia judicial Caixa, cuja conta de destino é deliberadamente zerada."""
    if not isinstance(payment, CaixaJudicialDepositPayment):
        raise _InvalidField("payment", "Informe uma guia de depósito judicial Caixa.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido da guia de depósito judicial.")
    identifier = _digits(payment.judicial_identifier, 18, "judicial_identifier", exact=True)
    if identifier[:2] not in _CAIXA_JUDICIAL_IDENTIFIER_PREFIXES:
        raise _InvalidField("judicial_identifier", "Informe um identificador Caixa iniciado em 03, 04, 05, 07 ou 12.")
    name = _text(beneficiary.name, 30, "beneficiary.name")
    registration = _registration(beneficiary.tax_id)
    street, number, complement, neighborhood, city, postal_code, state = _required_postal_address(payment.address)
    payment_date = _date_field(payment.payment_date, "payment_date")
    cents = _cents(payment.amount)
    detail = _record(
        "10400013", f"{sequence:05d}", "A" + movement, "000", "000", "00000", " ", "0" * 12, "  ",
        name, document, " " * 13, "0", payment_date, "BRL", "0" * 15, f"{cents:015d}",
        " " * 12, installment_fields if installment_fields is not None else "01N1" + payment_date[:2] + "00", "0" * 23,
        " " * 20, identifier, " " * 2, "00", " " * 10, "0", " " * 10,
    )
    identification = _record(
        "10400013", f"{sequence + 1:05d}", "B   ", registration,
        street, number, complement, neighborhood, city, postal_code[:5], postal_code[5:], state,
        payment_date, "0" * 75, " " * 30,
    )
    return detail, identification, cents


def _boleto_reference(value: str, width: int, field: str) -> str:
    return _digits(value, 6, field).ljust(width)


def _boleto_our_number(value: str, width: int, field: str) -> str:
    return (" " * width if value == "" else _identifier(value, 9, field).ljust(width))


def _pix_boleto(payment: BoletoPayment, sequence: int, company: Company, *, movement: str = "000") -> tuple[list[str], str, int]:
    if payment.barcode in ("", " " * 44):
        payment = replace(payment, barcode="0" * 44)
    if payment.pix_txid == "***":
        payment = replace(payment, pix_txid=None)
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "O J52 Pix Caixa não aceita sacador ou avalista.")
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    if not isinstance(company.tax_id, str) or len(company.tax_id) != 14:
        raise _InvalidField("tax_id", "Informe o CNPJ de 14 posições da empresa.")
    company_document = _tax_id_alphanumeric(company.tax_id)
    payer = payment.payer
    if not isinstance(payer, IdentifiedParty):
        raise _InvalidField("payer", "Informe o nome e o CNPJ do convenente.")
    if payer.tax_id != company_document:
        raise _InvalidField("payer.tax_id", "Use o CNPJ do convenente.")
    if _text(payer.name, 40, "payer.name") != _text(company.name, 40, "name"):
        raise _InvalidField("payer.name", "Use o nome do convenente.")
    records, cents = _boleto_segments(
        payment, sequence, "104", payer_reference_formatter=_boleto_reference,
        our_number_formatter=_boleto_our_number, j52_movement="  ", optional_txid=True, qr_blank_barcode=True,
        movement=movement, tax_id_formatter=_tax_id_alphanumeric,
    )
    return records, "47", cents


def _boleto(payment: BoletoPayment, sequence: int, company: Company, *, cancellation: bool) -> tuple[list[str], str, int]:
    _reject_unsupported_dda(payment, "Caixa")
    if cancellation:
        if payment.our_number != "":
            raise _InvalidField("our_number", "Deixe em branco o número do banco na exclusão de boleto.")
    if payment.pix_key is not None:
        if _is_cobv_location(payment.pix_key):
            return _pix_boleto(payment, sequence, company, movement="999" if cancellation else "000")
        if payment.barcode in ("", " " * 44, "0" * 44):
            raise _InvalidField("pix_key", "Informe o endereço Pix CobV sem protocolo, de até 77 posições.")
    return _conventional_boleto(
        payment, sequence, "104", payer_reference_formatter=_boleto_reference,
        our_number_formatter=_boleto_our_number, j52_movement="  ", movement="999" if cancellation else "000",
        tax_id_formatter=_tax_id_alphanumeric,
    )


def _tax_segment(
    payment: GpsPayment | DarfPayment | DarfSimplesPayment, sequence: int, *, movement: str = "000",
    contributor: DarfContributorPayment | None = None, allow_alphanumeric_cnpj: bool = False,
    allow_thirteenth_salary: bool = False,
) -> tuple[str, int, str]:
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
    if isinstance(payment, GpsPayment):
        revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
        if revenue == "0000":
            raise _InvalidField("revenue_code", "Informe um código de receita diferente de zero.")
        form, field = "17", "contributor_id"
        kind = payment.contributor_type
        if not isinstance(kind, str) or kind not in _GPS_CONTRIBUTOR_CODES:
            raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para a GPS Caixa.")
        cpf = (kind == "CPF") if kind in ("CPF", "CNPJ") else None
        if (kind == "CNPJ" and allow_alphanumeric_cnpj and isinstance(payment.contributor_id, str)
                and any(char.isalpha() for char in payment.contributor_id)):
            document = _tax_id_alphanumeric(payment.contributor_id, field)
            cpf = None
        elif cpf is None:
            document = _digits(payment.contributor_id, 14, field)
            if not document.strip("0"):
                raise _InvalidField(field, "Informe uma identificação de contribuinte diferente de zero.")
        else:
            document = _digits(payment.contributor_id, 11 if cpf else 14, field, exact=True).zfill(14)
        competence = _digits(payment.competence, 6, "competence", exact=True)
        if competence[2:] == "0000":
            raise _InvalidField("competence", "Informe uma competência com ano diferente de 0000.")
    elif isinstance(payment, DarfPayment):
        revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
        if revenue == "0000":
            raise _InvalidField("revenue_code", "Informe um código de receita diferente de zero.")
        form, field = "16", "taxpayer_tax_id"
        if revenue == "6106":
            raise _InvalidField("revenue_code", "A receita 6106 identifica o DARF Simples (N3).")
        if contributor is None:
            document = (_tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id)(payment.taxpayer_tax_id, field)
            cpf = (None if any(char.isalpha() for char in document) else len(payment.taxpayer_tax_id) == 11)
        else:
            _, (_, document) = _darf_contributor(contributor)
            cpf = None
    else:
        revenue, form, field = "6106", "18", "taxpayer_tax_id"
        if payment.due_date is not None:
            raise _InvalidField("due_date", "O DARF Simples N3 não possui campo de vencimento.")
        document = (_tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id)(payment.taxpayer_tax_id, field)
        cpf = (None if any(char.isalpha() for char in document) else len(payment.taxpayer_tax_id) == 11)
    if cpf is not None and not valid_numeric_registration(document, cpf=cpf):
        raise _InvalidField(field, "Informe um CPF ou CNPJ válido.")
    detail, cents = _federal_tax_segment(
        payment, sequence, "104", "  " + revenue, payment.payer_reference.ljust(20), " " * 20, " " * 10,
        movement=movement, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj,
        allow_thirteenth_salary=allow_thirteenth_salary,
        darf_contributor_override=(_GPS_CONTRIBUTOR_CODES[contributor.contributor_type], document) if contributor else None,
    )
    return detail, cents, form


def _tax_print_segment(payment: CaixaTaxPrintPayment, sequence: int) -> str:
    address = payment.address
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe os dados de endereço para impressão.")

    def optional_text(value: str, width: int, field: str) -> str:
        return " " * width if value == "" else _text(value, width, field)

    return _record(
        "104", "00013", f"{sequence:05d}", "B", " " * 18,
        optional_text(address.street, 30, "street"), _digits("0" if address.number == "" else address.number, 5, "number"),
        optional_text(address.complement, 15, "complement"), optional_text(address.neighborhood, 15, "neighborhood"),
        optional_text(address.city, 20, "city"), _digits("0" if address.postal_code == "" else address.postal_code, 8, "postal_code"),
        optional_text(address.state, 2, "state"),
        " " * 11 if payment.phone == "" else _identifier(payment.phone, 11, "phone"), " " * 102,
    )


def _gare_sp_segment(payment: GareSpPayment, sequence: int, *, movement: str = "000") -> tuple[str, int, str]:
    """Serializa a GARE-SP no N4 genérico herdado pelo escritor Caixa do ACBr."""
    if payment.receipt_messages != ():
        raise _InvalidField("receipt_messages", "A GARE-SP Caixa não possui mensagens de comprovante contratadas.")
    if not isinstance(payment.tax_type, str) or payment.tax_type not in _CAIXA_GARE_SP_FORMS:
        raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para GARE-SP Caixa.")
    form = _CAIXA_GARE_SP_FORMS[payment.tax_type]
    our_number = " " * 20 if payment.our_number == "" else _identifier(payment.our_number, 20, "our_number")
    detail, cents = generic_gare_sp_segment(
        payment, sequence, "104", form, payment.payer_reference.ljust(20), our_number, movement=movement,
    )
    return detail, cents, form


def _caixa_fgts_check_digit(value: str, first_weight: int) -> int:
    weights = tuple(range(first_weight, 1, -1)) + tuple(range(9, 1, -1))
    remainder = sum(int(digit) * weight for digit, weight in zip(value, weights)) % 11
    return 0 if remainder in (0, 1) else 11 - remainder


def _caixa_fgts_identifier(value: str) -> str:
    identifier = _digits(value, 16, "fgts_identifier", exact=True)
    first_digit = _caixa_fgts_check_digit(identifier[:14], 7)
    second_digit = _caixa_fgts_check_digit(identifier[:15], 8)
    if identifier[14:] != f"{first_digit}{second_digit}":
        raise _InvalidField("fgts_identifier", "Informe o identificador FGTS com os dois dígitos verificadores válidos.")
    return identifier


def _caixa_fgts_contributor(payment: FGTSPayment) -> str:
    contributor_type, contributor_id = payment.contributor_type, payment.contributor_id
    if contributor_type == contributor_id == "":
        return " " * 16
    if contributor_type == "CNPJ":
        contributor = _digits(contributor_id, 14, "contributor_id", exact=True)
        if not valid_numeric_registration(contributor, cpf=False):
            raise _InvalidField("contributor_id", "Informe um CNPJ de contribuinte válido para o FGTS Caixa.")
        return "1 " + contributor
    if contributor_type == "CEI":
        contributor = _digits(contributor_id, 12, "contributor_id", exact=True)
        return "4 " + contributor.ljust(14)
    if contributor_type == "":
        raise _InvalidField("contributor_type", "Deixe tipo e inscrição vazios juntos ou informe CNPJ ou CEI para o FGTS Caixa.")
    raise _InvalidField("contributor_type", "Informe CNPJ, CEI ou deixe ambos os dados do contribuinte vazios.")


def _caixa_fgts_optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _caixa_fgts_w1_segment(payment: FGTSPayment, sequence: int) -> str:
    """Serializa o W1 do FGTS Caixa, incompatível com o W compartilhado."""
    return _record(
        "104", "00013", f"{sequence:05d}", "W19", " " * 160, "01", " " * 6,
        _caixa_fgts_contributor(payment), _caixa_fgts_identifier(payment.fgts_identifier),
        _caixa_fgts_optional_text(payment.seal_number, 9, "seal_number"),
        _caixa_fgts_optional_text(payment.seal_digit, 2, "seal_digit"), " " * 13,
    )


def _caixa_fgts_segments(payment: FGTSPayment, sequence: int, *, movement: str = "000") -> tuple[tuple[str, str], int]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code")
    if revenue not in _CAIXA_FGTS_REVENUE_CODES:
        raise _InvalidField("revenue_code", "Informe a receita 0418 ou 0604 para o FGTS Caixa.")
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe em branco o número atribuído pelo banco no FGTS Caixa.")
    _cents(payment.payment_amount, "payment_amount")
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if barcode[0] != "8" or barcode[1] != "5" or barcode[15:19] != "0181":
        raise _InvalidField("barcode", "Informe o código FGTS de arrecadação 5 do convênio Caixa 0181.")
    if not _payment_value_matches(barcode, payment.payment_amount, exceptional_mod11_digit=0):
        raise _InvalidField("barcode", "Informe código de barras FGTS com DAC e valor compatíveis com a guia.")
    concession = ConcessionPayment(
        barcode, payment.concessionaire_name, payment.due_date, payment.payment_date,
        payment.payment_amount, payment.payer_reference, payment.our_number,
    )
    detail, cents = _concession_segment(concession, sequence, "104", movement=movement)
    return (detail, _caixa_fgts_w1_segment(payment, sequence + 1)), cents


def _linked_funds_beneficiary_tax_id(value: str) -> str:
    document = _tax_id(value, "beneficiary_tax_id")
    if not valid_numeric_registration(document, cpf=len(value) == 11):
        raise _InvalidField("beneficiary_tax_id", "Informe um CPF ou CNPJ válido do favorecido.")
    return document


def _with_linked_funds_beneficiary(detail: str, beneficiary_tax_id: str) -> str:
    """Grava somente O/N2.217--230, reservado pela Caixa para fundos vinculados."""
    return detail[:216] + beneficiary_tax_id + detail[230:]


def _diagnostic_reference(payment: object) -> str | None:
    """Obtém a referência também quando o pagamento está envolvido pela extensão Caixa."""
    if isinstance(payment, (CaixaTaxPrintPayment, DarfContributorPayment, CaixaLinkedFundsPayment, CaixaOrderPayment)):
        return _diagnostic_reference(payment.payment)
    original = payment
    if isinstance(original, (AccountPayment, CaixaJudicialDepositPayment)):
        return original.reference
    return getattr(original, "payer_reference", None)


def _is_federal_tax_batch(remittance: PaymentRemittance | None) -> bool:
    if not isinstance(remittance, PaymentRemittance) or not isinstance(remittance.payments, tuple) or not remittance.payments:
        return False
    entry = remittance.payments[0]
    while isinstance(entry, (CaixaTaxPrintPayment, CaixaLinkedFundsPayment, DarfContributorPayment)):
        entry = entry.payment
    return isinstance(entry, (GpsPayment, DarfPayment, DarfSimplesPayment))


def _resolve_acbr_vehicle_tax_compatibility(tax_profile: str | None) -> Diagnostic | bool:
    if tax_profile is None:
        return False
    if tax_profile != _CAIXA_ACBR_VEHICLE_TAX_PROFILE:
        return Diagnostic("invalid_field", "Informe tax_profile como acbr_compatibility.", "tax_profile")
    return True


def _caixa_vehicle_tax_identifier(value: str, field: str) -> str:
    if field == "our_number":
        if value != "":
            raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
        return " " * 20
    _digits(value, 20, field)
    return value.ljust(20)


def _build_acbr_vehicle_tax(remittance: PaymentRemittance | None, config: CaixaPagForConfig, *,
                            cancellation: _Cancellation | None = None) -> bytes:
    """Emite N5--N7 estrutural no perfil de compatibilidade ACBr."""
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pagamentos.")
    if len(payments) > 99999:
        raise _InvalidField("payments", "O lote admite até 99999 pagamentos.")
    if cancellation is not None:
        cancellation.validate(remittance)
    payment_type = next((kind for kind in _VEHICLE_TAX_PAYMENTS if isinstance(payments[0], kind)), None)
    if payment_type is None:
        error = _InvalidField(
            "payments", "O perfil de compatibilidade ACBr aceita somente IPVA, DPVAT ou licenciamento.",
        )
        error.reference = _diagnostic_reference(payments[0])
        raise error
    previous_document = None
    cancellation_keys: set[tuple[str, str, int]] = set()
    for payment in payments:
        reference = _diagnostic_reference(payment)
        try:
            if not isinstance(payment, payment_type):
                raise _InvalidField("payments", "Separe os tipos de guia em lotes distintos.")
            document = _digits(reference, 20, "payer_reference")
            number = int(document)
            if number == 0 or (cancellation is None and previous_document is not None and number != previous_document + 1):
                raise _InvalidField("payer_reference", "Use números de documento positivos e consecutivos no arquivo.")
            _caixa_vehicle_tax_identifier(payment.our_number, "our_number")
            if cancellation is not None:
                key = (document, _date_field(payment.payment_date, "payment_date"), _cents(payment.amount, "amount"))
                if key in cancellation_keys:
                    raise _InvalidField("payer_reference", "Informe a identidade original única: Seu Número, data e valor.")
                cancellation_keys.add(key)
        except _InvalidField as error:
            error.reference = reference
            raise
        previous_document = number
    details, form, total = _acbr_vehicle_tax_batch_details(
        payments, "104", _caixa_vehicle_tax_identifier, allow_alphanumeric_cnpj=True,
        mixed_message="Separe os tipos de guia em lotes distintos.",
    )
    if cancellation is not None:
        details = [detail[:14] + "900" + detail[17:] for detail in details]
        total = 0
    header, batch = _headers(remittance, config, form)
    return _finish_transfer_file("104", header, batch, details, total)


def _build_acbr_darj(remittance: PaymentRemittance | None, config: CaixaPagForConfig, *,
                     cancellation: _Cancellation | None = None) -> bytes:
    """Emite N8 estrutural somente mediante opt-in de compatibilidade ACBr."""
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    payments = _require_acbr_darj_payments(
        remittance.payments, mixed_message="DARJ exige um lote exclusivo na Caixa.",
    )
    if cancellation is not None:
        cancellation.validate(remittance)
    details, form, total = _acbr_darj_batch_details(
        payments, "104", mixed_message="DARJ exige um lote exclusivo na Caixa.",
        movement="900" if cancellation is not None else "000",
    )
    if cancellation is not None:
        identities = set()
        for payment, detail in zip(payments, details):
            try:
                reference = _digits(payment.payer_reference, 20, "payer_reference")
                if int(reference) == 0:
                    raise _InvalidField("payer_reference", "Informe o número positivo da guia original.")
                if payment.our_number != "":
                    raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
                identity = (int(reference), detail[87:95], detail[95:110])
                if identity in identities:
                    raise _InvalidField("payer_reference", "Informe a identidade original única: Seu Número, data e valor.")
                identities.add(identity)
            except _InvalidField as error:
                error.reference = payment.payer_reference
                raise
        total = 0
    header, batch = _headers(remittance, config, form)
    return _finish_transfer_file("104", header, batch, details, total)


def _build(remittance: PaymentRemittance | None, config: CaixaPagForConfig, *,
           cancellation: _Cancellation | None = None, acbr_federal_tax_profile: bool = False) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    entries = remittance.payments
    if not isinstance(entries, tuple) or not entries:
        raise _InvalidField("payments", "Informe um lote com pagamentos.")
    installments = tuple(entry if isinstance(entry, CaixaInstallmentPayment) else None for entry in entries)
    if cancellation is not None and any(installments):
        raise _InvalidField("payments", "A exclusão de agendamento parcelado exige confirmação da Caixa.")
    entries = tuple(entry.payment if isinstance(entry, CaixaInstallmentPayment) else entry for entry in entries)
    print_payments = tuple(entry if isinstance(entry, CaixaTaxPrintPayment) else None for entry in entries)
    for item in print_payments:
        if item is not None:
            original = item.payment.payment if isinstance(item.payment, CaixaLinkedFundsPayment) else item.payment
            if isinstance(original, DarfContributorPayment):
                original = original.payment
            if cancellation is not None or not isinstance(original, (GpsPayment, DarfPayment)):
                error = _InvalidField("payments", "A impressão Caixa aceita somente inclusão de GPS ou DARF.")
                error.reference = _diagnostic_reference(item)
                raise error
            if isinstance(item.payment, CaixaLinkedFundsPayment) and not isinstance(original, DarfPayment):
                error = _InvalidField("payment", "Fundos vinculados para impressão exigem DARF.")
                error.reference = _diagnostic_reference(item)
                raise error
    if any(print_payments) and len(entries) + sum(item is not None for item in print_payments) > 99999:
        raise _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
    prepared = tuple(_unpack_caixa_payment(item.payment if item is not None else entry)
                     for entry, item in zip(entries, print_payments))
    payments = tuple(payment for payment, _retentions, _segments_b in prepared)
    if cancellation is not None:
        for payment, retentions, segments_b in prepared:
            if retentions or segments_b is not None:
                error = _InvalidField("payments", "A exclusão Caixa não aceita complementos B ricos ou retenções C.")
                error.reference = _diagnostic_reference(payment)
                raise error
    linked_funds_batch = cancellation is None and isinstance(payments[0], CaixaLinkedFundsPayment)
    order_payment_batch = cancellation is None and isinstance(payments[0], CaixaOrderPayment)
    linked_funds_original = payments[0].payment if linked_funds_batch else None
    if isinstance(linked_funds_original, DarfContributorPayment):
        linked_funds_original = linked_funds_original.payment
    linked_funds_payment_type = type(linked_funds_original) if linked_funds_batch else None
    if cancellation is not None:
        cancellation.validate(remittance)
        payment_types = (cancellation.payment_type if isinstance(cancellation.payment_type, tuple)
                         else (cancellation.payment_type,))
    elif linked_funds_batch:
        payment_types = (CaixaLinkedFundsPayment,)
    elif order_payment_batch:
        payment_types = (CaixaOrderPayment,)
    else:
        payment_types = (
            AccountPayment, BoletoPayment, CaixaJudicialDepositPayment, ConcessionPayment, DarfPayment, FGTSPayment,
            DarfSimplesPayment, GareSpPayment, GpsPayment, DarfContributorPayment,
        )
    batch_type = next((kind for kind in payment_types if isinstance(payments[0], kind)), None)
    if batch_type is DarfContributorPayment:
        batch_type = DarfPayment
    fgts_batch = batch_type is FGTSPayment
    single_detail = linked_funds_batch or batch_type in (
        ConcessionPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, GpsPayment,
    )
    limit = 49999 if fgts_batch else 99999 if single_detail else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote admite até {limit} pagamentos.")
    if batch_type is AccountPayment:
        _preflight_account_details(prepared)
    details = []
    batch_form = None
    previous_document = None
    cancellation_keys: set[tuple[str, ...]] = set()
    total = 0
    for (payment, retentions, segments_b), print_payment, installment in zip(prepared, print_payments, installments):
        if not isinstance(payment, payment_types):
            if cancellation is not None:
                kind = {AccountPayment: "pagamentos em conta", CaixaOrderPayment: "ordens de pagamento", BoletoPayment: "boletos",
                        CaixaJudicialDepositPayment: "guias de depósito judicial",
                        ConcessionPayment: "contas de arrecadação"}.get(cancellation.payment_type, "tributos federais")
                error = _InvalidField("payments", f"A exclusão Caixa aceita apenas {kind}.")
                if isinstance(payment, (FGTSPayment, GareSpPayment) + _VEHICLE_TAX_PAYMENTS):
                    error.reference = payment.payer_reference
                raise error
            error = _InvalidField("payments", "Informe um pagamento em conta, Ordem de Pagamento Caixa, guia judicial, boleto, conta de arrecadação, FGTS, GPS, DARF, DARF Simples ou GARE-SP.")
            error.reference = _diagnostic_reference(payment)
            raise error
        linked_funds = payment if isinstance(payment, CaixaLinkedFundsPayment) else None
        order_payment = payment if isinstance(payment, CaixaOrderPayment) else None
        if order_payment is not None and not isinstance(order_payment.payment, AccountPayment):
            raise _InvalidField("payment", "Informe um AccountPayment para a Ordem de Pagamento Caixa.")
        original = linked_funds.payment if linked_funds is not None else order_payment.payment if order_payment is not None else payment
        contributor = original if isinstance(original, DarfContributorPayment) else None
        if contributor is not None:
            original = contributor.payment
            if not isinstance(original, DarfPayment):
                raise _InvalidField("payment", "Informe um DarfPayment para a identificação alternativa Caixa.")
        reference = _diagnostic_reference(original)
        field = "reference" if isinstance(original, (AccountPayment, CaixaJudicialDepositPayment)) else "payer_reference"
        try:
            installment_fields = _installment_fields(installment) if installment is not None else None
            if installment is not None and not isinstance(payment, (AccountPayment, CaixaOrderPayment, CaixaJudicialDepositPayment)):
                raise _InvalidField("payment", "O parcelamento Caixa exige conta, OP ou guia judicial.")
            if not isinstance(payment, batch_type) and not (batch_type is DarfPayment and isinstance(payment, DarfContributorPayment)):
                raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
            if linked_funds is not None and not isinstance(original, (ConcessionPayment, DarfPayment)):
                raise _InvalidField("payment", "Fundos vinculados Caixa aceitam somente arrecadação ou DARF.")
            if linked_funds is not None and type(original) is not linked_funds_payment_type:
                raise _InvalidField("payments", "Separe arrecadação e DARF em lotes distintos.")
            beneficiary_tax_id = (_linked_funds_beneficiary_tax_id(linked_funds.beneficiary_tax_id)
                                  if linked_funds is not None else None)
            document = _digits(reference, 20 if single_detail or fgts_batch else 6, field)
            number = int(document)
            tax_cancellation = cancellation is not None and isinstance(original, (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment))
            if cancellation is not None:
                if not tax_cancellation:
                    key = ((document,) if order_payment is not None else
                           (document, _date_field(original.payment_date, "payment_date")))
                    if number == 0 or key in cancellation_keys:
                        raise _InvalidField(field, "Informe número original positivo e sem repetição na mesma data.")
                    cancellation_keys.add(key)
                elif number == 0:
                    raise _InvalidField(field, "Informe o Seu Número original positivo.")
            elif number == 0 or (previous_document is not None and number != previous_document + 1):
                raise _InvalidField(field, "Use números de documento positivos e consecutivos no arquivo.")
            sequence = len(details) + 1
            if isinstance(original, ConcessionPayment):
                if original.our_number != "":
                    raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
                detail, cents = _concession_segment(original, sequence, "104", movement="900" if cancellation else "000")
                if beneficiary_tax_id is not None:
                    detail = _with_linked_funds_beneficiary(detail, beneficiary_tax_id)
                records, form = (detail,), "11"
            elif isinstance(original, FGTSPayment):
                records, cents = _caixa_fgts_segments(original, sequence, movement="900" if cancellation else "000")
                form = "11"
            elif isinstance(original, BoletoPayment):
                records, form, cents = _boleto(original, sequence, remittance.company, cancellation=cancellation is not None)
                if batch_form is not None and batch_form != form:
                    if "47" in (batch_form, form):
                        raise _InvalidField("barcode", "Separe o Pix QR em um lote próprio.")
                    raise _InvalidField("barcode", "Separe títulos Caixa e de outros bancos em lotes distintos.")
            elif isinstance(original, (GpsPayment, DarfPayment, DarfSimplesPayment)):
                detail, cents, form = _tax_segment(original, sequence, movement="900" if cancellation else "000",
                                                   contributor=contributor,
                                                   allow_alphanumeric_cnpj=acbr_federal_tax_profile,
                                                   allow_thirteenth_salary=acbr_federal_tax_profile)
                if beneficiary_tax_id is not None:
                    detail = _with_linked_funds_beneficiary(detail, beneficiary_tax_id)
                records = (detail, _tax_print_segment(print_payment, sequence + 1)) if print_payment else (detail,)
            elif isinstance(original, GareSpPayment):
                if cancellation and original.our_number != "":
                    raise _InvalidField("our_number", "Deixe em branco o número atribuído pela Caixa.")
                detail, cents, form = _gare_sp_segment(original, sequence, movement="900" if cancellation else "000")
                if batch_form is not None and batch_form != form:
                    raise _InvalidField("payments", "Guias GARE-SP de tributos diferentes exigem lotes distintos.")
                records = (detail,)
            elif order_payment is not None:
                a, b, cents = _order_payment_segments(order_payment, sequence, document,
                                                      movement="900" if cancellation else "000",
                                                      installment_fields=installment_fields)
                records, form = (a, b), "10"
            elif isinstance(original, CaixaJudicialDepositPayment):
                a, b, cents = _judicial_deposit_segments(original, sequence, document,
                                                         movement="900" if cancellation else "000",
                                                         installment_fields=installment_fields)
                records, form = (a, b), "71"
            else:
                a, b, form, cents = _segments(original, sequence, document, movement="900" if cancellation else "000",
                                              installment_fields=installment_fields)
                if batch_form is not None and batch_form != form:
                    raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
                b_records = (b,) if segments_b is None else _rich_b_records(original, segments_b, sequence, form)
                records = (
                    a, *b_records, *(
                        _segment_c("104", 1, sequence + 1 + len(b_records) + offset, retention)
                        for offset, retention in enumerate(retentions)
                    ),
                )
            # O compromisso 03 aceita TED de mesma titularidade, boletos e
            # concessionárias; os demais serviços exigem outro compromisso.
            agreement = remittance.company.agreement_code if isinstance(remittance.company, Company) else ""
            if isinstance(agreement, str) and agreement[6:8] == "03":
                if isinstance(original, AccountPayment) and order_payment is None:
                    if form != "41" or retentions:
                        raise _InvalidField("payments", "Autopagamento Caixa aceita somente TED sem retenções.")
                    if _registration_alphanumeric(original.beneficiary.tax_id) != _registration_alphanumeric(remittance.company.tax_id):
                        raise _InvalidField("beneficiary", "A TED de autopagamento exige a mesma titularidade da empresa.")
                elif isinstance(original, BoletoPayment) and form in ("30", "31"):
                    pass
                elif isinstance(original, ConcessionPayment) and linked_funds is None:
                    pass
                else:
                    raise _InvalidField("payments", "O compromisso 03 aceita TED própria, boleto ou concessionária.")
            if tax_cancellation:
                key = (document, _date_field(original.payment_date, "payment_date"), f"{cents:015d}")
                if number == 0 or key in cancellation_keys:
                    raise _InvalidField(field, "Informe a identidade original única: Seu Número, data e valor.")
                cancellation_keys.add(key)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        previous_document = number
        batch_form = form
        if cancellation is None:
            total += cents
    header, batch = _headers(remittance, config, batch_form, commitments=("01", "03"),
                             commitment_message="O compromisso deve ser 01 ou 03 para pagamentos.",
                             account_alphanumeric=batch_type in (AccountPayment, BoletoPayment))
    return _finish_transfer_file("104", header, batch, details, total)


def _build_payroll(remittance: PaymentRemittance | None, config: CaixaPagForConfig, *,
                   cancellation: _Cancellation | None = None) -> bytes:
    """Gera inclusão ou exclusão de folha Caixa C/30/01/041."""
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um empregado.")
    if len(payments) > 49999:
        raise _InvalidField("payments", "A folha Caixa admite até 49999 empregados por lote.")
    if cancellation is not None:
        cancellation.validate(remittance)
    details = []
    total = 0
    previous_document = None
    cancellation_keys = set()
    for entry in payments:
        payment = entry.payment if isinstance(entry, CaixaPayrollPayment) else entry
        reference = getattr(payment, "reference", None)
        try:
            if not isinstance(entry, CaixaPayrollPayment):
                raise _InvalidField("payments", "A folha Caixa aceita somente CaixaPayrollPayment.")
            if not isinstance(payment, AccountPayment):
                raise _InvalidField("payment", "Informe o pagamento em conta do empregado.")
            document = _digits(payment.reference, 6, "reference")
            number = int(document)
            if cancellation is None:
                if number == 0 or (previous_document is not None and number != previous_document + 1):
                    raise _InvalidField("reference", "Use referências positivas e consecutivas de seis dígitos na folha Caixa.")
            else:
                key = (document, _date_field(payment.payment_date, "payment_date"))
                if number == 0 or key in cancellation_keys:
                    raise _InvalidField("reference", "Informe número original positivo e sem repetição na mesma data.")
                cancellation_keys.add(key)
            detail, identification, cents = _payroll_segments(
                entry, len(details) + 1, document, movement="900" if cancellation else "000",
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((detail, identification))
        previous_document = number
        total += cents
    header, batch = _headers(
        remittance, config, "01", service="30", commitments=("02", "06"),
        commitment_message="O tipo de compromisso deve ser 02 ou 06 para folha Caixa.",
    )
    return _finish_transfer_file("104", header, batch, details, total)


class CaixaPagForGenerator:
    """Gera um lote Caixa de pagamentos em conta, guias judiciais, boletos, arrecadação, FGTS ou tributos."""

    def __init__(self, config: CaixaPagForConfig):
        self.config = config

    def generate(
        self, remittance: PaymentRemittance | None, *, tax_profile: str | None = None, darj_profile: str | None = None,
        payment_messages: tuple[str | None, ...] | None = None,
    ) -> GenerationResult:
        """Gera a remessa padrão ou usa os perfis tributários explícitos do ACBr."""
        tax = _resolve_acbr_vehicle_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if tax and darj:
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile",
            ),))
        federal = bool(tax and _is_federal_tax_batch(remittance))
        result = self._generate(remittance, acbr_vehicle_tax=bool(tax and not federal), acbr_darj=darj,
                                acbr_federal_tax_profile=federal)
        if result.errors:
            return result
        try:
            return GenerationResult(content=_payment_messages(result.content, remittance.payments, payment_messages))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        tax_profile: str | None = None, darj_profile: str | None = None,
        batch_messages: tuple[str | None, ...] | None = None,
        batch_addresses: tuple[PostalAddress | None, ...] | None = None,
        payment_messages: tuple[tuple[str | None, ...] | None, ...] | None = None,
    ) -> GenerationResult:
        """Reúne lotes Caixa válidos em um arquivo com cabeçalho e convênio comuns."""
        try:
            remittances = _require_batch_remittances(remittances)
            messages = _batch_option_values(batch_messages, len(remittances), "batch_messages")
            addresses = _batch_option_values(batch_addresses, len(remittances), "batch_addresses")
            individual_messages = _batch_option_values(payment_messages, len(remittances), "payment_messages")
            tax = _resolve_acbr_vehicle_tax_compatibility(tax_profile)
            if isinstance(tax, Diagnostic):
                return GenerationResult(errors=(tax,))
            darj = _resolve_acbr_darj_compatibility(darj_profile)
            if isinstance(darj, Diagnostic):
                return GenerationResult(errors=(darj,))
            def first_payment(remittance):
                return remittance.payments[0] if isinstance(remittance.payments, tuple) and remittance.payments else None
            if tax and not any(isinstance(first_payment(remittance), _VEHICLE_TAX_PAYMENTS)
                               or _is_federal_tax_batch(remittance) for remittance in remittances):
                raise _InvalidField("tax_profile", "O perfil tributário exige um lote de tributo federal ou veicular.")
            if darj and not any(isinstance(first_payment(remittance), DarjPayment) for remittance in remittances):
                raise _InvalidField("darj_profile", "O perfil DARJ exige ao menos um lote DARJ.")
            header = None
            batches = []
            record_count = 2
            previous_document = None
            for remittance, message, address, individual in zip(remittances, messages, addresses, individual_messages):
                first = first_payment(remittance)
                result = self.generate(
                    remittance,
                    tax_profile=tax_profile if tax and (isinstance(first, _VEHICLE_TAX_PAYMENTS)
                                                       or _is_federal_tax_batch(remittance)) else None,
                    darj_profile=darj_profile if darj and isinstance(first, DarjPayment) else None,
                    payment_messages=individual,
                )
                if result.errors:
                    return result
                rows = result.content.decode("ascii").splitlines()
                _batch_header_overrides(rows, message, address)
                if header is None:
                    header = rows[0]
                elif rows[0] != header:
                    raise _InvalidField("remittances", "Os lotes devem compartilhar o cabeçalho; Pix exige arquivo separado.")
                batch = rows[1:-1]
                for row in batch[1:-1]:
                    segment = row[13]
                    if segment == "A":
                        reference, field = row[73:79], "reference"
                    elif segment == "J" and row[14] != " ":
                        reference, field = row[182:188], "payer_reference"
                    elif segment == "O":
                        reference, field = row[122:142].strip(), "payer_reference"
                    elif segment == "N":
                        reference, field = row[17:37].strip(), "payer_reference"
                    else:
                        continue
                    if not reference.isascii() or not reference.isdigit() or int(reference) == 0:
                        raise _InvalidField(field, "Informe número de documento positivo para cada pagamento.")
                    number = int(reference)
                    if previous_document is not None and number != previous_document + 1:
                        raise _InvalidField(field, "Use números de documento consecutivos em todos os lotes do arquivo.")
                    previous_document = number
                record_count += len(batch)
                if record_count > _MAX_FILE_RECORDS:
                    raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
                batches.append(batch)
            return GenerationResult(content=_assemble_batches("104", header, batches, "000000" + " " * 205))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_cancellation_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, operations: tuple[str, ...],
        original_agreement_code: str, last_file_sequence: int, tax_profile: str | None = None,
        batch_messages: tuple[str | None, ...] | None = None,
        batch_addresses: tuple[PostalAddress | None, ...] | None = None,
    ) -> GenerationResult:
        """Combina lotes de exclusão, preservando os dados originais de cada modalidade."""
        try:
            remittances = _require_batch_remittances(remittances)
            messages = _batch_option_values(batch_messages, len(remittances), "batch_messages")
            addresses = _batch_option_values(batch_addresses, len(remittances), "batch_addresses")
            generators = {
                "account": self.generate_account_cancellation,
                "order": self.generate_order_cancellation,
                "judicial_deposit": self.generate_judicial_deposit_cancellation,
                "boleto": self.generate_boleto_cancellation,
                "concession": self.generate_concession_cancellation,
                "fgts": self.generate_fgts_cancellation,
                "tax": self.generate_tax_cancellation,
                "vehicle_tax_acbr": self.generate_acbr_vehicle_tax_cancellation,
                "darj_acbr": self.generate_acbr_darj_cancellation,
                "payroll": self.generate_payroll_cancellation,
            }
            if (not isinstance(operations, tuple) or len(operations) != len(remittances)
                    or any(not isinstance(operation, str) or operation not in generators for operation in operations)):
                raise _InvalidField("operations", "Informe uma modalidade de exclusão válida por lote.")
            tax = _resolve_acbr_vehicle_tax_compatibility(tax_profile)
            if isinstance(tax, Diagnostic):
                return GenerationResult(errors=(tax,))
            if tax and not any(operation == "tax" and _is_federal_tax_batch(remittance)
                               for remittance, operation in zip(remittances, operations)):
                raise _InvalidField("tax_profile", "O perfil tributário exige ao menos uma exclusão de tributo federal.")
            header = None
            batches = []
            record_count = 2
            keys = set()
            order_references = set()
            for remittance, operation, message, address in zip(remittances, operations, messages, addresses):
                options = ({"tax_profile": tax_profile}
                           if operation == "tax" and tax and _is_federal_tax_batch(remittance) else {})
                result = generators[operation](remittance, original_agreement_code=original_agreement_code,
                                               last_file_sequence=last_file_sequence, **options)
                if result.errors:
                    return result
                rows = result.content.decode("ascii").splitlines()
                _batch_header_overrides(rows, message, address)
                if header is None:
                    header = rows[0]
                elif rows[0] != header:
                    raise _InvalidField("remittances", "Os lotes devem compartilhar o cabeçalho; Pix exige arquivo separado.")
                batch = rows[1:-1]
                for row in batch[1:-1]:
                    segment = row[13]
                    if segment == "A":
                        reference, field, day = row[73:79], "reference", row[93:101]
                    elif segment == "J" and row[14] != " ":
                        reference, field, day = row[182:188], "payer_reference", row[144:152]
                    elif segment == "O":
                        reference, field, day = row[122:142].strip(), "payer_reference", row[99:107]
                    elif segment == "N":
                        reference, field, day = row[17:37].strip(), "payer_reference", row[87:95]
                    else:
                        continue
                    if operation == "order":
                        if int(reference) in order_references:
                            raise _InvalidField(field, "A referência original da ordem está repetida entre os lotes.")
                        order_references.add(int(reference))
                    key = (int(reference), day, row[95:110]) if segment == "N" else (int(reference), day)
                    if key in keys:
                        raise _InvalidField(field, "O pagamento original está repetido entre os lotes.")
                    keys.add(key)
                record_count += len(batch)
                if record_count > _MAX_FILE_RECORDS:
                    raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
                batches.append(batch)
            return GenerationResult(content=_assemble_batches("104", header, batches, "000000" + " " * 205))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll(self, remittance: PaymentRemittance | None) -> GenerationResult:
        """Gera a inclusão de folha Caixa em ``104/080/C/30/01/041``."""
        try:
            return GenerationResult(content=_build_payroll(remittance, self.config))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                      last_file_sequence: int) -> GenerationResult:
        """Gera exclusões dos empregados selecionados usando os dados da folha original."""
        try:
            cancellation = _Cancellation(original_agreement_code, last_file_sequence, AccountPayment)
            return GenerationResult(content=_build_payroll(remittance, self.config, cancellation=cancellation))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_account_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                      last_file_sequence: int) -> GenerationResult:
        """Gera exclusões A com os pagamentos originais e um novo NSA após o último enviado."""
        return self._generate(remittance, cancellation=_Cancellation(original_agreement_code, last_file_sequence, AccountPayment))

    def generate_order_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                    last_file_sequence: int) -> GenerationResult:
        """Gera exclusões de ordens de pagamento preservando os detalhes originais."""
        return self._generate(remittance, cancellation=_Cancellation(original_agreement_code, last_file_sequence, CaixaOrderPayment))

    def generate_judicial_deposit_cancellation(self, remittance: PaymentRemittance | None, *,
                                               original_agreement_code: str, last_file_sequence: int) -> GenerationResult:
        """Gera exclusões de guias judiciais preservando os dados originais."""
        return self._generate(
            remittance, cancellation=_Cancellation(original_agreement_code, last_file_sequence, CaixaJudicialDepositPayment),
        )

    def generate_boleto_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                     last_file_sequence: int) -> GenerationResult:
        """Gera exclusões J com o boleto original, seu complemento J52 e um novo NSA."""
        return self._generate(remittance, cancellation=_Cancellation(original_agreement_code, last_file_sequence, BoletoPayment))

    def generate_concession_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                         last_file_sequence: int) -> GenerationResult:
        """Exclui os agendamentos de arrecadação selecionados com um O por conta original."""
        cancellation = _Cancellation(original_agreement_code, last_file_sequence, ConcessionPayment)
        return self._generate(remittance, cancellation=cancellation)

    def generate_fgts_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                   last_file_sequence: int) -> GenerationResult:
        """Exclui guias FGTS 0181 preservando o segmento complementar W1."""
        cancellation = _Cancellation(original_agreement_code, last_file_sequence, FGTSPayment)
        return self._generate(remittance, cancellation=cancellation)

    def generate_tax_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                  last_file_sequence: int, tax_profile: str | None = None) -> GenerationResult:
        """Exclui agendamentos N1 a N4 preservando os dados da guia original."""
        tax = _resolve_acbr_vehicle_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if tax and not _is_federal_tax_batch(remittance):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "O perfil tributário exige GPS, DARF ou DARF Simples.", "tax_profile",
            ),))
        cancellation = _Cancellation(original_agreement_code, last_file_sequence,
                                     (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, DarfContributorPayment))
        return self._generate(remittance, cancellation=cancellation, acbr_federal_tax_profile=tax)

    def generate_acbr_vehicle_tax_cancellation(
        self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
        last_file_sequence: int,
    ) -> GenerationResult:
        """Solicita exclusão estrutural N5--N7, sujeita a homologação Caixa."""
        cancellation = _Cancellation(original_agreement_code, last_file_sequence, _VEHICLE_TAX_PAYMENTS)
        return self._generate(remittance, cancellation=cancellation, acbr_vehicle_tax=True)

    def generate_acbr_darj_cancellation(
        self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
        last_file_sequence: int,
    ) -> GenerationResult:
        """Solicita exclusão estrutural N8, sujeita a homologação Caixa."""
        cancellation = _Cancellation(original_agreement_code, last_file_sequence, DarjPayment)
        return self._generate(remittance, cancellation=cancellation, acbr_darj=True)

    def _generate(self, remittance: PaymentRemittance | None, *,
                  cancellation: _Cancellation | None = None, acbr_vehicle_tax: bool = False,
                  acbr_darj: bool = False, acbr_federal_tax_profile: bool = False) -> GenerationResult:
        try:
            content = (_build_acbr_darj(remittance, self.config, cancellation=cancellation) if acbr_darj
                       else _build_acbr_vehicle_tax(remittance, self.config, cancellation=cancellation) if acbr_vehicle_tax
                       else _build(remittance, self.config, cancellation=cancellation,
                                   acbr_federal_tax_profile=acbr_federal_tax_profile))
            return GenerationResult(content=content)
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
