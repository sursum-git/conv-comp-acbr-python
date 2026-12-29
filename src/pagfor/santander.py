"""Remessa Santander CNAB 240 para fornecedores, arquivo 060 e lotes 010, 030 ou 031."""

from datetime import datetime
from collections.abc import Mapping
import re

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _assemble_batches, _cents, _check_digit, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _require_account_representation, _require_batch_remittances, _tax_id, _tax_id_alphanumeric, _text, _transfer,
    _unique_schedule_number, _zero_padded_reference,
)
from .diagnostics import Diagnostic, GenerationResult
from ._cnab240_boleto import _conventional_complement, _j_amounts, _j52_segments, _reject_unsupported_dda
from ._cnab240_batch_address import _batch_address_fields
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_federal_tax import _darf_contributor, _federal_tax_segment, _resolve_acbr_federal_tax_compatibility
from ._cnab240_fgts import _fgts_collection_barcode, _fgts_w1_segment
from ._cnab240_gare_sp import generic_gare_sp_segment
from ._cnab240_segment_c import _segment_c
from ._cnab240_supplier import _concession_segment
from ._pix import _CNPJ, _SISPAG_STATIC_KEY, _pix_address_kind, _pix_registration, _transfer_b_fields
from ._santander_account import _destination
from ._santander_ipva import _ipva_segment
from ._santander_vehicle_query import _vehicle_query_segment
from ._santander_vehicle_taxes import (
    _dpvat_duplicate_key, _dpvat_segment, _licensing_duplicate_key, _licensing_segment,
)
from ._tax_return import valid_numeric_registration
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    Cnab240Retention, DarfContributorPayment, DarfPayment, DarfSimplesPayment, DpvatPayment, FGTSPayment, GareSpPayment, GpsPayment,
    IdentifiedParty, IpvaPayment, LicensingPayment,
    PaymentRemittance, PixTransferPayment, PostalAddress, SantanderConventionalSegmentB,
    SantanderConventionalSegmentBPayment, SantanderJudicialTedPayment, SantanderFinancialInstitutionTedPayment, SantanderOrderPayment, SantanderCashPayment, SantanderScheduleInstruction,
    SantanderDpvatPayment, SantanderLicensingPayment, SantanderOctPayment, SantanderRetentionPayment, SantanderStaticQrPixPayment,
    SantanderTaxScheduleInstruction, SantanderVehicleTaxQuery,
)


_TRANSFER_KEYS = re.compile(_SISPAG_STATIC_KEY.pattern + "|" + _CNPJ.pattern)
_SCHEDULE_TED_PURPOSES = frozenset(("00001", "00002", "00003", "00005", "00006", "00007", "00008",
                                    "00009", "00010", "00101"))
_SANTANDER_VEHICLE_FORMS = frozenset(("25", "26", "27"))
_SANTANDER_GARE_SP_FORMS = {"ICMS": "22", "DR": "23", "ITCMD": "24"}
_SANTANDER_FGTS_REVENUE_CODES = frozenset(("0418", "0604"))
_MAX_ACCOUNT_DETAIL_RECORDS = 99999


def _account_fields(account: BankAccount, *, beneficiary: bool, pix: bool = False) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    if not beneficiary:
        _require_account_representation(account, allowed_types=(None, "01"))
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado deve ficar em branco.")
    branch_digit = _check_digit(account.branch_digit, "branch_digit", allow_blank=True)
    number = account.account_number
    digit = _check_digit(account.account_digit, "account_digit")
    if pix:
        if account.account_type not in (None, "01", "03"):
            raise _InvalidField("account_type", "Informe conta corrente ou poupança. Conta de pagamento exige segmento C.")
        if isinstance(number, str):
            number = re.sub("[A-Za-z]", "0", number)
        if digit.isalpha():
            digit = "0"
    branch = _digits(account.branch_number, 5, "branch_number")
    number = _digits(number, 12, "account_number")
    if pix and int(branch) == 0:
        raise _InvalidField("branch_number", "Informe a agência da conta de crédito.")
    if pix and int(number) == 0:
        raise _InvalidField("account_number", "Informe o número da conta de crédito.")
    return branch + (" " if beneficiary else branch_digit) + number + digit + " "


def _company_fields(company: Company, *, pix_transfer: bool = False) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account, beneficiary=False)
    if company.bank_account.bank_code != "033":
        raise _InvalidField("bank_code", "Informe uma conta de origem Santander (033).")
    agreement = _digits(company.agreement_code, 20, "agreement_code", exact=True)
    if not agreement.startswith("0033"):
        raise _InvalidField("agreement_code", "Informe o convênio completo com prefixo bancário 0033.")
    registration = _registration_alphanumeric(company.tax_id)
    return registration + agreement + account + _text(company.name, 30, "name")


def _payroll_company_fields(company: Company) -> str:
    """Campos da empresa no header Santander de folha (DV de agência reservado)."""
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account, beneficiary=False)
    if company.bank_account.bank_code != "033":
        raise _InvalidField("bank_code", "Informe uma conta de origem Santander (033).")
    agreement = _digits(company.agreement_code, 20, "agreement_code", exact=True)
    if not agreement.startswith("0033"):
        raise _InvalidField("agreement_code", "Informe o convênio completo com prefixo bancário 0033.")
    return (
        _pix_registration(company.tax_id)
        + agreement
        + account[:5] + " " + account[6:]
        + _text(company.name, 30, "name")
    )


def _payroll_account_segments(payment: object, sequence: int, *, credit_history_code: str = "00000") -> tuple[str, str, str, int]:
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payments", "Informe somente pagamentos em conta para a folha Santander.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o empregado favorecido da folha Santander.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do empregado.")
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    if destination != "033":
        raise _InvalidField("bank_code", "A folha Santander aceita somente crédito interno no banco 033.")
    if account.account_type not in (None, "01", "03"):
        raise _InvalidField("account_type", "A folha Santander aceita conta corrente ou poupança.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "A folha Santander não aceita conta de pagamento.")
    if payment.transfer_method is not None:
        raise _InvalidField("transfer_method", "A folha Santander não aceita TED ou DOC.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "A folha Santander não aceita finalidade TED ou DOC.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A folha Santander não aceita ISPB.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "A folha Santander não aceita complemento B de outro banco.")
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para a folha Santander.")
    tax_id = _digits(beneficiary.tax_id, 11, "tax_id", exact=True)
    if not valid_numeric_registration(tax_id.zfill(14), cpf=True):
        raise _InvalidField("tax_id", "Informe um CPF válido para o empregado da folha Santander.")
    account_fields = _account_fields(account, beneficiary=True)
    cents = _cents(payment.amount)
    form = "05" if account.account_type == "03" else "01"
    segment_a = _record(
        "03300013", f"{sequence:05d}", "A000", "000", destination, account_fields,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, "00", " " * 10, "0", " " * 10,
    )
    segment_b = _record(
        "03300013", f"{sequence + 1:05d}", "B   ", "1", tax_id.zfill(14),
        " " * 30, "00000", " " * 50, "0" * 8, " " * 2,
        _date_field(payment.payment_date, "payment_date"), f"{cents:015d}", "0" * 60,
        "0000", " " * 11, credit_history_code, " " * 10,
    )
    return segment_a, segment_b, form, cents


def _validate_pix_banking_account(account: BankAccount) -> None:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    if account.account_type not in (None, "01", "02", "03"):
        raise _InvalidField(
            "account_type", "Informe conta corrente (01), de pagamento (02) ou poupança (03) no Pix Santander.",
        )


def _validate_pix_payment_account_representation(account: BankAccount) -> None:
    """Recusa dados de conta que não seriam enviados no segmento A ou C."""
    if account.account_type != "02" and account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "Informe conta de pagamento somente com account_type 02.")
    if account.account_type == "02":
        for field in ("branch_number", "branch_digit", "account_number", "account_digit", "branch_account_digit"):
            value = getattr(account, field)
            if value is not None and (not isinstance(value, str) or value.strip(" 0")):
                raise _InvalidField(field, "Omita agência e conta convencionais para conta de pagamento.")


def _uses_payment_account_segment_c(payment: object, *, static_qr: bool = False) -> bool:
    if not isinstance(payment, (AccountPayment, PixTransferPayment)):
        return False
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary) or not isinstance(beneficiary.bank_account, BankAccount):
        return False
    return (beneficiary.bank_account.account_type == "02"
            and (not isinstance(payment, PixTransferPayment) or payment.pix_key is None or static_qr))


def _payment_reference(payment: object) -> str | None:
    if type(payment) is DarfContributorPayment:
        return getattr(payment.payment, "payer_reference", None)
    if isinstance(payment, (SantanderJudicialTedPayment, SantanderFinancialInstitutionTedPayment)):
        return _payment_reference(payment.payment)
    if isinstance(payment, (SantanderDpvatPayment, SantanderLicensingPayment)):
        return _payment_reference(payment.payment)
    return getattr(payment, "reference", getattr(payment, "payer_reference", None))


def _static_qr_entry(entry: object) -> bool:
    if isinstance(entry, SantanderScheduleInstruction):
        entry = entry.original_payment
    return isinstance(entry, SantanderStaticQrPixPayment)


def _validate_maintenance_profiles(entry: SantanderScheduleInstruction) -> None:
    original = entry.original_payment
    pix = isinstance(original, (PixTransferPayment, SantanderStaticQrPixPayment)) or (
        isinstance(original, BoletoPayment) and original.pix_key is not None
    )
    if entry.pix_maintenance_profile not in (None, "structural"):
        raise _InvalidField("pix_maintenance_profile", "Informe o perfil structural ou omita-o.")
    if pix and entry.pix_maintenance_profile != "structural":
        raise _InvalidField("original_payment", "Manutenção de Pix exige perfil structural explícito.")
    if not pix and entry.pix_maintenance_profile is not None:
        raise _InvalidField("pix_maintenance_profile", "A opção aplica-se somente à manutenção Pix.")
    if pix and entry.action not in ("block", "unblock"):
        raise _InvalidField("action", "A manutenção Pix aceita apenas block ou unblock.")
    oct_payment = isinstance(original, SantanderOctPayment)
    if entry.oct_maintenance_profile not in (None, "structural"):
        raise _InvalidField("oct_maintenance_profile", "Informe o perfil structural ou omita-o.")
    if oct_payment and entry.oct_maintenance_profile != "structural":
        raise _InvalidField("original_payment", "Manutenção de OCT exige perfil structural explícito.")
    if not oct_payment and entry.oct_maintenance_profile is not None:
        raise _InvalidField("oct_maintenance_profile", "A opção aplica-se somente à manutenção OCT.")
    if oct_payment and entry.action not in ("block", "unblock"):
        raise _InvalidField("action", "A manutenção OCT aceita apenas block ou unblock.")
    fgts_payment = isinstance(original, FGTSPayment)
    if entry.fgts_maintenance_profile not in (None, "structural"):
        raise _InvalidField("fgts_maintenance_profile", "Informe o perfil structural ou omita-o.")
    if fgts_payment and entry.fgts_maintenance_profile != "structural":
        raise _InvalidField("original_payment", "Manutenção de FGTS exige perfil structural explícito.")
    if not fgts_payment and entry.fgts_maintenance_profile is not None:
        raise _InvalidField("fgts_maintenance_profile", "A opção aplica-se somente à manutenção FGTS.")
    if fgts_payment and entry.action not in ("block", "unblock"):
        raise _InvalidField("action", "A manutenção FGTS aceita apenas block ou unblock.")


def _unpack_conventional_segment_b(
    entry: object,
) -> tuple[object, tuple[SantanderConventionalSegmentB, ...] | None]:
    if not isinstance(entry, SantanderConventionalSegmentBPayment):
        return entry, None
    payment, segments_b = entry.payment, entry.segments_b
    if not isinstance(payment, (AccountPayment, BoletoPayment, GpsPayment, DarfPayment)) and not (
            type(payment) is DarfContributorPayment and isinstance(payment.payment, DarfPayment)):
        error = _InvalidField("payment", "O segmento B convencional Santander exige conta, boleto, GPS ou DARF.")
        error.reference = _payment_reference(payment)
        raise error
    if not isinstance(segments_b, tuple) or not all(isinstance(segment, SantanderConventionalSegmentB) for segment in segments_b):
        error = _InvalidField("segments_b", "Informe uma tupla de segmentos B convencionais Santander.")
        error.reference = _payment_reference(payment)
        raise error
    if not isinstance(payment, AccountPayment) and len(segments_b) != 1:
        error = _InvalidField("segments_b", "Informe exatamente um segmento B adicional para boleto ou tributo.")
        error.reference = _payment_reference(payment)
        raise error
    return payment, segments_b


def _retention_payment(
    entry: SantanderRetentionPayment,
) -> tuple[AccountPayment, tuple[SantanderConventionalSegmentB, ...] | None, tuple[Cnab240Retention, ...]]:
    payment, segments_b = _unpack_conventional_segment_b(entry.payment)
    if not isinstance(payment, AccountPayment):
        error = _InvalidField("payment", "Informe um pagamento em conta para as retenções Santander.")
        error.reference = _payment_reference(payment)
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
        if account.account_type not in (None, "01"):
            error = _InvalidField(
                "account_type", "As retenções Santander aceitam somente conta corrente convencional.",
            )
            error.reference = payment.reference
            raise error
        if account.payment_account_number is not None:
            error = _InvalidField(
                "payment_account_number", "As retenções Santander não aceitam conta de pagamento.",
            )
            error.reference = payment.reference
            raise error
    return payment, segments_b, retentions


def _unpack_santander_payment(
    entry: object,
) -> tuple[object, tuple[SantanderConventionalSegmentB, ...] | None, tuple[Cnab240Retention, ...]]:
    if isinstance(entry, (SantanderJudicialTedPayment, SantanderFinancialInstitutionTedPayment)):
        if not isinstance(entry.payment, AccountPayment):
            raise _InvalidField("payment", "Informe um pagamento em conta para a TED especial Santander.")
        return entry.payment, None, ()
    if isinstance(entry, SantanderStaticQrPixPayment):
        if not isinstance(entry.payment, PixTransferPayment):
            raise _InvalidField("payment", "Informe uma transferência Pix para o QR estático Santander.")
        return entry.payment, None, ()
    if isinstance(entry, SantanderRetentionPayment):
        return _retention_payment(entry)
    payment, segments_b = _unpack_conventional_segment_b(entry)
    return payment, segments_b, ()


def _conventional_b_optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _conventional_b_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str]:
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço do segmento B convencional Santander.")
    postal_code = "0" * 8 if address.postal_code == "" else _digits(address.postal_code, 8, "address.postal_code")
    return (
        _conventional_b_optional_text(address.street, 30, "address.street"),
        _zero_padded_reference(address.number, 5, "address.number"),
        _conventional_b_optional_text(address.complement, 15, "address.complement"),
        _conventional_b_optional_text(address.neighborhood, 15, "address.neighborhood"),
        _conventional_b_optional_text(address.city, 20, "address.city"),
        postal_code,
        _conventional_b_optional_text(address.state, 2, "address.state"),
    )


def _conventional_b_amount(value, field: str) -> str:
    return f"{_cents(value, field, allow_zero=True, integer_digits=13):015d}"


def _conventional_b_government_unit(value: int) -> str:
    if type(value) is not int or not 0 <= value < 100000:
        raise _InvalidField("government_unit_code", "Informe um inteiro de até 5 posições.")
    return f"{value:05d}"


def _conventional_b_history(segment: SantanderConventionalSegmentB) -> str:
    legacy = _conventional_b_government_unit(segment.government_unit_code)
    code = segment.credit_history_code
    if code is None:
        return legacy
    if type(code) is not int or not 0 <= code < 10000:
        raise _InvalidField("credit_history_code", "Informe um inteiro de até 4 posições.")
    if segment.government_unit_code != 0:
        raise _InvalidField("credit_history_code", "Não combine o código histórico com unidade gestora não zerada.")
    return f"{code:04d}0"


def _conventional_segment_b(segment: SantanderConventionalSegmentB, sequence: int) -> str:
    if not isinstance(segment, SantanderConventionalSegmentB):
        raise _InvalidField("segments_b", "Informe um segmento B convencional Santander válido.")
    registration = _registration_alphanumeric(segment.tax_id)
    street, number, complement, neighborhood, city, postal_code, state = _conventional_b_address(segment.address)
    due_date = "0" * 8 if segment.due_date is None else _date_field(segment.due_date, "due_date")
    return _record(
        "03300013", f"{sequence:05d}", "B", " " * 3, registration,
        street, number, complement, neighborhood, city, postal_code, state, due_date,
        _conventional_b_amount(segment.amount, "amount"),
        _conventional_b_amount(segment.abatement, "abatement"),
        _conventional_b_amount(segment.discount, "discount"),
        _conventional_b_amount(segment.interest, "interest"),
        _conventional_b_amount(segment.penalty, "penalty"),
        "0000", " " * 11, _conventional_b_history(segment),
        " " * 10 if segment.credit_history_code is not None else " N" + " " * 8,
    )


def _conventional_segment_b_records(
    segments_b: tuple[SantanderConventionalSegmentB, ...], sequence: int,
) -> tuple[str, ...]:
    return tuple(_conventional_segment_b(segment, sequence + 1 + offset) for offset, segment in enumerate(segments_b))


def _nonaccount_segment_b_records(segments_b: tuple[SantanderConventionalSegmentB, ...],
                                  sequence: int) -> tuple[str, ...]:
    for segment in segments_b:
        if segment.credit_history_code is not None:
            raise _InvalidField("credit_history_code", "O histórico de crédito é exclusivo de pagamentos em conta.")
        if segment.government_unit_code != 0:
            raise _InvalidField("government_unit_code", "A unidade gestora não é suportada neste pagamento.")
    return _conventional_segment_b_records(segments_b, sequence)


def _neutral_conventional_segment_b(beneficiary: Beneficiary, sequence: int) -> str:
    return _record(
        "03300013", f"{sequence:05d}", "B   ", _registration_alphanumeric(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 8, "0" * 75,
        "0000", " " * 11, "00000", " N", " " * 8,
    )


def _santander_order_payment_segments(payment: SantanderOrderPayment, sequence: int) -> tuple[str, str, int]:
    """Gera A/B da OP/recibo sem inferir uma conta de crédito inexistente."""
    if not isinstance(payment, SantanderOrderPayment):
        raise _InvalidField("payments", "Informe uma Ordem de Pagamento/Recibo Santander.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido da Ordem de Pagamento/Recibo Santander.")
    tax_id = _tax_id(beneficiary.tax_id, "tax_id")
    if not valid_numeric_registration(tax_id, cpf=len(beneficiary.tax_id) == 11):
        raise _InvalidField("tax_id", "Informe um CPF ou CNPJ válido para a Ordem de Pagamento/Recibo Santander.")
    withdrawal_branch = _digits(payment.withdrawal_branch, 5, "withdrawal_branch", exact=True)
    address = payment.address if payment.address is not None else PostalAddress("", "", "", "", "")
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço opcional da Ordem de Pagamento/Recibo Santander.")
    if address.number != "" and (
        not isinstance(address.number, str) or not address.number.isascii() or not address.number.isdigit()
    ):
        raise _InvalidField("address.number", "Informe somente dígitos no número do endereço do favorecido.")
    for value, field in (
        (payment.document_amount, "document_amount"), (payment.abatement, "abatement"),
        (payment.discount, "discount"), (payment.interest, "interest"), (payment.penalty, "penalty"),
    ):
        _conventional_b_amount(value, field)
    b_data = SantanderConventionalSegmentB(
        beneficiary.tax_id, address, payment.due_date, payment.document_amount, payment.abatement,
        payment.discount, payment.interest, payment.penalty,
    )
    receipt_message = " " * 40 if payment.receipt_message == "" else _text(
        payment.receipt_message, 40, "receipt_message",
    )
    cents = _cents(payment.amount)
    detail = _record(
        "03300013", f"{sequence:05d}", "A000", "000", "033",
        withdrawal_branch + " " + "0" * 12 + "  ",
        _text(beneficiary.name, 30, "beneficiary.name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, receipt_message, " " * 2, " " * 5, " " * 2, " " * 3, "0", " " * 10,
    )
    return detail, _conventional_segment_b(b_data, sequence + 1), cents


def _santander_cash_segments(payment: SantanderCashPayment, sequence: int) -> tuple[str, str, int]:
    """Forma 20: usa os dados bancários explícitos do convênio para autenticação."""
    if not isinstance(payment.payment, SantanderOrderPayment):
        raise _InvalidField("payment", "Informe os dados de pagamento Santander.")
    account = payment.destination_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("destination_account", "Informe os dados bancários declarados pelo convênio.")
    if account.branch_digit != " " or account.branch_account_digit not in (None, " "):
        raise _InvalidField("destination_account", "Os DVs de agência e combinado devem ficar em branco.")
    if account.account_type is not None or account.payment_account_number is not None:
        raise _InvalidField("destination_account", "Conta de pagamento e tipo de conta não fazem parte desta operação.")
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    branch = _digits(account.branch_number, 5, "branch_number")
    if bank == "000" or branch == "00000":
        raise _InvalidField("destination_account", "Informe banco e agência válidos para autenticação.")
    if branch != _digits(payment.payment.withdrawal_branch, 5, "withdrawal_branch", exact=True):
        raise _InvalidField("withdrawal_branch", "A agência do pagamento deve coincidir com a agência informada para autenticação.")
    number = _digits(account.account_number, 12, "account_number")
    digit = _check_digit(account.account_digit, "account_digit", allow_blank=True)
    chamber = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    a, b, cents = _santander_order_payment_segments(payment.payment, sequence)
    return a[:17] + chamber + bank + branch + " " + number + digit + " " + a[43:], b, cents


def _build_santander_order_payments(
    remittance: PaymentRemittance,
    payments: tuple[SantanderOrderPayment | SantanderCashPayment | SantanderScheduleInstruction, ...],
    generated: datetime, *, cash: bool = False,
) -> bytes:
    if len(payments) > 49999:
        raise _InvalidField("payments", "O lote comporta até 49999 Ordens de Pagamento/Recibo Santander.")
    company = _company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    details: list[str] = []
    total = 0
    seen_numbers: set[str] = set()
    for entry in payments:
        payment = entry.original_payment if isinstance(entry, SantanderScheduleInstruction) else entry
        reference = payment.payment.reference if cash and isinstance(payment, SantanderCashPayment) and isinstance(payment.payment, SantanderOrderPayment) else payment.reference if isinstance(payment, SantanderOrderPayment) else None
        try:
            a, b, cents = (_santander_cash_segments(payment, len(details) + 1) if cash
                           else _santander_order_payment_segments(payment, len(details) + 1))
            if isinstance(entry, SantanderScheduleInstruction):
                a = _schedule_account_line(entry, a, seen_numbers)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((a, b))
        total += cents
    batch = _record(
        "03300011C", "20", "20" if cash else "10", "031", " ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)


def _account_detail_count(
    payment: AccountPayment, segments_b: tuple[SantanderConventionalSegmentB, ...] | None,
    retentions: tuple[Cnab240Retention, ...],
) -> int:
    return (
        1 + (1 if segments_b is None else len(segments_b))
        + _uses_payment_account_segment_c(payment) + len(retentions)
    )


def _preflight_account_details(
    prepared: tuple[
        tuple[object, tuple[SantanderConventionalSegmentB, ...] | None, tuple[Cnab240Retention, ...]], ...,
    ],
) -> None:
    """Conta A/B/C antes da formatação do lote Santander."""
    details = 0
    for payment, segments_b, retentions in prepared:
        if not isinstance(payment, AccountPayment):
            return
        details += _account_detail_count(payment, segments_b, retentions)
        if details > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
            error.reference = payment.reference
            raise error


def _preflight_nonaccount_details(prepared) -> None:
    details = 0
    for payment, segments_b, _retentions in prepared:
        if not isinstance(payment, (BoletoPayment, GpsPayment, DarfPayment)):
            return
        details += (2 if isinstance(payment, BoletoPayment) else 1) + len(segments_b or ())
        if details > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
            error.reference = _payment_reference(payment)
            raise error


def _pix_banking_data_b_fields(payment: PixTransferPayment, beneficiary: Beneficiary) -> str:
    if payment.pix_txid not in (None, ""):
        raise _InvalidField("pix_txid", "Deixe o TXID em branco no Pix por dados bancários Santander.")
    message = " " * 60 if payment.message == "" else _identifier(payment.message, 60, "message")
    account_type = {"02": "02", "03": "03"}.get(beneficiary.bank_account.account_type, "  ")
    return "B05 " + _pix_registration(beneficiary.tax_id) + " " * 35 + message + account_type + " " * 97


def _pix_banking_data_route(payment: PixTransferPayment, destination: str) -> tuple[str, str]:
    if payment.ispb is None:
        if destination == "000":
            raise _InvalidField("bank_code", "Informe o banco favorecido ou o ISPB no Pix por dados bancários.")
        return "009", "0" * 8
    if destination != "000":
        raise _InvalidField("bank_code", "Informe 000 quando o Pix por dados bancários usar ISPB.")
    return "009", _digits(payment.ispb, 8, "ispb", exact=True)


def _segments(
    payment: AccountPayment | PixTransferPayment,
    sequence: int,
    conventional_segments_b: tuple[SantanderConventionalSegmentB, ...] | None = None,
    retentions: tuple[Cnab240Retention, ...] = (),
    *, static_qr: bool = False, special_ted: bool = False,
) -> tuple[tuple[str, ...], int, str, str]:
    beneficiary = payment.beneficiary
    pix = isinstance(payment, PixTransferPayment)
    if pix and isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("bank_account", "Informe a conta de crédito e o banco do favorecido no segmento A Santander.")
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    beneficiary_account = beneficiary.bank_account
    if not isinstance(beneficiary_account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    pix_banking_data = pix and payment.pix_key is None
    if pix:
        if not static_qr and not pix_banking_data and beneficiary_account.account_type == "02":
            raise _InvalidField("account_type", "Pix por chave não representa conta de pagamento nesta rota.")
        _validate_pix_payment_account_representation(beneficiary_account)
    if static_qr:
        if not pix or pix_banking_data:
            raise _InvalidField("pix_key", "Informe a chave do QR estático Santander.")
        txid = payment.pix_txid
        if txid not in (None, "") and (not isinstance(txid, str) or not txid.isascii()
                                          or not txid.isdigit() or len(txid) > 25):
            raise _InvalidField("pix_txid", "Informe até 25 dígitos para o TXID do QR estático Santander.")
    if pix_banking_data:
        _validate_pix_banking_account(beneficiary_account)
    payment_account = _uses_payment_account_segment_c(payment, static_qr=static_qr)
    if payment_account:
        account = "00000 " + "0" * 12 + "  "
        payment_account_number = _digits(
            beneficiary_account.payment_account_number, 20, "payment_account_number", exact=True,
        )
        if static_qr and not payment_account_number.strip("0"):
            raise _InvalidField("payment_account_number", "Informe um número de conta de pagamento identificável.")
    elif special_ted and all(value in (None, "", " ") for value in (
        beneficiary_account.branch_number, beneficiary_account.branch_digit, beneficiary_account.account_number,
        beneficiary_account.account_digit, beneficiary_account.branch_account_digit,
    )):
        if beneficiary_account.payment_account_number is not None:
            raise _InvalidField("payment_account_number", "A TED especial não aceita conta de pagamento nesta rota.")
        account, payment_account_number = "00000 " + "0" * 12 + "  ", None
    else:
        if not pix and beneficiary_account.payment_account_number is not None:
            raise _InvalidField("payment_account_number", "Informe conta de pagamento somente com account_type 02.")
        account = _account_fields(beneficiary_account, beneficiary=True, pix=pix)
        payment_account_number = None
    destination = _digits(beneficiary_account.bank_code, 3, "bank_code", exact=True)
    complementary_purpose = "  "
    if pix:
        form, doc, ted = "45", "  ", "     "
        if pix_banking_data:
            chamber, ispb = _pix_banking_data_route(payment, destination)
        else:
            if destination == "000":
                raise _InvalidField("bank_code", "Informe o banco do favorecido.")
            chamber, ispb = "009", "0" * 8
        if beneficiary_account.account_type == "03":
            complementary_purpose = "PP"
        fields = (_pix_banking_data_b_fields(payment, beneficiary) if pix_banking_data else _transfer_b_fields(
            payment, _pix_registration(beneficiary.tax_id), static_keys=_TRANSFER_KEYS,
            reserved_width=35, message_width=60, key_width=99, allow_txid=static_qr,
        ))
        b_records = (_record("03300013", f"{sequence + 1:05d}", fields, " " * 6, ispb),)
    else:
        ted_ispb = not special_ted and payment.transfer_method == "TED" and payment.clearing_house_code == "888"
        if ted_ispb:
            if destination != "000":
                raise _InvalidField("bank_code", "Informe 000 para TED por ISPB sem código COMPE.")
            ispb = _digits(payment.ispb, 8, "ispb", exact=True)
            if ispb == "00000000":
                raise _InvalidField("ispb", "Informe o ISPB da instituição de destino.")
            if payment_account:
                _validate_pix_payment_account_representation(beneficiary_account)
                if not payment_account_number.strip("0"):
                    raise _InvalidField("payment_account_number", "Informe uma conta de pagamento identificável.")
            elif not account[:5].strip("0") or not account[6:18].strip("0"):
                raise _InvalidField("bank_account", "Informe agência e conta identificáveis do favorecido.")
        elif not special_ted and payment.ispb is not None:
            if beneficiary_account.account_type == "03":
                raise _InvalidField("account_type", "Poupança externa com ISPB exige TED na câmara 888.")
            raise _InvalidField("ispb", "Informe ISPB somente para TED na câmara 888.")
        if not special_ted and payment.transfer_method == "TED" and destination == "000" and not ted_ispb:
            raise _InvalidField("bank_code", "Informe o COMPE do banco ou use TED por ISPB na câmara 888.")
        if payment_account:
            if payment.transfer_method != "TED":
                raise _InvalidField("transfer_method", "Conta de pagamento Santander aceita somente TED.")
            if payment.clearing_house_code not in ("018", "888"):
                raise _InvalidField("clearing_house_code", "Informe a câmara 018 ou 888 para TED em conta de pagamento.")
            if destination == "033":
                raise _InvalidField("bank_code", "A conta de pagamento TED deve usar banco favorecido externo.")
        if beneficiary_account.account_type == "03" and destination == "033":
            if payment.transfer_method is not None or payment.transfer_code is not None or payment.ispb is not None:
                raise _InvalidField("account_type", "Crédito em poupança interna não aceita TED, DOC ou ISPB.")
            if payment.clearing_house_code != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno em poupança.")
            form, doc, ted, chamber = "05", "  ", "     ", "000"
        else:
            if beneficiary_account.account_type == "03":
                if payment.transfer_method != "TED" or special_ted:
                    raise _InvalidField("account_type", "Poupança externa exige TED convencional.")
                if destination == "000" and not ted_ispb:
                    raise _InvalidField("bank_code", "Informe o código COMPE ou use TED por ISPB.")
                complementary_purpose = "PP"
            chambers = ("018", "810", "888") if special_ted else ("018", "888")
            form, doc, ted = _transfer(payment, destination, "033", ted_chambers=chambers)
            chamber = payment.clearing_house_code
            if form == "01" and chamber != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
        if (conventional_segments_b is not None and form not in ("01", "05")
                and any(segment.credit_history_code is not None for segment in conventional_segments_b)):
            raise _InvalidField("credit_history_code", "O código histórico exige crédito em conta ou poupança.")
        b_records = (
            (_neutral_conventional_segment_b(beneficiary, sequence + 1),)
            if conventional_segments_b is None
            else _conventional_segment_b_records(conventional_segments_b, sequence)
        )
        if complementary_purpose == "PP" and (
            not b_records or any(b[17:32] != _registration_alphanumeric(beneficiary.tax_id) for b in b_records)
        ):
            raise _InvalidField("segments_b", "A TED para poupança exige B com a inscrição do favorecido.")
        if ted_ispb:
            if not b_records or any(b[17:32] != _registration_alphanumeric(beneficiary.tax_id) for b in b_records):
                raise _InvalidField("segments_b", "A TED por ISPB exige B com a inscrição do favorecido.")
            b_records = tuple(b[:232] + ispb for b in b_records)
    cents = _cents(payment.amount)
    detail = _record(
        "03300013", f"{sequence:05d}", "A000", chamber, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 40, doc, ted, complementary_purpose, " " * 3, "0", " " * 10,
    )
    records = (detail, *b_records)
    if payment_account:
        records += (_record("03300013", f"{sequence + len(records):05d}", "C", " " * 3, "0" * 110,
                            payment_account_number, " " * 93),)
    records += tuple(
        _segment_c("033", 1, sequence + len(records) + offset, retention)
        for offset, retention in enumerate(retentions)
    )
    return records, cents, form, "20" if pix else "23" if payment_account else "20"


def _judicial_ted_records(entry: SantanderJudicialTedPayment, records: tuple[str, ...], form: str) -> tuple[str, ...]:
    """Aplica os campos G016 e G029 ao A/B da TED judicial."""
    payment = entry.payment
    if (payment.transfer_method != "TED" or payment.clearing_house_code not in ("018", "810", "888")
            or payment.transfer_code != "00012" or form != "03"):
        raise _InvalidField("payment", "A TED judicial exige TED nas câmaras 018, 810 ou 888 e finalidade 00012.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "A TED judicial não aceita complemento B exclusivo do BB.")
    account = payment.beneficiary.bank_account
    if account.account_type not in (None, "01") or account.payment_account_number is not None:
        raise _InvalidField("account_type", "A TED judicial exige conta convencional neste perfil.")
    if payment.clearing_house_code == "888":
        if account.bank_code != "000":
            raise _InvalidField("bank_code", "Informe 000 para destino judicial sem código COMPE.")
        ispb = _digits(payment.ispb, 8, "ispb", exact=True)
        if ispb == "00000000":
            raise _InvalidField("ispb", "Informe o ISPB da instituição de destino.")
    else:
        if account.bank_code == "000":
            raise _InvalidField("bank_code", "Informe o código COMPE do banco de destino.")
        if payment.ispb is not None:
            raise _InvalidField("ispb", "Informe ISPB somente na câmara 888.")
        ispb = " " * 8
    process = _digits(entry.process_number, 18, "process_number", exact=True)
    _tax_id_alphanumeric(entry.defendant_tax_id, "defendant_tax_id")
    defendant = entry.defendant_tax_id.ljust(14)
    if len(records) != 2 or records[1][13] != "B":
        raise _InvalidField("payment", "A TED judicial exige exatamente um complemento B convencional.")
    a, b = records
    a = a[:177] + "JUD" + process + defendant + "0" * 5 + a[217:]
    b = b[:231] + "J" + ispb
    return a, b


def _validate_financial_institution_ted(entry: SantanderFinancialInstitutionTedPayment) -> None:
    payment = entry.payment
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payment", "Informe uma TED para instituição financeira.")
    if payment.transfer_method != "TED" or payment.clearing_house_code != "810":
        raise _InvalidField("clearing_house_code", "Para TED a instituição financeira, informe TED e câmara 810.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A rota 888 com ISPB para beneficiário IF requer confirmação bancária.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "Informe o B convencional Santander.")
    if not isinstance(payment.beneficiary, Beneficiary) or not isinstance(payment.beneficiary.bank_account, BankAccount):
        raise _InvalidField("beneficiary", "Informe o beneficiário e o banco de destino.")
    account = payment.beneficiary.bank_account
    if account.bank_code in ("000", "033"):
        raise _InvalidField("bank_code", "Informe o COMPE de uma instituição de destino externa.")
    if account.account_type not in (None, "01") or account.payment_account_number is not None:
        raise _InvalidField("account_type", "Informe conta corrente ou omita os dados de agência e conta.")
    supplied = any(value not in (None, "", " ") for value in (
        account.branch_number, account.branch_digit, account.account_number, account.account_digit,
        account.branch_account_digit,
    ))
    if supplied:
        branch = _digits(account.branch_number, 5, "branch_number")
        number = _digits(account.account_number, 12, "account_number")
        if not branch.strip("0") or not number.strip("0"):
            raise _InvalidField("bank_account", "Informe agência e conta não zeradas ou omita ambas.")


def _financial_institution_ted_records(records: tuple[str, ...]) -> tuple[str, ...]:
    if len(records) != 2 or records[1][13] != "B":
        raise _InvalidField("payment", "A TED para instituição financeira exige um segmento B.")
    a, b = records
    return a, b[:231] + "S" + b[232:]


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], int, str]:
    _reject_unsupported_dda(payment, "Santander")
    if payment.our_number != "":
        raise _InvalidField("our_number", "O documento do banco deve ficar em branco na remessa Santander.")
    if payment.pix_txid not in (None, ""):
        raise _InvalidField("pix_txid", "Deixe o TXID em branco na remessa Santander.")
    dynamic_qr = False
    if payment.pix_key is None:
        barcode = _digits(payment.barcode, 44, "barcode", exact=True)
        if barcode[3] != "9":
            raise _InvalidField("barcode", "Informe o código de barras do boleto em reais.")
        form = "30" if barcode.startswith("033") else "31"
        complement = _conventional_complement(payment.sacador_avalista, tax_id_formatter=_tax_id_alphanumeric)
        amounts, paid = _j_amounts(payment)
    else:
        if payment.barcode != "":
            raise _InvalidField("barcode", "Deixe o campo de código de barras vazio para QR Code.")
        if payment.sacador_avalista is not None:
            raise _InvalidField("sacador_avalista", "O J52 Pix reserva esta posição para a chave ou URL.")
        dynamic_qr = _pix_address_kind(payment.pix_key, allow_https=False) == "dynamic"
        complement = _identifier(payment.pix_key, 79, "pix_key") + " " * 30
        amounts, paid = _j_amounts(payment, qr=True, allow_zero_payment=dynamic_qr)
        form, barcode = "47", " " * 44
    detail = _record(
        "03300013", f"{sequence:05d}", "J000", barcode, _text(payment.beneficiary_name, 30, "beneficiary_name"),
        amounts, _identifier(payment.payer_reference, 20, "payer_reference"), " " * 38,
    )
    payer = payment.payer
    if isinstance(payer, IdentifiedParty) and payer.tax_id in ("0" * 11, "0" * 14):
        raise _InvalidField("payer.tax_id", "Informe o CPF ou CNPJ do pagador.")
    receiver = payment.beneficiary
    beneficiary_field = None
    if isinstance(receiver, IdentifiedParty) and receiver.tax_id in ("", "0", "0" * 11, "0" * 14, "0" * 15):
        if not dynamic_qr:
            raise _InvalidField("beneficiary.tax_id", "Informe o CPF ou CNPJ do recebedor.")
        beneficiary_field = "0" * 16 + _text(receiver.name, 40, "beneficiary.name")
    j52_options = {"tax_id_formatter": _tax_id_alphanumeric} if payment.pix_key is None else {}
    j52 = _j52_segments(payment, sequence + 1, "033", (complement,), beneficiary_field=beneficiary_field,
                        **j52_options)
    return [detail, *j52], paid, form


def _tax_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _santander_federal_profile(value: str | None) -> bool:
    if value is None:
        return False
    if value != "santander_010":
        raise _InvalidField("federal_tax_profile", "Informe o perfil federal Santander 010 reconhecido.")
    return True


def _santander_alphanumeric_profile(value: str | None, *, manual_010: bool, darj: bool) -> bool:
    enabled = _resolve_acbr_federal_tax_compatibility(value)
    if isinstance(enabled, Diagnostic):
        raise _InvalidField("tax_profile", enabled.message)
    if enabled and (manual_010 or darj):
        raise _InvalidField("tax_profile", "O CNPJ alfanumérico exige o perfil federal 030 de compatibilidade ACBr.")
    return enabled


def _santander_gps_contributor(payment: GpsPayment, *, allow_alphanumeric_cnpj: bool = False) -> None:
    if payment.contributor_type == "CNPJ":
        if (allow_alphanumeric_cnpj and isinstance(payment.contributor_id, str)
                and any(char.isalpha() for char in payment.contributor_id)):
            _tax_id_alphanumeric(payment.contributor_id, "contributor_id")
            return
        document, cpf = _digits(payment.contributor_id, 14, "contributor_id", exact=True), False
    elif payment.contributor_type == "CPF":
        document, cpf = _digits(payment.contributor_id, 11, "contributor_id", exact=True), True
    else:
        raise _InvalidField("contributor_type", "A GPS Santander aceita somente CPF ou CNPJ.")
    if not valid_numeric_registration(document.zfill(14), cpf=cpf):
        raise _InvalidField("contributor_id", "Informe um CPF ou CNPJ válido para a GPS Santander.")


def _federal_tax(payment: GpsPayment | DarfPayment | DarfSimplesPayment, sequence: int,
                 *, manual_010: bool = False, contributor: DarfContributorPayment | None = None,
                 allow_alphanumeric_cnpj: bool = False) -> tuple[str, int, str]:
    reference = _tax_identifier(payment.payer_reference, "payer_reference")
    our_number = _tax_identifier(payment.our_number, "our_number")
    if isinstance(payment, GpsPayment):
        if not manual_010 or payment.contributor_type in ("CPF", "CNPJ"):
            _santander_gps_contributor(payment, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
        revenue = (_digits(payment.revenue_code, 6, "revenue_code") if manual_010
                   else _digits(payment.revenue_code, 4, "revenue_code", exact=True).ljust(6))
        form = "17"
    elif isinstance(payment, DarfPayment):
        revenue = (_digits(payment.revenue_code, 6, "revenue_code") if manual_010
                   else _digits(payment.revenue_code, 4, "revenue_code", exact=True).ljust(6))
        form = "16"
    else:
        if payment.due_date is not None:
            raise _InvalidField("due_date", "O DARF Simples N3 não possui campo de vencimento.")
        revenue, form = "6106  ", "18"
    override = _darf_contributor(contributor)[1] if contributor is not None else None
    detail, cents = _federal_tax_segment(payment, sequence, "033", revenue, reference, our_number, " " * 10,
                                         darf_contributor_override=override,
                                         allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    if manual_010:
        # A tabela N003 Santander inverte CPF/CNPJ em relação ao perfil ACBr.
        kind = detail[116:118]
        if kind in ("01", "02"):
            detail = detail[:116] + ("02" if kind == "01" else "01") + detail[118:]
    return detail, cents, form


def _gare_sp_segment(payment: GareSpPayment, sequence: int, form: str) -> tuple[str, int]:
    """Serializa o N4 genérico herdado pelo escritor Santander do ACBr."""
    if payment.receipt_messages != ():
        raise _InvalidField("receipt_messages", "A GARE-SP Santander não possui mensagens de comprovante contratadas.")
    return generic_gare_sp_segment(
        payment, sequence, "033", form,
        _tax_identifier(payment.payer_reference, "payer_reference"), _tax_identifier(payment.our_number, "our_number"),
    )


def _fgts_segments(payment: FGTSPayment, sequence: int) -> tuple[tuple[str, str], int]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code")
    if revenue not in _SANTANDER_FGTS_REVENUE_CODES:
        raise _InvalidField("revenue_code", "Informe a receita 0418 ou 0604 para o FGTS Santander.")
    if payment.our_number != "":
        raise _InvalidField("our_number", "O documento do banco deve ficar em branco na remessa Santander.")
    barcode = _fgts_collection_barcode(payment, "0181")
    concession = ConcessionPayment(
        barcode, payment.concessionaire_name, payment.due_date, payment.payment_date,
        payment.payment_amount, payment.payer_reference, payment.our_number,
    )
    detail, cents = _concession_segment(concession, sequence, "033")
    return (
        detail,
        _fgts_w1_segment(payment, sequence + 1, "033", serialized_revenue="000000", cnpj_kind="02"),
    ), cents


def _schedule_account(instruction: SantanderScheduleInstruction, a: str, bs: tuple[str, ...], form: str, seen: set[str]) -> str:
    payment = instruction.original_payment
    if isinstance(payment, SantanderConventionalSegmentBPayment):
        payment = payment.payment
    account_type = payment.beneficiary.bank_account.account_type
    b = bs[0] if bs else None
    destination = _destination(a, form, b) if b is not None or form == "05" else form in ("01", "03")
    if form == "03" and payment.clearing_house_code == "888" and account_type in (None, "01", "03"):
        # Verifica os dados convencionais com a mesma regra da TED 018; o banco 000
        # e o ISPB são validados em _segments e preservados no A/B original.
        destination = b is not None and _destination(a[:17] + "018001" + a[23:], form, b)
    if form == "03" and account_type == "02":
        account = payment.beneficiary.bank_account
        _validate_pix_payment_account_representation(account)
        destination = (
            bool(bs) and bool(a[43:73].strip()) and bool(account.payment_account_number.strip("0"))
            and all(b[17:32] == _registration_alphanumeric(payment.beneficiary.tax_id) for b in bs)
        )
    valid_account_type = account_type in (None, "01") or (account_type == "03" and (
        form == "05" or (form == "03" and a[224:226] == "PP")
    ))
    valid_account_type = valid_account_type or (account_type == "02" and form == "03")
    if (not valid_account_type or not destination
            or (form == "03" and (payment.transfer_method != "TED" or a[219:224] not in _SCHEDULE_TED_PURPOSES))):
        raise _InvalidField("original_payment", "Informe crédito em conta corrente ou poupança, ou TED ordinária compatível.")
    return _schedule_account_line(instruction, a, seen)


def _schedule_account_line(instruction: SantanderScheduleInstruction, a: str, seen: set[str]) -> str:
    if instruction.action not in ("block", "unblock", "cancel"):
        raise _InvalidField("action", "Informe block, unblock ou cancel para o agendamento Santander.")
    number = _unique_schedule_number(instruction.our_number, seen, "Santander")
    movement = {"block": "510", "unblock": "511", "cancel": "999"}[instruction.action]
    return a[:14] + movement + a[17:134] + number + a[154:]


def _schedule_boleto(instruction: SantanderScheduleInstruction, j: str, seen: set[str]) -> str:
    if instruction.action not in ("block", "unblock", "cancel"):
        raise _InvalidField("action", "Informe block, unblock ou cancel para o boleto Santander.")
    number = _unique_schedule_number(instruction.our_number, seen, "Santander")
    movement = {"block": "510", "unblock": "511", "cancel": "999"}[instruction.action]
    return j[:14] + movement + j[17:202] + number + j[222:]


def _schedule_concession(instruction: SantanderScheduleInstruction, o: str, seen: set[str]) -> str:
    if instruction.action not in ("block", "unblock", "cancel"):
        raise _InvalidField("action", "Informe block, unblock ou cancel para a arrecadação Santander.")
    number = _unique_schedule_number(instruction.our_number, seen, "Santander")
    movement = {"block": "510", "unblock": "511", "cancel": "999"}[instruction.action]
    return o[:14] + movement + o[17:142] + number + o[162:]


def _schedule_tax(instruction: SantanderTaxScheduleInstruction, n: str, seen: set[str]) -> str:
    if instruction.action not in ("block", "unblock", "cancel"):
        raise _InvalidField("action", "Informe block, unblock ou cancel para a guia Santander.")
    number = _unique_schedule_number(instruction.our_number, seen, "Santander")
    original_number = n[37:57]
    if original_number.strip(" ") and original_number != number:
        raise _InvalidField("our_number", "O Nosso Número da guia original diverge do informado na instrução.")
    movement = {"block": "510", "unblock": "511", "cancel": "999"}[instruction.action]
    return n[:14] + movement + n[17:37] + number + n[57:]


def _unique_vehicle_tax_key(key: tuple[str, ...], seen: set[tuple[str, ...]], guide: str) -> None:
    if key in seen:
        raise _InvalidField("payments", f"O lote contém mais de uma guia {guide} para o mesmo RENAVAM.")
    seen.add(key)


def _build_payroll(remittance: PaymentRemittance | None, *, credit_history_codes: Mapping[str, str] | None = None,
                   maintenance: bool = False, company_address: PostalAddress | None = None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O processamento em teste depende do convênio Santander.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    for entry in payments:
        if isinstance(entry, SantanderScheduleInstruction):
            try:
                _validate_maintenance_profiles(entry)
            except _InvalidField as error:
                error.reference = _payment_reference(entry.original_payment)
                raise
    if len(payments) > 49999:
        raise _InvalidField("payments", "O lote comporta até 49999 empregados na folha Santander.")
    if credit_history_codes is not None and not isinstance(credit_history_codes, Mapping):
        raise _InvalidField("credit_history_codes", "Informe um mapa de referência para código de histórico.")
    codes = {}
    for reference, code in (credit_history_codes or {}).items():
        key = _identifier(reference, 20, "credit_history_codes")
        if key in codes:
            raise _InvalidField("credit_history_codes", "Há referências equivalentes no mapa de históricos.")
        codes[key] = _digits(code, 5, "credit_history_codes")
    used_codes = set()
    company = _payroll_company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06000000", " " * 69,
    )
    details: list[str] = []
    total = 0
    batch_form = None
    seen_numbers: set[str] = set()
    for entry in payments:
        payment = entry.original_payment if maintenance and isinstance(entry, SantanderScheduleInstruction) else entry
        reference = _payment_reference(payment.payment) if isinstance(payment, SantanderConventionalSegmentBPayment) else _payment_reference(payment)
        try:
            if maintenance and (not isinstance(entry, SantanderScheduleInstruction) or not isinstance(payment, AccountPayment)):
                raise _InvalidField("payments", "Informe instruções de manutenção de folha com pagamento em conta.")
            if isinstance(payment, SantanderConventionalSegmentBPayment):
                raise _InvalidField("payments", "A folha Santander gera o segmento B obrigatório automaticamente.")
            key = _identifier(payment.reference, 20, "reference") if codes and isinstance(payment, AccountPayment) else None
            if key in codes and key in used_codes:
                raise _InvalidField("reference", "A referência com histórico é repetida na folha.")
            if key in codes:
                used_codes.add(key)
            segment_a, segment_b, form, cents = _payroll_account_segments(
                payment, len(details) + 1, credit_history_code=codes.get(key, "00000"))
            if maintenance:
                if entry.action not in ("block", "unblock", "cancel"):
                    raise _InvalidField("action", "Informe block, unblock ou cancel para a folha Santander.")
                number = _unique_schedule_number(entry.our_number, seen_numbers, "Santander")
                movement = {"block": "510", "unblock": "511", "cancel": "999"}[entry.action]
                segment_a = segment_a[:14] + movement + segment_a[17:134] + number + segment_a[154:]
            if batch_form is not None and batch_form != form:
                raise _InvalidField("account_type", "Separe conta corrente e poupança em lotes de folha distintos.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((segment_a, segment_b))
        total += cents
        batch_form = form
    if used_codes != codes.keys():
        raise _InvalidField("credit_history_codes", "Há referência de histórico ausente da folha.")
    batch = _record(
        "03300011C", "30", batch_form, "031", " ", company,
        " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    content = _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)
    return _single_batch_header_options(content, None, company_address)


def _build_payroll_batches(
    remittances: tuple[PaymentRemittance, ...], *,
    credit_history_codes: tuple[Mapping[str, str] | None, ...] | None = None,
    company_addresses: tuple[PostalAddress | None, ...] | None = None,
    maintenance: bool = False,
) -> bytes:
    """Valida cada lote de folha antes de reunir seus registros em um arquivo."""
    remittances = _require_batch_remittances(remittances)
    if credit_history_codes is not None and (
        not isinstance(credit_history_codes, tuple) or len(credit_history_codes) != len(remittances)
    ):
        raise _InvalidField("credit_history_codes", "Informe um mapa ou None para cada lote de folha.")
    histories = credit_history_codes if credit_history_codes is not None else (None,) * len(remittances)
    if company_addresses is not None and (
        not isinstance(company_addresses, tuple) or len(company_addresses) != len(remittances)
    ):
        raise _InvalidField("company_addresses", "Informe um endereço ou None para cada lote de folha.")
    addresses = company_addresses if company_addresses is not None else (None,) * len(remittances)
    files = [
        _build_payroll(remittance, credit_history_codes=history, maintenance=maintenance,
                       company_address=address).decode("ascii").splitlines()
        for remittance, history, address in zip(remittances, histories, addresses)
    ]
    header = files[0][0]
    if any(rows[0] != header for rows in files[1:]):
        raise _InvalidField("remittances", "As remessas de folha devem usar o mesmo header de arquivo.")
    if maintenance:
        seen_numbers: set[str] = set()
        for remittance in remittances:
            for instruction in remittance.payments:
                _unique_schedule_number(instruction.our_number, seen_numbers, "Santander")
    return _assemble_batches("033", header, [rows[1:-1] for rows in files], " " * 211)


def _build_santander_oct(remittance: PaymentRemittance, payments: tuple[SantanderOctPayment | SantanderScheduleInstruction, ...], generated: datetime) -> bytes:
    if len(payments) > 99999:
        raise _InvalidField("payments", "O lote OCT comporta até 99999 pagamentos.")
    company = _company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    details = []
    total = 0
    first = payments[0].original_payment if isinstance(payments[0], SantanderScheduleInstruction) else payments[0]
    service = first.service
    if service not in ("10", "20", "22", "50", "60", "70", "75", "80", "90", "98"):
        raise _InvalidField("service", "Informe um tipo de serviço de pagamento Santander válido.")
    seen_numbers: set[str] = set()
    for entry in payments:
        payment = entry.original_payment if isinstance(entry, SantanderScheduleInstruction) else entry
        try:
            if payment.service != service:
                raise _InvalidField("service", "Separe tipos de serviço OCT em lotes distintos.")
            code = "0" * 15 if payment.oct_code == "" else _digits(payment.oct_code, 15, "oct_code")
            agreement = _digits(payment.collection_agreement, 9, "collection_agreement")
            if not agreement.strip("0"):
                raise _InvalidField("collection_agreement", "Informe o convênio de cobrança PSK.")
            sender = _text(payment.sender_description, 40, "sender_description")
            purpose = " " * 40 if payment.purpose_description == "" else _text(payment.purpose_description, 40, "purpose_description")
            reference = " " * 20 if payment.reference == "" else _identifier(payment.reference, 20, "reference")
            cents = _cents(payment.amount)
            detail = _record("03300013", f"{len(details)+1:05d}", "I000", code, sender, purpose,
                             f"{cents:015d}", _date_field(payment.payment_date, "payment_date"),
                             reference, " " * 20, agreement, " " * 56)
            if isinstance(entry, SantanderScheduleInstruction):
                number = _unique_schedule_number(entry.our_number, seen_numbers, "Santander")
                movement = {"block": "510", "unblock": "511"}[entry.action]
                detail = detail[:14] + movement + detail[17:155] + number + detail[175:]
            details.append(detail)
            total += cents
        except _InvalidField as error:
            error.reference = payment.reference
            raise
    batch_company = company[:40] + " " + company[41:]
    batch = _record("03300011C", service, "35", "030", " ", batch_company,
                    " " * 70, "00000", " " * 35, "0" * 8, " " * 20)
    return _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)


def _build(remittance: PaymentRemittance | None, *, manual_010: bool = False,
           allow_alphanumeric_cnpj: bool = False) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O processamento em teste depende do convênio Santander.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    for entry in payments:
        if isinstance(entry, SantanderScheduleInstruction):
            try:
                _validate_maintenance_profiles(entry)
            except _InvalidField as error:
                error.reference = _payment_reference(entry.original_payment)
                raise
    def is_oct_entry(entry: object) -> bool:
        return isinstance(entry, SantanderOctPayment) or (
            isinstance(entry, SantanderScheduleInstruction) and isinstance(entry.original_payment, SantanderOctPayment)
        )
    if any(is_oct_entry(payment) for payment in payments):
        maintenance = isinstance(payments[0], SantanderScheduleInstruction)
        if (manual_010 or not all(is_oct_entry(payment) and isinstance(payment, SantanderScheduleInstruction) == maintenance
                                  for payment in payments)):
            raise _InvalidField("payments", "Separe inclusões e manutenção OCT em lotes exclusivos, sem perfil federal 010.")
        return _build_santander_oct(remittance, payments, generated)
    def is_cash_entry(entry: object) -> bool:
        return isinstance(entry, SantanderCashPayment) or (
            isinstance(entry, SantanderScheduleInstruction) and isinstance(entry.original_payment, SantanderCashPayment)
        )

    cash_entry = next((entry for entry in payments if is_cash_entry(entry)), None)
    if cash_entry is not None:
        if manual_010:
            raise _InvalidField("payments", "Pagamento para autenticação não usa perfil tributário 010.")
        maintenance = isinstance(payments[0], SantanderScheduleInstruction)
        if not all(is_cash_entry(entry) and isinstance(entry, SantanderScheduleInstruction) == maintenance for entry in payments):
            raise _InvalidField("payments", "Separe inclusões e instruções de pagamento para autenticação em lotes próprios.")
        return _build_santander_order_payments(remittance, payments, generated, cash=True)
    def is_order_entry(entry: object) -> bool:
        return isinstance(entry, SantanderOrderPayment) or (
            isinstance(entry, SantanderScheduleInstruction) and isinstance(entry.original_payment, SantanderOrderPayment)
        )

    order_entry = next((payment for payment in payments if is_order_entry(payment)), None)
    if order_entry is not None:
        if manual_010:
            raise _InvalidField("payments", "O perfil Santander 010 federal exige lote de GPS ou DARF convencional.")
        maintenance = isinstance(payments[0], SantanderScheduleInstruction)
        if not all(is_order_entry(entry) and isinstance(entry, SantanderScheduleInstruction) == maintenance for entry in payments):
            invalid = (next(entry for entry in payments if not is_order_entry(entry)
                            or isinstance(entry, SantanderScheduleInstruction) != maintenance)
                       if is_order_entry(payments[0]) else order_entry)
            invalid_payment = invalid.original_payment if isinstance(invalid, SantanderScheduleInstruction) else invalid
            error = _InvalidField("payments", "Separe inclusões e instruções de OP/Recibo Santander em lotes próprios.")
            error.reference = _payment_reference(invalid_payment)
            raise error
        return _build_santander_order_payments(remittance, payments, generated)
    maintenance = isinstance(payments[0], (SantanderScheduleInstruction, SantanderTaxScheduleInstruction))
    instruction_type = type(payments[0]) if maintenance else None
    if maintenance:
        prepared = tuple(
            _unpack_santander_payment(entry.original_payment)
            if isinstance(entry, (SantanderScheduleInstruction, SantanderTaxScheduleInstruction))
            else _unpack_santander_payment(entry)
            for entry in payments
        )
    else:
        prepared = tuple(_unpack_santander_payment(entry) for entry in payments)
    contributors = []
    normalized = []
    for payment, segments_b, retentions in prepared:
        contributor = payment if type(payment) is DarfContributorPayment else None
        if contributor is not None:
            try:
                payment, _ = _darf_contributor(contributor)
            except _InvalidField as error:
                error.reference = _payment_reference(contributor)
                raise
        contributors.append(contributor)
        normalized.append((payment, segments_b, retentions))
    prepared = tuple(normalized)
    if manual_010 and (maintenance or not all(isinstance(payment, (GpsPayment, DarfPayment))
                                               for payment, _segments_b, _retentions in prepared)):
        raise _InvalidField("payments", "O perfil Santander 010 federal exige lote de GPS ou DARF convencional.")
    first = prepared[0][0]
    concession_batch = isinstance(first, ConcessionPayment)
    fgts_batch = isinstance(first, FGTSPayment)
    federal_tax_batch = isinstance(first, (GpsPayment, DarfPayment, DarfSimplesPayment))
    gare_sp_batch = isinstance(first, GareSpPayment)
    pix_batch = isinstance(first, PixTransferPayment)
    all_pix_payments = pix_batch and all(isinstance(payment, PixTransferPayment) for payment, _, _ in prepared)
    all_pix_payment_accounts = all_pix_payments and all(
        _uses_payment_account_segment_c(payment, static_qr=_static_qr_entry(entry))
        for entry, (payment, _, _) in zip(payments, prepared)
    )
    payment_account_batch = _uses_payment_account_segment_c(first, static_qr=_static_qr_entry(payments[0]))
    ipva_batch = isinstance(first, IpvaPayment)
    dpvat_batch = isinstance(first, (DpvatPayment, SantanderDpvatPayment))
    licensing_batch = isinstance(first, (LicensingPayment, SantanderLicensingPayment))
    vehicle_tax_batch = ipva_batch or dpvat_batch or licensing_batch
    tax_batch = federal_tax_batch or gare_sp_batch or vehicle_tax_batch
    account_batch = isinstance(first, AccountPayment)
    if account_batch:
        legacy_account_batch = all(
            isinstance(payment, AccountPayment) and segments_b is None and not retentions
            for payment, segments_b, retentions in prepared
        )
        if legacy_account_batch:
            limit = 33333 if payment_account_batch else 49999
            if len(payments) > limit:
                raise _InvalidField("payments", f"O lote comporta até {limit} pagamentos desta modalidade.")
        _preflight_account_details(prepared)
    else:
        limit = (33333 if payment_account_batch and (not pix_batch or all_pix_payment_accounts)
                 else 49999 if fgts_batch else 99999 if concession_batch or tax_batch else 49999)
        if len(payments) > limit:
            raise _InvalidField("payments", f"O lote comporta até {limit} pagamentos desta modalidade.")
    if all_pix_payments:
        physical_details = sum(3 if _uses_payment_account_segment_c(
            payment, static_qr=_static_qr_entry(entry)) else 2
            for entry, (payment, _, _) in zip(payments, prepared))
        if physical_details > 99999:
            raise _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
    if not maintenance and isinstance(first, (BoletoPayment, GpsPayment, DarfPayment)):
        _preflight_nonaccount_details(prepared)
    company = _company_fields(remittance.company, pix_transfer=isinstance(first, PixTransferPayment))
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    details = []
    total = 0
    batch_form = None
    batch_service = None
    seen_numbers = set()
    seen_vehicle_tax_keys: set[tuple[str, ...]] = set()
    for entry_index, entry in enumerate(payments):
        reference = None
        try:
            instruction = isinstance(entry, (SantanderScheduleInstruction, SantanderTaxScheduleInstruction))
            if instruction != maintenance or (instruction and type(entry) is not instruction_type):
                raise _InvalidField("payments", "Envie as instruções de manutenção separadas das inclusões.")
            payment, conventional_segments_b, retentions = prepared[entry_index]
            if isinstance(entry, SantanderScheduleInstruction) and isinstance(
                entry.original_payment, (SantanderJudicialTedPayment, SantanderFinancialInstitutionTedPayment),
            ):
                raise _InvalidField("original_payment", "A manutenção de TED judicial ou para instituição financeira ainda não possui leiaute confirmado.")
            if isinstance(entry, SantanderTaxScheduleInstruction) and conventional_segments_b is not None:
                raise _InvalidField("original_payment", "A manutenção tributária não aceita segmentos B adicionais.")
            if instruction and retentions:
                reference = _payment_reference(payment)
                error = _InvalidField("original_payment", "A manutenção Santander não aceita retenções no segmento C.")
                raise error
            pix_instruction = isinstance(entry, SantanderScheduleInstruction) and (
                isinstance(payment, PixTransferPayment) or (isinstance(payment, BoletoPayment) and payment.pix_key is not None)
            )
            if isinstance(entry, SantanderScheduleInstruction) and not isinstance(payment, (AccountPayment, PixTransferPayment, BoletoPayment, ConcessionPayment, FGTSPayment)):
                raise _InvalidField("original_payment", "Informe um pagamento em conta, uma TED, boleto ou arrecadação Santander.")
            if isinstance(entry, SantanderTaxScheduleInstruction):
                reference = _payment_reference(payment)
                if type(entry.acbr_compatibility) is not bool:
                    raise _InvalidField("acbr_compatibility", "Informe True ou False para compatibilidade ACBr.")
                historical_tax = isinstance(payment, (DarfSimplesPayment, GareSpPayment))
                if historical_tax and not entry.acbr_compatibility:
                    raise _InvalidField("original_payment", "A manutenção de DARF Simples ou GARE-SP exige compatibilidade ACBr explícita.")
                if entry.acbr_compatibility and not historical_tax:
                    raise _InvalidField("acbr_compatibility", "A opção aplica-se somente a DARF Simples ou GARE-SP.")
                if not isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, IpvaPayment, DpvatPayment, SantanderDpvatPayment, LicensingPayment, SantanderLicensingPayment)):
                    raise _InvalidField(
                        "original_payment", "Informe uma guia tributária Santander compatível.",
                    )
            if isinstance(payment, (AccountPayment, PixTransferPayment)):
                reference = payment.reference
                if isinstance(entry, SantanderFinancialInstitutionTedPayment):
                    _validate_financial_institution_ted(entry)
                payment_type = PixTransferPayment if isinstance(payment, PixTransferPayment) else AccountPayment
                if not isinstance(first, payment_type):
                    raise _InvalidField("payments", "Separe contas bancárias, boletos e arrecadação por lote.")
                physical_details = (
                    _account_detail_count(payment, conventional_segments_b, retentions)
                    if isinstance(payment, AccountPayment)
                    else 3 if _uses_payment_account_segment_c(
                        payment, static_qr=_static_qr_entry(entry)) else 2
                )
                if len(details) + physical_details > _MAX_ACCOUNT_DETAIL_RECORDS:
                    raise _InvalidField("payments", "O lote comporta até 99999 detalhes físicos.")
                records, cents, form, entry_service = _segments(
                    payment, len(details) + 1, conventional_segments_b, retentions,
                    static_qr=_static_qr_entry(entry),
                    special_ted=isinstance(entry, (SantanderJudicialTedPayment, SantanderFinancialInstitutionTedPayment)),
                )
                if isinstance(entry, SantanderJudicialTedPayment):
                    records = _judicial_ted_records(entry, records, form)
                elif isinstance(entry, SantanderFinancialInstitutionTedPayment):
                    records = _financial_institution_ted_records(records)
                if isinstance(payment, AccountPayment) and payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
                if isinstance(payment, AccountPayment) and batch_form is not None and form != batch_form:
                    raise _InvalidField("account_type", "Separe crédito em conta corrente e poupança em lotes distintos.")
                if batch_service is not None and entry_service != batch_service:
                    raise _InvalidField("payments", "Separe TED convencional e TED para conta de pagamento em lotes distintos.")
                if instruction:
                    a, *complements = records
                    bs = tuple(record for record in complements if record[13] == "B")
                    a = (_schedule_account_line(entry, a, seen_numbers) if pix_instruction
                         else _schedule_account(entry, a, bs, form, seen_numbers))
                    records = (a, *complements)
            elif isinstance(payment, BoletoPayment):
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", "Separe contas bancárias, boletos e arrecadação por lote.")
                if instruction and conventional_segments_b is not None:
                    raise _InvalidField("original_payment", "A manutenção não aceita segmento B adicional.")
                if conventional_segments_b is not None and payment.dda_linked is not False:
                    raise _InvalidField("dda_linked", "O segmento B adicional não aceita vínculo DDA sem leiaute confirmado.")
                records, cents, form = _boleto(payment, len(details) + 1)
                if instruction:
                    records[0] = _schedule_boleto(entry, records[0], seen_numbers)
                if conventional_segments_b is not None:
                    if form not in ("30", "31"):
                        raise _InvalidField("payment", "O segmento B adicional não aceita Pix QR.")
                    records.extend(_nonaccount_segment_b_records(conventional_segments_b, len(details) + len(records)))
                if batch_form is not None and batch_form != form:
                    raise _InvalidField("barcode", "Separe títulos Santander, de outros bancos e QR Pix por lote.")
            elif isinstance(payment, ConcessionPayment):
                reference = payment.payer_reference
                if not concession_batch:
                    raise _InvalidField("payments", "Separe contas bancárias, boletos e arrecadação por lote.")
                if payment.our_number != "":
                    raise _InvalidField("our_number", "O documento do banco deve ficar em branco na remessa Santander.")
                segment, cents = _concession_segment(payment, len(details) + 1, "033")
                if instruction:
                    segment = _schedule_concession(entry, segment, seen_numbers)
                records, form = (segment,), "11"
            elif isinstance(payment, FGTSPayment):
                reference = payment.payer_reference
                if not fgts_batch:
                    raise _InvalidField("payments", "Separe contas bancárias, boletos e arrecadação por lote.")
                records, cents = _fgts_segments(payment, len(details) + 1)
                if instruction:
                    records = (_schedule_concession(entry, records[0], seen_numbers), *records[1:])
                form = "11"
            elif isinstance(payment, GareSpPayment):
                reference = payment.payer_reference
                if not gare_sp_batch:
                    raise _InvalidField("payments", "GARE-SP exige um lote exclusivo no Santander.")
                if not isinstance(payment.tax_type, str) or payment.tax_type not in _SANTANDER_GARE_SP_FORMS:
                    raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para GARE-SP Santander.")
                form = _SANTANDER_GARE_SP_FORMS[payment.tax_type]
                if batch_form is not None and batch_form != form:
                    raise _InvalidField("payments", "Guias GARE-SP de tributos diferentes exigem lotes distintos.")
                segment, cents = _gare_sp_segment(payment, len(details) + 1, form)
                if isinstance(entry, SantanderTaxScheduleInstruction):
                    segment = _schedule_tax(entry, segment, seen_numbers)
                records = (segment,)
            elif isinstance(payment, IpvaPayment):
                reference = payment.payer_reference
                if not ipva_batch:
                    raise _InvalidField("payments", "IPVA exige um lote exclusivo no Santander.")
                segment, cents = _ipva_segment(payment, len(details) + 1)
                if isinstance(entry, SantanderTaxScheduleInstruction):
                    segment = _schedule_tax(entry, segment, seen_numbers)
                records, form = (segment,), "25"
            elif isinstance(payment, (DpvatPayment, SantanderDpvatPayment)):
                reference = _payment_reference(payment)
                if not dpvat_batch:
                    raise _InvalidField("payments", "DPVAT exige um lote exclusivo no Santander.")
                _unique_vehicle_tax_key(_dpvat_duplicate_key(payment), seen_vehicle_tax_keys, "DPVAT")
                segment, cents = _dpvat_segment(payment, len(details) + 1)
                if isinstance(entry, SantanderTaxScheduleInstruction):
                    segment = _schedule_tax(entry, segment, seen_numbers)
                records, form = (segment,), "27"
            elif isinstance(payment, (LicensingPayment, SantanderLicensingPayment)):
                reference = _payment_reference(payment)
                if not licensing_batch:
                    raise _InvalidField("payments", "Licenciamento exige um lote exclusivo no Santander.")
                _unique_vehicle_tax_key(_licensing_duplicate_key(payment), seen_vehicle_tax_keys, "licenciamento")
                segment, cents = _licensing_segment(payment, len(details) + 1)
                if isinstance(entry, SantanderTaxScheduleInstruction):
                    segment = _schedule_tax(entry, segment, seen_numbers)
                records, form = (segment,), "26"
            elif isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment)):
                reference = payment.payer_reference
                if not federal_tax_batch or not isinstance(payment, type(first)):
                    raise _InvalidField("payments", "GPS, DARF e DARF Simples exigem lotes separados no Santander.")
                segment, cents, form = _federal_tax(payment, len(details) + 1, manual_010=manual_010,
                                                    contributor=contributors[entry_index],
                                                    allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
                if isinstance(entry, SantanderTaxScheduleInstruction):
                    segment = _schedule_tax(entry, segment, seen_numbers)
                records = (segment,)
                if conventional_segments_b is not None:
                    records += _nonaccount_segment_b_records(conventional_segments_b, len(details) + 1)
            else:
                raise _InvalidField("payments", "Informe um pagamento em conta, boleto, arrecadação, GPS, DARF ou GARE-SP.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        total += cents
        batch_form = form
        if isinstance(payment, (AccountPayment, PixTransferPayment)):
            batch_service = entry_service
    # N3/IPVA, N4/DPVAT e N5/licenciamento do manual Santander: serviço 22, versão 010.
    # O N3 DARF Simples e o N4 GARE-SP do ACBr usam a versão 030.
    version = ("010" if manual_010 or fgts_batch or (maintenance and concession_batch) or batch_form in _SANTANDER_VEHICLE_FORMS
               else "030" if batch_form in ("11", "16", "17", "18", "22", "23", "24", "30", "31") else "031")
    service = "22" if concession_batch or fgts_batch or tax_batch else batch_service or "20"
    batch = _record(
        "03300011C", service, batch_form, version, " ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)


def _build_acbr_darj(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O processamento em teste depende do convênio Santander.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = _require_acbr_darj_payments(
        remittance.payments, mixed_message="DARJ exige um lote exclusivo no Santander.",
    )
    company = _company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    details, batch_form, total = _acbr_darj_batch_details(
        payments, "033", mixed_message="DARJ exige um lote exclusivo no Santander.",
    )
    batch = _record(
        "03300011C", "22", batch_form, "030", " ", company,
        " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file("033", header, batch, details, total, file_reserved=" " * 211)


def _batch_header_options(row: str, message: str | None, address: PostalAddress | None) -> str:
    """Preenche informações opcionais sem alterar os demais campos do lote."""
    message_field = row[102:142] if message in (None, "") else _text(message, 40, "batch_message")
    address_field = row[142:222] if address is None else _batch_address_fields(address)
    return row[:102] + message_field + address_field + row[222:]


def _single_batch_header_options(content: bytes, message: str | None, address: PostalAddress | None) -> bytes:
    if message is None and address is None:
        return content
    rows = content.decode("ascii").split("\r\n")
    rows[1] = _batch_header_options(rows[1], message, address)
    return "\r\n".join(rows).encode("ascii")


def _apply_payment_messages(rows: list[str], payments: tuple, messages: tuple[str | None, ...] | None) -> None:
    """Acrescenta a mensagem individual somente onde há um A por pagamento."""
    if messages is None:
        return
    if not isinstance(messages, tuple) or len(messages) != len(payments):
        raise _InvalidField("payment_messages", "Informe uma mensagem ou None para cada pagamento do lote.")
    positions = [index for index, row in enumerate(rows) if row[7] == "3" and row[13] == "A"]
    if len(positions) != len(payments):
        if any(message is not None for message in messages):
            raise _InvalidField("payment_messages", "A mensagem individual exige segmento A para cada pagamento.")
        return
    for position, message in zip(positions, messages):
        if message is None:
            continue
        if rows[position][177:217].strip():
            raise _InvalidField("payment_messages", "A informação 2 já foi preenchida pelo pagamento; não a substitua.")
        field = " " * 40 if message == "" else _text(message, 40, "payment_messages")
        rows[position] = rows[position][:177] + field + rows[position][217:]


def _single_payment_messages(content: bytes, remittance: PaymentRemittance, messages: tuple[str | None, ...] | None) -> bytes:
    if messages is None:
        return content
    rows = content.decode("ascii").splitlines()
    _apply_payment_messages(rows, remittance.payments, messages)
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def _build_batches(remittances: tuple[PaymentRemittance, ...], *, manual_010: bool = False,
                   allow_alphanumeric_cnpj: bool = False, batch_messages: tuple[str | None, ...] | None = None,
                   company_addresses: tuple[PostalAddress | None, ...] | None = None,
                   payment_messages: tuple[tuple[str | None, ...] | None, ...] | None = None) -> bytes:
    remittances = _require_batch_remittances(remittances)
    for values, field in ((batch_messages, "batch_messages"), (company_addresses, "company_addresses"),
                          (payment_messages, "payment_messages")):
        if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
            raise _InvalidField(field, "Informe uma entrada por lote.")
    def federal_batch(remittance: PaymentRemittance) -> bool:
        if not isinstance(remittance.payments, tuple) or not remittance.payments:
            return False
        entry = remittance.payments[0]
        if isinstance(entry, (SantanderScheduleInstruction, SantanderTaxScheduleInstruction)):
            entry = entry.original_payment
        payment, _segments_b, _retentions = _unpack_santander_payment(entry)
        if type(payment) is DarfContributorPayment:
            payment = payment.payment
        return isinstance(payment, (GpsPayment, DarfPayment))

    federal_flags = tuple(federal_batch(remittance) for remittance in remittances) if manual_010 else (False,) * len(remittances)
    if manual_010 and not any(federal_flags):
        raise _InvalidField("federal_tax_profile", "O perfil federal 010 exige ao menos um lote GPS ou DARF.")
    files = [_build(remittance, manual_010=flag, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj).decode("ascii").splitlines()
             for remittance, flag in zip(remittances, federal_flags)]
    for index, rows in enumerate(files):
        message = None if batch_messages is None else batch_messages[index]
        address = None if company_addresses is None else company_addresses[index]
        rows[1] = _batch_header_options(rows[1], message, address)
        _apply_payment_messages(rows, remittances[index].payments,
                                None if payment_messages is None else payment_messages[index])
    header = files[0][0]
    if any(rows[0] != header for rows in files[1:]):
        raise _InvalidField("remittances", "As remessas multilote devem usar o mesmo header de arquivo.")
    return _assemble_batches("033", header, [rows[1:-1] for rows in files], " " * 211)


def _build_vehicle_tax_query(remittance: PaymentRemittance | None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O processamento em teste depende do convênio Santander.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    queries = remittance.payments
    if not isinstance(queries, tuple) or not 1 <= len(queries) <= 99999:
        raise _InvalidField("payments", "Informe de 1 a 99999 consultas veiculares.")
    details = []
    form = None
    for query in queries:
        reference = getattr(query, "payer_reference", getattr(query, "reference", None))
        try:
            if not isinstance(query, SantanderVehicleTaxQuery):
                raise _InvalidField("payments", "Envie somente consultas de tributos veiculares neste lote.")
            detail, current_form = _vehicle_query_segment(query, len(details) + 1)
            if form is not None and current_form != form:
                raise _InvalidField("payments", "Separe as modalidades de consulta em lotes distintos.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.append(detail)
        form = current_form
    company = _company_fields(remittance.company)
    header = _record(
        "03300000", " " * 9, company, "BANCO SANTANDER BRASIL S.A".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "06001600", " " * 69,
    )
    batch = _record(
        "03300011C", "14", form, "010", " ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file("033", header, batch, details, 0, file_reserved=" " * 211)


class SantanderPagForGenerator:
    """Gera remessas Santander de pagamentos em conta, transferências Pix, boletos, QR ou arrecadação."""

    def generate_vehicle_tax_query(self, remittance: PaymentRemittance | None, *,
                                   batch_message: str | None = None,
                                   company_address: PostalAddress | None = None) -> GenerationResult:
        """Gera consultas veiculares Santander sem efetuar pagamento."""
        try:
            content = _build_vehicle_tax_query(remittance)
            return GenerationResult(content=_single_batch_header_options(content, batch_message, company_address))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll(self, remittance: PaymentRemittance | None, *,
                         credit_history_codes: Mapping[str, str] | None = None,
                         company_address: PostalAddress | None = None) -> GenerationResult:
        """Gera uma folha Santander exclusiva, com segmentos A e B por empregado."""
        try:
            return GenerationResult(content=_build_payroll(remittance, credit_history_codes=credit_history_codes,
                                                            company_address=company_address))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_maintenance(self, remittance: PaymentRemittance | None, *,
                                     credit_history_codes: Mapping[str, str] | None = None,
                                     company_address: PostalAddress | None = None) -> GenerationResult:
        """Bloqueia, desbloqueia ou exclui folha; exclusão 999 requer homologação."""
        try:
            return GenerationResult(content=_build_payroll(
                remittance, credit_history_codes=credit_history_codes, maintenance=True, company_address=company_address,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        credit_history_codes: tuple[Mapping[str, str] | None, ...] | None = None,
        company_addresses: tuple[PostalAddress | None, ...] | None = None,
    ) -> GenerationResult:
        """Gera um arquivo exclusivo de folha com lotes de corrente ou poupança."""
        try:
            return GenerationResult(content=_build_payroll_batches(
                remittances, credit_history_codes=credit_history_codes, company_addresses=company_addresses,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_maintenance_batches(
        self, remittances: tuple[PaymentRemittance, ...], *,
        credit_history_codes: tuple[Mapping[str, str] | None, ...] | None = None,
        company_addresses: tuple[PostalAddress | None, ...] | None = None,
    ) -> GenerationResult:
        """Gera lotes de manutenção de folha; exclusão 999 requer homologação."""
        try:
            return GenerationResult(content=_build_payroll_batches(
                remittances, credit_history_codes=credit_history_codes, maintenance=True,
                company_addresses=company_addresses,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate(self, remittance: PaymentRemittance | None, *, darj_profile: str | None = None,
                 federal_tax_profile: str | None = None, tax_profile: str | None = None,
                 batch_message: str | None = None, company_address: PostalAddress | None = None,
                 payment_messages: tuple[str | None, ...] | None = None) -> GenerationResult:
        profile = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(profile, Diagnostic):
            return GenerationResult(errors=(profile,))
        try:
            manual_010 = _santander_federal_profile(federal_tax_profile)
            alpha = _santander_alphanumeric_profile(tax_profile, manual_010=manual_010, darj=profile)
            if profile and manual_010:
                raise _InvalidField("federal_tax_profile", "O perfil federal 010 não pode ser combinado com DARJ.")
            content = _build_acbr_darj(remittance) if profile else _build(remittance, manual_010=manual_010, allow_alphanumeric_cnpj=alpha)
            content = _single_batch_header_options(content, batch_message, company_address)
            return GenerationResult(content=_single_payment_messages(content, remittance, payment_messages))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *,
                         federal_tax_profile: str | None = None, tax_profile: str | None = None,
                         batch_messages: tuple[str | None, ...] | None = None,
                         company_addresses: tuple[PostalAddress | None, ...] | None = None,
                         payment_messages: tuple[tuple[str | None, ...] | None, ...] | None = None) -> GenerationResult:
        """Gera um arquivo Santander com lotes independentes de contexto comum."""
        try:
            manual_010 = _santander_federal_profile(federal_tax_profile)
            alpha = _santander_alphanumeric_profile(tax_profile, manual_010=manual_010, darj=False)
            return GenerationResult(content=_build_batches(remittances, manual_010=manual_010,
                                                           allow_alphanumeric_cnpj=alpha, batch_messages=batch_messages,
                                                           company_addresses=company_addresses,
                                                           payment_messages=payment_messages))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
