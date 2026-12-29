"""Remessa Banrisul CNAB 240, versões 107 de arquivo e 107 de lote."""

from datetime import date, datetime
from dataclasses import replace
from functools import partial

from ._boleto_return import _valid_barcode_digit
from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _tax_id_alphanumeric, _require_account_representation, _required_postal_address, _text, _transfer,
    _require_batch_remittances, _zero_padded_reference,
)
from ._cnab240_boleto import _account_or_boleto_details, _boleto_segments, _conventional_boleto, _reject_unsupported_dda
from ._cnab240_darj import _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility
from ._cnab240_federal_tax import (
    _ACBR_TAX_PAYMENTS, _FEDERAL_TAX_PAYMENTS, _acbr_tax_batch_details, _federal_tax_batch_details,
    _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_supplier import (
    _acbr_supplier_segment_b_address, _acbr_supplier_segment_b_record, _append_acbr_supplier_segment_c, _concession_segment,
    _preflight_acbr_supplier_details, _prepare_acbr_supplier_segment_c,
)
from ._pix import _INTERNATIONAL_STATIC_KEY, _pix_address_kind, _transfer_b_fields
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment, AccountPayment, BankAccount, BanrisulOrderPayment, BanrisulOrderScheduleInstruction, BanrisulTransferReschedule, BanrisulPayrollPayment, BanrisulTedCitPayment, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarfContributorPayment,
    IdentifiedParty, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment, PaymentRemittance, PixTransferPayment,
)


_BANK = "041"
_MAX_FILE_RECORDS = 999_999


def _company_fields(company: Company, *, allow_alphanumeric: bool = False) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária da empresa.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "A conta de origem Banrisul não aceita conta de pagamento.")
    _require_account_representation(account, allowed_types=(None, "01"))
    if account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem Banrisul (041).")
    if account.branch_digit != "0":
        raise _InvalidField("branch_digit", "Informe zero para o DV da agência da empresa no Banrisul.")
    if account.branch_account_digit not in (None, " "):
        raise _InvalidField("branch_account_digit", "O DV combinado da conta da empresa deve ficar em branco.")
    return "".join((
        (_registration_alphanumeric if allow_alphanumeric else _registration)(company.tax_id),
        _digits(company.agreement_code, 6, "agreement_code"), " " * 14,
        _account(account, None), _text(company.name, 30, "name"),
    ))


def _detail_a(payment: AccountPayment | BanrisulOrderPayment | PixTransferPayment, sequence: int, chamber: str,
              destination: str,
              name: str, cents: int, doc: str = "  ", ted: str = "     ", movement: str = "000") -> str:
    return _record(
        _BANK, "00013", f"{sequence:05d}", "A" + movement, chamber, destination, name,
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 40, doc, ted, " " * 5, "0", " " * 10,
    )


def _ted_cit_payment(entry: BanrisulTedCitPayment) -> object:
    """Valida o CIT sem descartar os complementos fornecidos com a TED."""
    payment = entry.payment
    base = payment.payment if isinstance(payment, AcbrSupplierSegmentCPayment) else payment
    base = base.payment if isinstance(base, AcbrSupplierSegmentBPayment) else base
    if not isinstance(base, AccountPayment) or base.transfer_method != "TED":
        raise _InvalidField("payment", "O CIT Banrisul exige uma TED em conta.")
    _identifier(entry.transaction_identifier, 25, "transaction_identifier")
    return payment


def _beneficiary_account(account: BankAccount) -> str:
    if account.branch_account_digit not in (None, " ", "0"):
        raise _InvalidField("branch_account_digit", "Informe zero ou branco para o DV combinado do favorecido.")
    combined_digit = None if account.branch_account_digit == " " else account.branch_account_digit
    return _account(account, combined_digit, allow_blank_branch_digit=True)


def _pix_chamber_and_ispb(value: str | None) -> tuple[str, str]:
    if value is None:
        return "009", " " * 8
    ispb = _digits(value, 8, "ispb", exact=True)
    if ispb == "00000000":
        raise _InvalidField("ispb", "Informe um ISPB diferente de zero para usar a câmara 888.")
    return "888", ispb


def _pix_banking_segments(payment: PixTransferPayment, sequence: int, *, movement: str = "000",
                          allow_institution: bool = False) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido com conta bancária.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    if account.account_type not in ("01", "02", "03"):
        raise _InvalidField("account_type", "Informe conta corrente (01), de pagamento (02) ou poupança (03).")
    chamber, ispb = _pix_chamber_and_ispb(payment.ispb)
    destination = _digits(account.bank_code, 3, "bank_code", exact=True) + _beneficiary_account(account)
    for field in ("bank_code", "branch_number", "account_number"):
        if field == "bank_code" and allow_institution and account.bank_code == "000" and payment.ispb is not None:
            continue
        if not getattr(account, field).strip("0"):
            raise _InvalidField(field, "Informe os dados bancários do favorecido diferentes de zero.")
    if account.bank_code == _BANK:
        # A.24–28 e A.30–41 já estão preenchidos com zeros à esquerda.
        if not destination[3:8].startswith("0"):
            raise _InvalidField("branch_number", "Informe a agência Banrisul com até quatro dígitos significativos.")
        if not destination[9:21].startswith("000"):
            raise _InvalidField("account_number", "Informe a conta Banrisul com até nove dígitos significativos.")
    registration = _registration_alphanumeric(beneficiary.tax_id)
    if not beneficiary.tax_id.strip("0"):
        raise _InvalidField("tax_id", "Informe o CPF ou CNPJ do favorecido.")
    name = _text(beneficiary.name, 30, "name")
    cents = _cents(payment.amount)
    detail = _detail_a(payment, sequence, chamber, destination, name, cents, movement=movement)
    txid = " " * 35 if payment.pix_txid in (None, "") else _identifier(payment.pix_txid, 35, "pix_txid")
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B05 ", registration, txid, account.account_type,
        " " * 54, " " * 4, " " * 99, " " * 6, ispb,
    )
    return detail, identification, "45", cents


def _pix_segments(payment: PixTransferPayment, sequence: int, *, generated_date: date,
                  movement: str = "000", allow_institution: bool = False) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, (Beneficiary, IdentifiedParty)):
        raise _InvalidField("beneficiary", "Informe o favorecido da chave Pix.")
    if payment.message != "":
        raise _InvalidField("message", "O BanriPag reserva esta área para tipo de conta e ocorrências.")
    payment_date = payment.payment_date.date() if isinstance(payment.payment_date, datetime) else payment.payment_date
    if not isinstance(payment_date, date) or payment_date < generated_date:
        raise _InvalidField("payment_date", "Informe uma data de pagamento igual ou posterior à geração.")
    if payment.pix_key is None:
        return _pix_banking_segments(payment, sequence, movement=movement, allow_institution=allow_institution)
    chamber, ispb = _pix_chamber_and_ispb(payment.ispb)
    name = " " * 30 if beneficiary.name == "" else _text(beneficiary.name, 30, "name")
    cents = _cents(payment.amount)
    detail = _detail_a(
        payment, sequence, chamber, "0" * 8 + " " + "0" * 12 + "  ", name, cents, movement=movement,
    )
    registration = "0" * 15 if beneficiary.tax_id in (None, "") else _registration_alphanumeric(beneficiary.tax_id)
    fields = _transfer_b_fields(payment, registration, static_keys=_INTERNATIONAL_STATIC_KEY,
                                reserved_width=35, message_width=60, key_width=99, allow_txid=True,
                                document_in_registration_only=True, allow_ispb=True)
    identification = _record(_BANK, "00013", f"{sequence + 1:05d}", fields, " " * 6, ispb)
    return detail, identification, "45", cents


def _segments(payment: AccountPayment, sequence: int, *, movement: str = "000",
              ted_chambers: tuple[str, ...] = ("018",), allow_ispb: bool = False,
              institution: bool = False) -> tuple[str, str, str, int]:
    if payment.ispb is not None and not allow_ispb:
        raise _InvalidField("ispb", "O ISPB não é suportado neste perfil de transferência Banrisul.")
    if payment.bb_conventional_b:
        raise _InvalidField("bb_conventional_b", "O complemento exclusivo do BB não se aplica ao Banrisul.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do favorecido.")
    _require_account_representation(account, allowed_types=("02",) if institution else (None, "01"),
                                    allow_payment_account_number=institution)
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    form, doc, ted = _transfer(payment, destination, _BANK, ted_chambers=ted_chambers)
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    cents = _cents(payment.amount)
    if payment.transfer_method == "DOC" and cents >= 500000:
        raise _InvalidField("amount", "O valor do DOC deve ser inferior a R$ 5.000,00.")
    destination += _beneficiary_account(account)
    detail = _detail_a(payment, sequence, payment.clearing_house_code, destination,
                       _text(beneficiary.name, 30, "name"), cents, doc, ted, movement)
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration_alphanumeric(beneficiary.tax_id),
        " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 83, " " * 15, "0", " " * 14,
    )
    return detail, identification, form, cents


def _regular_segments(payment: AccountPayment, sequence: int, *, movement: str = "000") -> tuple[str, str, str, int]:
    """Conta convencional, inclusive TED via ISPB no segmento B."""
    if payment.clearing_house_code != "888":
        return _segments(payment, sequence, movement=movement)
    if payment.transfer_method != "TED":
        raise _InvalidField("transfer_method", "A câmara 888 exige TED.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary) or not isinstance(beneficiary.bank_account, BankAccount):
        raise _InvalidField("beneficiary", "Informe o favorecido com conta bancária.")
    if beneficiary.bank_account.bank_code != "000":
        raise _InvalidField("bank_code", "Para TED via ISPB, informe banco 000 conforme o leiaute BRR.")
    ispb = _digits(payment.ispb, 8, "ispb", exact=True)
    a, b, form, cents = _segments(
        payment, sequence, movement=movement, ted_chambers=("018", "888"), allow_ispb=True,
    )
    return a, b[:232] + ispb, form, cents


class _BanrisulTedBLayout:
    bank = _BANK

    def __init__(self, ispb: str):
        self.ispb = ispb

    def acbr_supplier_segment_b_tail(self, segment: AcbrSupplierSegmentB, form: str, government_unit: str) -> str:
        if segment.beneficiary_notice != "0" or government_unit != "000000":
            raise _InvalidField("segments_b", "O leiaute BRR exige aviso zero e reserva o campo SIAPE.")
        if segment.ispb is not None and segment.ispb != self.ispb:
            raise _InvalidField("ispb", "O ISPB do segmento B deve ser igual ao do pagamento.")
        return "0" + " " * 6 + self.ispb


def _rich_ted_b(entry: AcbrSupplierSegmentBPayment, sequence: int) -> str:
    payment = entry.payment
    if not isinstance(payment, AccountPayment) or not isinstance(payment.beneficiary, Beneficiary):
        raise _InvalidField("payment", "Informe uma TED com favorecido identificado.")
    if payment.clearing_house_code != "888" or payment.transfer_method != "TED":
        raise _InvalidField("payment", "O segmento B detalhado Banrisul exige TED pela câmara 888.")
    if (not isinstance(entry.segments_b, tuple) or len(entry.segments_b) != 1
            or not isinstance(entry.segments_b[0], AcbrSupplierSegmentB)):
        raise _InvalidField("segments_b", "Informe exatamente um segmento B para a TED.")
    segment = entry.segments_b[0]
    if _registration_alphanumeric(segment.tax_id) != _registration_alphanumeric(payment.beneficiary.tax_id):
        raise _InvalidField("tax_id", "O documento do segmento B deve corresponder ao favorecido.")
    address = _required_postal_address(segment.address)
    if segment.due_date is None:
        raise _InvalidField("due_date", "Informe o vencimento do documento no segmento B.")
    ispb = _digits(payment.ispb, 8, "ispb", exact=True)
    record = _acbr_supplier_segment_b_record(segment, sequence, _BanrisulTedBLayout(ispb), "03",
                                             registration_fn=_registration_alphanumeric)
    return record[:32] + "".join(address) + record[127:]


def _order_payment_date(value: date, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if not isinstance(value, date):
        raise _InvalidField(field, "Informe uma data válida.")
    return value


def _order_payment_segments(
    payment: BanrisulOrderPayment, sequence: int, *, generated_date: date, movement: str = "000",
) -> tuple[str, str, int]:
    if not isinstance(payment, BanrisulOrderPayment):
        raise _InvalidField("payments", "Informe uma Ordem de Pagamento Banrisul.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido da Ordem de Pagamento.")
    if not isinstance(beneficiary.tax_id, str) or not beneficiary.tax_id.strip("0"):
        raise _InvalidField("tax_id", "Informe o CPF ou CNPJ do favorecido.")
    withdrawal_branch = _digits(payment.withdrawal_branch, 4, "withdrawal_branch")
    if not withdrawal_branch.strip("0"):
        raise _InvalidField("withdrawal_branch", "Informe a agência Banrisul de saque.")
    payment_date = _order_payment_date(payment.payment_date, "payment_date")
    if movement != "999" and payment_date < generated_date:
        raise _InvalidField("payment_date", "Informe uma data de pagamento igual ou posterior à geração.")
    due_date = _order_payment_date(payment.due_date, "due_date")
    street, number, complement, neighborhood, city, postal_code, state = _required_postal_address(payment.address)
    name = _text(beneficiary.name, 30, "beneficiary.name")
    registration = _registration_alphanumeric(beneficiary.tax_id)
    payment_cents = _cents(payment.payment_amount, "payment_amount")
    nominal_cents = _cents(payment.nominal_amount, "nominal_amount")
    destination = _BANK + "0" + withdrawal_branch + "0" + "0" * 12 + "00"
    detail = _detail_a(
        payment, sequence, "000", destination, name, payment_cents,
        movement=movement,
    )
    identification = _record(
        _BANK, "00013", f"{sequence + 1:05d}", "B   ", registration,
        street, number, complement, neighborhood, city, postal_code[:5], postal_code[5:], state,
        _date_field(due_date, "due_date"), f"{nominal_cents:015d}", "0" * 60,
        " " * 15, "0", " " * 14,
    )
    return detail, identification, payment_cents


def _order_payment_batch_details(
    payments: tuple[BanrisulOrderPayment, ...], *, generated_date: date,
) -> tuple[list[str], str, int]:
    details: list[str] = []
    total = 0
    for payment in payments:
        reference = payment.reference if isinstance(payment, BanrisulOrderPayment) else None
        try:
            detail, identification, cents = _order_payment_segments(
                payment, len(details) + 1, generated_date=generated_date,
            )
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((detail, identification))
        total += cents
    return details, "10", total


def _order_schedule_details(entries: tuple[BanrisulOrderScheduleInstruction, ...], *,
                            generated_date: date) -> tuple[list[str], str, int]:
    details: list[str] = []
    seen: set[str] = set()
    total = 0
    for entry in entries:
        original = entry.original_payment if isinstance(entry, BanrisulOrderScheduleInstruction) else None
        reference = getattr(original, "reference", None)
        try:
            if not isinstance(original, BanrisulOrderPayment):
                raise _InvalidField("payments", "Informe instruções de manutenção de OP Banrisul.")
            key = _identifier(original.reference, 20, "reference")
            if key in seen:
                raise _InvalidField("reference", "Referência repetida na manutenção de OP Banrisul.")
            seen.add(key)
            if entry.action == "reschedule":
                day = _order_payment_date(entry.new_payment_date, "new_payment_date")
                if day < generated_date:
                    raise _InvalidField("new_payment_date", "Informe data igual ou posterior à geração.")
                payment, movement = replace(original, payment_date=day), "519"
            elif entry.action == "cancel":
                if entry.new_payment_date is not None:
                    raise _InvalidField("new_payment_date", "A exclusão não aceita nova data.")
                payment, movement = original, "999"
            else:
                raise _InvalidField("action", "Informe reschedule ou cancel para a OP.")
            a, b, cents = _order_payment_segments(payment, len(details) + 1,
                                                  generated_date=generated_date, movement=movement)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((a, b))
        total += cents
    return details, "10", total


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    _reject_unsupported_dda(payment, "Banrisul")
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(
            payment, sequence, _BANK, payer_reference_formatter=_zero_padded_reference,
            our_number_formatter=_zero_padded_reference, j52_movement="01", tax_id_formatter=_tax_id_alphanumeric,
        )
    if payment.pix_key is None:
        raise _InvalidField("pix_txid", "Informe o TXID junto com a chave ou URL da cobrança Pix.")
    address = _pix_address_kind(payment.pix_key, allow_https=True)
    if address == "static" and payment.pix_txid in (None, ""):
        raise _InvalidField("pix_txid", "Informe o TXID da cobrança Pix estática.")
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "O J52 Pix reserva a posição do sacador/avalista.")
    records, cents = _boleto_segments(
        payment, sequence, _BANK, payer_reference_formatter=_zero_padded_reference,
        our_number_formatter=_zero_padded_reference, j52_movement="01", optional_txid=address == "dynamic",
        qr_blank_barcode=True, qr_blank_beneficiary=True, tax_id_formatter=_tax_id_alphanumeric,
    )
    return records, "47", cents


def _tax_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _banrisul_tax_revenue(value: str, name: str) -> str:
    if (not isinstance(value, str) or not value.isascii() or not value.isdigit()
            or not 4 <= len(value) <= 6 or not value.strip("0")):
        raise _InvalidField("revenue_code", f"Informe o código de receita {name} com 4 a 6 dígitos.")
    return value


def _tax_profile(payment: GpsPayment | DarfPayment | DarfSimplesPayment, *,
                 contributor_override: tuple[str, str] | None = None) -> tuple[str, str]:
    if isinstance(payment, GpsPayment):
        if payment.contributor_type == "CPF":
            document = _digits(payment.contributor_id, 14, "contributor_id")
            if not document.startswith("000"):
                raise _InvalidField("contributor_id", "Informe um CPF de até 11 dígitos para a GPS.")
        return "17", _banrisul_tax_revenue(payment.revenue_code, "da GPS")
    if isinstance(payment, DarfPayment):
        revenue = _banrisul_tax_revenue(payment.revenue_code, "do DARF")
        if revenue.lstrip("0") == "6106":
            raise _InvalidField("revenue_code", "A receita 6106 identifica o DARF Simples (N3).")
        return "16", revenue
    if payment.due_date is not None:
        raise _InvalidField("due_date", "O DARF Simples N3 não possui campo de vencimento.")
    return "18", "6106"


def _tax_batch_details(payments, *, movement: str = "000", allow_alphanumeric_cnpj: bool = False) -> tuple[list[str], str, int]:
    return _federal_tax_batch_details(
        payments, _BANK, _tax_profile, _tax_identifier,
        mixed_message="Informe um único tipo de tributo por lote Banrisul.",
        allow_thirteenth_salary=True, movement=movement, allow_darf_contributor=True,
        allow_alphanumeric_cnpj=allow_alphanumeric_cnpj,
    )


def _federal_tax_entry(payment: object) -> bool:
    """Reconhece o wrapper genérico sem aceitar os wrappers de outros bancos."""
    return type(payment) is DarfContributorPayment or isinstance(payment, _FEDERAL_TAX_PAYMENTS)


def _tax_entry_reference(payment: object) -> str | None:
    original = payment.payment if type(payment) is DarfContributorPayment else payment
    return getattr(original, "payer_reference", None)


def _check_tax_cancellation_identities(details, payments, seen: set[str], bank_numbers: set[str]) -> None:
    """Evita reenviar a mesma guia ou número bancário de exclusão no mesmo arquivo."""
    for row, payment in zip(details, payments):
        identity = row[:8] + row[13:]
        bank_number = row[37:57].strip()
        if identity in seen:
            error = _InvalidField("payments", "A mesma guia está repetida na exclusão.")
            error.reference = _tax_entry_reference(payment)
            raise error
        if bank_number.strip("0") and bank_number in bank_numbers:
            error = _InvalidField("our_number", "O Nosso Número está repetido na exclusão tributária.")
            error.reference = _tax_entry_reference(payment)
            raise error
        seen.add(identity)
        if bank_number.strip("0"):
            bank_numbers.add(bank_number)


def _validate_scheduled_cancellation(remittance: PaymentRemittance, original_agreement_code: str | None,
                                     last_file_sequence: int | None) -> None:
    agreement = _digits(original_agreement_code, 6, "original_agreement_code")
    if not isinstance(remittance.company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    if agreement != _digits(remittance.company.agreement_code, 6, "agreement_code"):
        raise _InvalidField("original_agreement_code", "Use o mesmo convênio da inclusão original.")
    if type(last_file_sequence) is not int or not 1 <= last_file_sequence < 999999:
        raise _InvalidField("last_file_sequence", "Informe o último NSA BanriPag, de 1 a 999998.")
    if remittance.sequence != last_file_sequence + 1:
        raise _InvalidField("sequence", "Use o NSA imediatamente posterior ao último enviado ao Banrisul.")


def _concession_cancellation_details(payments: tuple[object, ...]) -> tuple[list[str], int]:
    details: list[str] = []
    total = 0
    for payment in payments:
        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
        if not isinstance(payment, ConcessionPayment):
            error = _InvalidField("payments", "A exclusão BanriPag aceita apenas contas de arrecadação.")
            error.reference = reference
            raise error
        try:
            detail, cents = _concession_segment(payment, len(details) + 1, _BANK, movement="999")
        except _InvalidField as error:
            error.reference = payment.payer_reference
            raise
        details.append(detail)
        total += cents
    return details, total


def _transfer_cancellation_details(payments: tuple[object, ...], *, generated_date: date,
                                   rich_entries: tuple[AcbrSupplierSegmentBPayment | None, ...]) -> tuple[list[str], str, int]:
    details: list[str] = []
    total = 0
    first: AccountPayment | PixTransferPayment | None = None
    for index, payment in enumerate(payments):
        reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
        if not isinstance(payment, (AccountPayment, PixTransferPayment)):
            error = _InvalidField("payments", "A exclusão BanriPag aceita apenas crédito em conta, TED, DOC ou Pix.")
            error.reference = reference
            raise error
        try:
            if first is not None and type(payment) is not type(first):
                raise _InvalidField("payments", "Separe crédito em conta, TED, DOC e Pix em lotes distintos.")
            if isinstance(payment, AccountPayment) and first is not None and payment.transfer_method != first.transfer_method:
                raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
            if isinstance(payment, AccountPayment):
                detail, identification, form, cents = _regular_segments(payment, len(details) + 1, movement="999")
                if rich_entries[index] is not None:
                    identification = _rich_ted_b(rich_entries[index], len(details) + 2)
            else:
                detail, identification, form, cents = _pix_segments(
                    payment, len(details) + 1, generated_date=generated_date, movement="999",
                )
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        details.extend((detail, identification))
        total += cents
        first = payment
    return details, form, total


def _transfer_rescheduling_details(entries: tuple[object, ...], *, generated_date: date) -> tuple[list[str], str, int]:
    """Reconstitui A/B do crédito e troca somente movimento e data do A."""
    details: list[str] = []
    total = 0
    seen: set[str] = set()
    for entry in entries:
        original = entry.original_payment if isinstance(entry, BanrisulTransferReschedule) else None
        reference = getattr(original, "reference", None)
        try:
            if not isinstance(original, AccountPayment):
                raise _InvalidField("payments", "Informe reagendamentos de crédito em conta Banrisul.")
            if original.transfer_method is not None:
                raise _InvalidField("transfer_method", "A alteração de data aceita apenas crédito interno, sem TED ou DOC.")
            key = _identifier(original.reference, 20, "reference")
            if key.startswith(" ") or not key.strip(" 0"):
                raise _InvalidField("reference", "Informe uma referência identificável, alinhada à esquerda.")
            if key in seen:
                raise _InvalidField("reference", "Referência repetida na alteração de data.")
            seen.add(key)
            _order_payment_date(original.payment_date, "payment_date")
            day = _order_payment_date(entry.new_payment_date, "new_payment_date")
            if day < generated_date:
                raise _InvalidField("new_payment_date", "Informe data igual ou posterior à geração.")
            detail, identification, form, cents = _regular_segments(
                replace(original, payment_date=day), len(details) + 1, movement="519",
            )
            if form != "01":
                raise _InvalidField("payments", "A alteração de data aceita apenas crédito interno.")
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((detail, identification))
        total += cents
    return details, "01", total


def _institution_account(payment: object) -> BankAccount | None:
    if not isinstance(payment, (AccountPayment, PixTransferPayment)):
        return None
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary) or not isinstance(beneficiary.bank_account, BankAccount):
        return None
    account = beneficiary.bank_account
    return account if account.payment_account_number is not None else None


def _institution_segment_c(account: BankAccount, sequence: int) -> str:
    if account.account_type != "02":
        raise _InvalidField("account_type", "Informe conta de pagamento 02 para uma instituição de pagamento.")
    number = _digits(account.payment_account_number, 20, "payment_account_number", exact=True)
    if number == "0" * 20:
        raise _InvalidField("payment_account_number", "Informe a conta de pagamento diferente de zero.")
    branch = _digits(account.branch_number, 5, "branch_number")
    account_number = _digits(account.account_number, 10, "account_number")
    if branch == "0" * 5:
        raise _InvalidField("branch_number", "Informe a agência da instituição diferente de zero.")
    if account_number == "0" * 10:
        raise _InvalidField("account_number", "Informe a conta corrente da instituição diferente de zero.")
    return _record(
        _BANK, "00013", f"{sequence:05d}", "C", " " * 3, "0" * 75,
        branch, " ", "000" + account_number, " ", " " * 15, number, " " * 93,
    )


def _institution_payment_details(payments: tuple[object, ...], *, generated_date: date,
                                 movement: str = "000") -> tuple[list[str], str, int]:
    if len(payments) > 33333:
        raise _InvalidField("payments", "O lote admite até 33.333 pagamentos A/B/C.")
    details: list[str] = []
    total = 0
    first = payments[0]
    for payment in payments:
        reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
        try:
            account = _institution_account(payment)
            if account is None or type(payment) is not type(first):
                raise _InvalidField("payments", "Separe pagamentos por modalidade e serviço em lotes distintos.")
            if isinstance(payment, AccountPayment):
                if payment.transfer_method != "TED":
                    raise _InvalidField("transfer_method", "Para conta em instituição de pagamento informe TED.")
                if payment.bb_conventional_b:
                    raise _InvalidField("bb_conventional_b", "O complemento exclusivo do BB não se aplica ao Banrisul.")
                if payment.clearing_house_code == "888":
                    ispb = _digits(payment.ispb, 8, "ispb", exact=True)
                    if ispb == "00000000":
                        raise _InvalidField("ispb", "Informe um ISPB diferente de zero.")
                else:
                    if payment.ispb is not None:
                        raise _InvalidField("ispb", "Informe ISPB somente com a câmara 888.")
                    if account.bank_code == "000":
                        raise _InvalidField("bank_code", "Informe o COMPE ou use câmara 888 com ISPB.")
                    ispb = None
                a, b, form, cents = _segments(
                    payment, len(details) + 1, movement=movement, ted_chambers=("018", "888"),
                    allow_ispb=ispb is not None, institution=True,
                )
                if ispb is not None:
                    b = b[:232] + ispb
            else:
                if payment.pix_key is not None:
                    raise _InvalidField("pix_key", "A conta de pagamento explícita exige Pix por dados bancários.")
                a, b, form, cents = _pix_segments(
                    payment, len(details) + 1, generated_date=generated_date, movement=movement,
                    allow_institution=True,
                )
            c = _institution_segment_c(account, len(details) + 3)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((a, b, c))
        total += cents
    return details, form, total


def _check_boleto_cancellation_identity(row: str, barcodes: set[str], references: set[str],
                                        bank_references: set[str]) -> None:
    """Verifica identificadores após a normalização efetiva do segmento J."""
    barcode, reference, bank_reference = row[17:61], row[182:202], row[202:222]
    if barcode[:3] == "000" or not _valid_barcode_digit(barcode):
        raise _InvalidField("barcode", "Informe código de barras com banco e dígito verificador válidos.")
    if not reference.strip("0 "):
        raise _InvalidField("payer_reference", "Informe a referência identificável da inclusão original.")
    if barcode in barcodes:
        raise _InvalidField("barcode", "O código de barras está repetido na exclusão.")
    if reference in references:
        raise _InvalidField("payer_reference", "A referência está repetida na exclusão.")
    if bank_reference.strip("0 ") and bank_reference in bank_references:
        raise _InvalidField("our_number", "O Nosso Número está repetido na exclusão.")
    barcodes.add(barcode)
    references.add(reference)
    bank_references.add(bank_reference)


def _boleto_cancellation_details(payments: tuple[object, ...]) -> tuple[list[str], str, int]:
    for payment in payments:
        if not isinstance(payment, BoletoPayment):
            error = _InvalidField("payments", "A exclusão BanriPag aceita apenas boletos convencionais.")
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error

    barcodes: set[str] = set()
    references: set[str] = set()
    bank_references: set[str] = set()

    def conventional(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
        _reject_unsupported_dda(payment, "Banrisul")
        records, form, cents = _conventional_boleto(
            payment, sequence, _BANK, payer_reference_formatter=_zero_padded_reference,
            our_number_formatter=_zero_padded_reference, j52_movement="01", movement="999",
            tax_id_formatter=_tax_id_alphanumeric,
        )
        _check_boleto_cancellation_identity(records[0], barcodes, references, bank_references)
        return records, form, cents

    return _account_or_boleto_details(payments, _segments, conventional)


def _build(remittance: PaymentRemittance | None, *, concession_cancellation: bool = False,
           transfer_cancellation: bool = False, boleto_cancellation: bool = False,
           tax_cancellation: bool = False, order_maintenance: bool = False, transfer_rescheduling: bool = False,
           original_agreement_code: str | None = None, last_file_sequence: int | None = None,
           darj: bool = False, tax_profile: bool = False) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O leiaute Banrisul não identifica o ambiente de teste.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    cit_entries = tuple(entry if isinstance(entry, BanrisulTedCitPayment) else None for entry in payments)
    payments = tuple(_ted_cit_payment(entry) if isinstance(entry, BanrisulTedCitPayment) else entry
                     for entry in payments)
    if darj:
        if concession_cancellation or transfer_cancellation or boleto_cancellation or order_maintenance or transfer_rescheduling:
            raise _InvalidField("darj_profile", "Use a operação tributária para a exclusão de DARJ.")
        _require_acbr_darj_payments(payments, mixed_message="Informe somente guias DARJ no lote Banrisul.")
    if tax_profile:
        if darj or concession_cancellation or transfer_cancellation or boleto_cancellation or order_maintenance or transfer_rescheduling:
            raise _InvalidField("tax_profile", "O perfil tributário ACBr aceita inclusão de tributos e exclusão de tributos federais.")
        _require_acbr_tax_payments(
            tuple(entry.payment if type(entry) is DarfContributorPayment else entry for entry in payments),
            mixed_message="Informe um único tipo de tributo por lote Banrisul.",
        )
    prepared_segment_c = _prepare_acbr_supplier_segment_c(
        payments, name="Banrisul", supported=True,
    )
    rich_entries = tuple(entry if isinstance(entry, AcbrSupplierSegmentBPayment) else None
                         for entry, _retentions in prepared_segment_c)
    for entry in rich_entries:
        if entry is not None and not isinstance(entry.payment, AccountPayment):
            raise _InvalidField("payment", "Informe uma TED em conta para o segmento B detalhado.")
    # Cada fornecedor desta rota possui exatamente um A e um B, inclusive
    # quando o AccountPayment está envolvido pelo wrapper do B detalhado.
    _preflight_acbr_supplier_details(tuple(
        (entry.payment if isinstance(entry, AcbrSupplierSegmentBPayment) else entry, None, retentions)
        for entry, retentions in prepared_segment_c
    ))
    if (concession_cancellation or transfer_cancellation or boleto_cancellation or tax_cancellation or order_maintenance or transfer_rescheduling) and any(
        retentions for _payment, retentions in prepared_segment_c
    ):
        payment = next(payment for payment, retentions in prepared_segment_c if retentions)
        error = _InvalidField("payments", "O cancelamento Banrisul não aceita segmento C de compatibilidade ACBr.")
        error.reference = (payment.payment if isinstance(payment, AcbrSupplierSegmentBPayment) else payment).reference
        raise error
    payments = tuple(entry.payment if isinstance(entry, AcbrSupplierSegmentBPayment) else entry
                     for entry, _retentions in prepared_segment_c)
    for index, payment in enumerate(payments):
        if (isinstance(payment, AccountPayment) and payment.clearing_house_code == "888"
                and _institution_account(payment) is None and rich_entries[index] is None):
            error = _InvalidField("segments_b", "A TED via ISPB exige endereço e vencimento no segmento B.")
            error.reference = payment.reference
            raise error
    institution_accounts = tuple(_institution_account(payment) for payment in payments)
    institution_batch = any(account is not None for account in institution_accounts)
    if institution_batch and any(entry is not None for entry in rich_entries):
        raise _InvalidField("segments_b", "O segmento B detalhado nesta rota não aceita conta de pagamento.")
    if institution_batch and any(account is None for account in institution_accounts):
        index = next(index for index, account in enumerate(institution_accounts) if account is None)
        error = _InvalidField("payments", "Separe pagamentos por modalidade e serviço em lotes distintos.")
        error.reference = getattr(payments[index], "reference", getattr(payments[index], "payer_reference", None))
        raise error
    if institution_batch and (concession_cancellation or boleto_cancellation):
        error = _InvalidField("payment_account_number", "A exclusão de conta em instituição de pagamento exige homologação.")
        error.reference = getattr(payments[0], "reference", getattr(payments[0], "payer_reference", None))
        raise error
    if institution_batch and any(retentions for _payment, retentions in prepared_segment_c):
        error = _InvalidField("payment_account_number", "O segmento C da conta de pagamento não admite retenções neste perfil.")
        error.reference = getattr(payments[0], "reference", getattr(payments[0], "payer_reference", None))
        raise error
    if concession_cancellation or transfer_cancellation or boleto_cancellation or tax_cancellation or order_maintenance or transfer_rescheduling:
        _validate_scheduled_cancellation(remittance, original_agreement_code, last_file_sequence)
    if transfer_rescheduling and not all(isinstance(payment, BanrisulTransferReschedule) for payment in payments):
        raise _InvalidField("payments", "Informe somente reagendamentos de crédito interno Banrisul.")
    if not transfer_rescheduling and any(isinstance(payment, BanrisulTransferReschedule) for payment in payments):
        raise _InvalidField("payments", "Use a operação de alteração de data de transferência Banrisul.")
    if order_maintenance and not all(isinstance(payment, BanrisulOrderScheduleInstruction) for payment in payments):
        raise _InvalidField("payments", "Informe somente instruções de manutenção de OP Banrisul.")
    if not order_maintenance and any(isinstance(payment, BanrisulOrderScheduleInstruction) for payment in payments):
        raise _InvalidField("payments", "Use a operação de manutenção de OP Banrisul.")
    order_payment = next((payment for payment in payments if isinstance(payment, BanrisulOrderPayment)), None)
    if order_payment is not None and not all(isinstance(payment, BanrisulOrderPayment) for payment in payments):
        invalid = (
            next(payment for payment in payments if not isinstance(payment, BanrisulOrderPayment))
            if isinstance(payments[0], BanrisulOrderPayment) else order_payment
        )
        error = _InvalidField("payments", "Separe as Ordens de Pagamento Banrisul em um lote próprio.")
        error.reference = getattr(invalid, "reference", getattr(invalid, "payer_reference", None))
        raise error
    tax_batch = _federal_tax_entry(payments[0]) or (tax_profile and isinstance(payments[0], _ACBR_TAX_PAYMENTS))
    if tax_cancellation and not (darj or _federal_tax_entry(payments[0])):
        raise _InvalidField("payments", "O cancelamento tributário exige GPS, DARF, DARF Simples ou DARJ com perfil explícito.")
    limit = 99999 if isinstance(payments[0], ConcessionPayment) or tax_batch or darj else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote comporta até {limit} pagamentos desta modalidade.")
    first_payment = (payments[0].original_payment if isinstance(
        payments[0], (BanrisulTransferReschedule, BanrisulOrderScheduleInstruction),
    ) else payments[0])
    company = _company_fields(remittance.company, allow_alphanumeric=isinstance(
        first_payment, (AccountPayment, BoletoPayment, PixTransferPayment, BanrisulOrderPayment),
    ))
    header = _record(
        _BANK, "00000", " " * 9, company, "BANRISUL".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "10701600", " " * 69,
    )
    if darj:
        details, batch_form, total = _acbr_darj_batch_details(
            payments, _BANK, mixed_message="Informe somente guias DARJ no lote Banrisul.",
            movement="999" if tax_cancellation else "000",
        )
        if tax_cancellation:
            for row, payment in zip(details, payments):
                if not (row[17:37].strip(" 0") or row[37:57].strip(" 0")):
                    error = _InvalidField("payer_reference", "Informe uma referência identificável da guia original.")
                    error.reference = payment.payer_reference
                    raise error
            _check_tax_cancellation_identities(details, payments, set(), set())
    elif concession_cancellation:
        details, total = _concession_cancellation_details(payments)
        batch_form = "11"
    elif transfer_cancellation and institution_batch:
        details, batch_form, total = _institution_payment_details(payments, generated_date=generated.date(), movement="999")
    elif transfer_rescheduling:
        details, batch_form, total = _transfer_rescheduling_details(payments, generated_date=generated.date())
    elif transfer_cancellation:
        details, batch_form, total = _transfer_cancellation_details(
            payments, generated_date=generated.date(), rich_entries=rich_entries,
        )
    elif boleto_cancellation:
        details, batch_form, total = _boleto_cancellation_details(payments)
    elif institution_batch:
        details, batch_form, total = _institution_payment_details(payments, generated_date=generated.date())
    elif order_maintenance:
        details, batch_form, total = _order_schedule_details(payments, generated_date=generated.date())
    elif order_payment is not None:
        details, batch_form, total = _order_payment_batch_details(payments, generated_date=generated.date())
    elif tax_batch:
        details, batch_form, total = (_acbr_tax_batch_details(
            payments, _BANK, mixed_message="Informe um único tipo de tributo por lote Banrisul."
        ) if tax_profile and not _federal_tax_entry(payments[0])
          else _tax_batch_details(payments, movement="999" if tax_cancellation else "000",
                                  allow_alphanumeric_cnpj=tax_profile))
        if tax_cancellation:
            _check_tax_cancellation_identities(details, payments, set(), set())
    else:
        tax_payment = next((payment for payment in payments if _federal_tax_entry(payment)), None)
        if tax_payment is not None:
            error = _InvalidField("payments", "Separe os tributos federais em um lote próprio.")
            error.reference = _tax_entry_reference(tax_payment)
            raise error

        def append_segment_c(records, _payment, sequence, index):
            if rich_entries[index] is not None:
                records = (records[0], _rich_ted_b(rich_entries[index], sequence + 1))
            return _append_acbr_supplier_segment_c(
                records, _BANK, sequence, prepared_segment_c[index][1],
            )

        details, batch_form, total = _account_or_boleto_details(
            payments, _regular_segments, _boleto, concession_bank=_BANK,
            pix_segments=partial(_pix_segments, generated_date=generated.date()),
            account_record_extension=append_segment_c,
        )
    if any(entry is not None for entry in cit_entries):
        a_indexes = tuple(index for index, row in enumerate(details) if row[13] == "A")
        if len(a_indexes) != len(payments):
            raise _InvalidField("payments", "O CIT exige um segmento A por pagamento.")
        for index, entry in zip(a_indexes, cit_entries):
            if entry is not None:
                row = details[index]
                if row[177:217] != " " * 40:
                    raise _InvalidField("transaction_identifier", "O campo de informação da TED já está ocupado.")
                details[index] = (row[:177] + _identifier(entry.transaction_identifier, 25, "transaction_identifier")
                                  + " " * 15 + row[217:])
    service = "23" if institution_batch else "22" if tax_batch or darj or batch_form == "11" else "20"
    version = "012" if tax_batch and _federal_tax_entry(payments[0]) else "107"
    batch = _record(
        _BANK, "00011C", service, batch_form, version + " ", company, " " * 70,
        "00000", " " * 35, "0" * 8, " " * 20,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build_payroll(remittance: PaymentRemittance | None, *, cancellation: bool = False,
                   original_agreement_code: str | None = None, last_file_sequence: int | None = None) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de folha Banrisul.")
    entries = remittance.payments
    if not isinstance(entries, tuple) or not entries:
        raise _InvalidField("payments", "Informe os pagamentos de folha em uma tupla.")
    payments, purposes, addresses = [], [], []
    for entry in entries:
        if not isinstance(entry, BanrisulPayrollPayment) or not isinstance(entry.payment, AccountPayment):
            raise _InvalidField("payments", "Informe pagamentos de folha Banrisul.")
        payment = entry.payment
        try:
            if entry.purpose not in (None, "01", "03", "08", "12", "13"):
                raise _InvalidField("purpose", "Informe finalidade salarial 01, 03, 08, 12 ou 13, ou omita.")
            if not isinstance(payment.beneficiary, Beneficiary) or not isinstance(payment.beneficiary.bank_account, BankAccount):
                raise _InvalidField("beneficiary", "Informe o favorecido e sua conta.")
            if payment.beneficiary.bank_account.bank_code != _BANK:
                raise _InvalidField("bank_code", "Informe conta interna Banrisul para folha.")
            if payment.clearing_house_code != "000" or payment.transfer_method is not None or payment.transfer_code is not None:
                raise _InvalidField("transfer_method", "Folha exige crédito interno com câmara 000, sem TED ou DOC.")
            address = None if entry.address is None else _acbr_supplier_segment_b_address(entry.address)
        except _InvalidField as error:
            error.reference = payment.reference
            raise
        payments.append(payment)
        purposes.append(entry.purpose or "  ")
        addresses.append(address)
    rows = _build(replace(remittance, payments=tuple(payments)), transfer_cancellation=cancellation,
                  original_agreement_code=original_agreement_code,
                  last_file_sequence=last_file_sequence).decode("ascii").splitlines()
    rows[1] = rows[1][:9] + "30" + rows[1][11:]
    index = 0
    for i, row in enumerate(rows):
        if row[7] == "3" and row[13] == "A":
            rows[i] = row[:224] + purposes[index] + row[226:]
            index += 1
        elif row[7] == "3" and row[13] == "B" and addresses[index - 1] is not None:
            rows[i] = row[:32] + "".join(addresses[index - 1]) + row[127:]
    return "\r\n".join((*rows, "")).encode("ascii")


class BanrisulPagForGenerator:
    """Gera um lote Banrisul de pagamentos, arrecadação ou tributos federais."""

    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *,
                         operations: tuple[str, ...] | None = None, darj_profile: str | None = None,
                         tax_profile: str | None = None,
                         original_agreement_code: str | None = None,
                         last_file_sequence: int | None = None) -> GenerationResult:
        """Reúne lotes BanriPag; operações de exclusão exigem convênio e NSA originais."""
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        try:
            remittances = _require_batch_remittances(remittances)
            actions = ("include",) * len(remittances) if operations is None else operations
            allowed = ("include", "payroll", "cancel_payroll", "cancel_concession", "cancel_transfer", "cancel_boleto", "cancel_tax", "maintain_order", "reschedule_transfer")
            if (not isinstance(actions, tuple) or len(actions) != len(remittances)
                    or any(action not in allowed for action in actions)):
                raise _InvalidField("operations", "Informe uma operação válida para cada lote.")
            if all(action in ("include", "payroll") for action in actions) and (
                    original_agreement_code is not None or last_file_sequence is not None):
                raise _InvalidField("operations", "Os parâmetros de cancelamento exigem ao menos um lote de exclusão.")
            darj_lots = tuple(bool(isinstance(remittance.payments, tuple) and remittance.payments
                                   and isinstance(remittance.payments[0], DarjPayment))
                              for remittance in remittances)
            if darj and not any(darj_lots):
                raise _InvalidField("darj_profile", "O perfil DARJ exige ao menos um lote DARJ.")
            if any(is_darj and action not in ("include", "cancel_tax") for is_darj, action in zip(darj_lots, actions)):
                raise _InvalidField("operations", "O perfil DARJ aceita somente inclusão ou exclusão tributária.")
            tax_lots = tuple(bool(isinstance(remittance.payments, tuple) and remittance.payments
                                  and (_federal_tax_entry(remittance.payments[0])
                                       or isinstance(remittance.payments[0], _ACBR_TAX_PAYMENTS)))
                             for remittance in remittances)
            if tax and not any(is_tax and action in ("include", "cancel_tax") for is_tax, action in zip(tax_lots, actions)):
                raise _InvalidField("tax_profile", "O perfil tributário exige ao menos um lote de inclusão ou exclusão de tributos.")
            header = None
            batches = []
            barcodes: set[str] = set()
            references: set[str] = set()
            bank_references: set[str] = set()
            tax_identities: set[str] = set()
            tax_bank_numbers: set[str] = set()
            order_references: set[str] = set()
            transfer_references: set[str] = set()
            credit_inclusion_references: set[str] = set()
            darj_inclusions: set[tuple[str, str, str, str]] = set()
            darj_cancellations: set[tuple[str, str, str, str]] = set()
            record_count = 2
            for remittance, action, is_darj, is_tax in zip(remittances, actions, darj_lots, tax_lots):
                rows = (_build_payroll(remittance, cancellation=action == "cancel_payroll",
                                       original_agreement_code=original_agreement_code,
                                       last_file_sequence=last_file_sequence) if action in ("payroll", "cancel_payroll") else _build(
                    remittance, concession_cancellation=action == "cancel_concession",
                    transfer_cancellation=action == "cancel_transfer", boleto_cancellation=action == "cancel_boleto",
                    tax_cancellation=action == "cancel_tax", order_maintenance=action == "maintain_order",
                    transfer_rescheduling=action == "reschedule_transfer",
                    original_agreement_code=original_agreement_code, last_file_sequence=last_file_sequence,
                    darj=bool(darj and is_darj), tax_profile=bool(tax and is_tax and action in ("include", "cancel_tax")),
                )).decode("ascii").splitlines()
                if header is None:
                    header = rows[0]
                elif rows[0] != header:
                    raise _InvalidField("remittances", "As remessas devem compartilhar o header de arquivo.")
                batch = rows[1:-1]
                if action == "cancel_boleto":
                    details = (row for row in batch if row[7] == "3" and row[13:17] == "J999")
                    for payment, detail in zip(remittance.payments, details):
                        try:
                            _check_boleto_cancellation_identity(detail, barcodes, references, bank_references)
                        except _InvalidField as error:
                            error.reference = payment.payer_reference
                            raise
                if action == "cancel_tax":
                    details = tuple(row for row in batch if row[7] == "3" and row[13:17] == "N999")
                    _check_tax_cancellation_identities(details, remittance.payments, tax_identities, tax_bank_numbers)
                if is_darj and action in ("include", "cancel_tax"):
                    own, opposite = ((darj_inclusions, darj_cancellations) if action == "include"
                                     else (darj_cancellations, darj_inclusions))
                    for row in batch:
                        if row[7] != "3" or row[13] != "N":
                            continue
                        for field, value in (("payer_reference", row[17:37]), ("our_number", row[37:57])):
                            value = value.strip()
                            if value.strip("0"):
                                identity = (field, value, row[87:110], row[118:156])
                                if identity in opposite:
                                    raise _InvalidField(field, "A mesma guia DARJ consta em inclusão e exclusão no arquivo.")
                                own.add(identity)
                if action == "include" and batch[0][9:13] == "2001":
                    for row in batch:
                        if row[7] == "3" and row[13:17] == "A000":
                            key = row[73:93]
                            if key in transfer_references:
                                raise _InvalidField("reference", "Referência repetida entre inclusão e alteração de crédito.")
                            credit_inclusion_references.add(key)
                if action == "reschedule_transfer":
                    for entry in remittance.payments:
                        key = _identifier(entry.original_payment.reference, 20, "reference")
                        if key in transfer_references or key in credit_inclusion_references:
                            raise _InvalidField("reference", "Referência repetida entre lotes de inclusão ou alteração de crédito.")
                        transfer_references.add(key)
                if action == "maintain_order":
                    for entry in remittance.payments:
                        key = _identifier(entry.original_payment.reference, 20, "reference")
                        if key in order_references:
                            raise _InvalidField("reference", "Referência de OP repetida entre lotes de manutenção.")
                        order_references.add(key)
                record_count += len(batch)
                if record_count > _MAX_FILE_RECORDS:
                    raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
                batches.append(batch)
            return GenerationResult(content=_assemble_batches(_BANK, header, batches, "000000" + " " * 205))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll(self, remittance: PaymentRemittance | None) -> GenerationResult:
        """Gera lote salarial com finalidade complementar opcional."""
        try:
            return GenerationResult(content=_build_payroll(remittance))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                      last_file_sequence: int) -> GenerationResult:
        """Gera exclusões de folha com os dados originais do empregado."""
        try:
            return GenerationResult(content=_build_payroll(
                remittance, cancellation=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate(self, remittance: PaymentRemittance | None, *, darj_profile: str | None = None,
                 tax_profile: str | None = None) -> GenerationResult:
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if darj and tax:
            return GenerationResult(errors=(Diagnostic("invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile"),))
        try:
            return GenerationResult(content=_build(remittance, darj=darj, tax_profile=tax))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_order_maintenance(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                   last_file_sequence: int) -> GenerationResult:
        """Gera alteração de data ou exclusão de OP BanriPag."""
        try:
            return GenerationResult(content=_build(
                remittance, order_maintenance=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_concession_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                         last_file_sequence: int) -> GenerationResult:
        """Gera exclusões BanriPag O com movimento 9 e instrução 99."""
        try:
            return GenerationResult(content=_build(
                remittance, concession_cancellation=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_tax_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                  last_file_sequence: int, tax_profile: str | None = None,
                                  darj_profile: str | None = None) -> GenerationResult:
        """Gera exclusões N de guias agendadas; DARJ exige perfil explícito."""
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if darj and tax:
            return GenerationResult(errors=(Diagnostic("invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile"),))
        try:
            return GenerationResult(content=_build(
                remittance, tax_cancellation=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence, tax_profile=tax, darj=darj,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_transfer_rescheduling(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                       last_file_sequence: int) -> GenerationResult:
        """Altera a data de créditos internos BanriPag por A/B 519."""
        try:
            return GenerationResult(content=_build(
                remittance, transfer_rescheduling=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_transfer_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                       last_file_sequence: int) -> GenerationResult:
        """Gera exclusões BanriPag A/B de crédito em conta, TED, DOC ou Pix."""
        try:
            return GenerationResult(content=_build(
                remittance, transfer_cancellation=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_boleto_cancellation(self, remittance: PaymentRemittance | None, *, original_agreement_code: str,
                                     last_file_sequence: int) -> GenerationResult:
        """Gera exclusões BanriPag J/J52 de boletos convencionais."""
        try:
            return GenerationResult(content=_build(
                remittance, boleto_cancellation=True, original_agreement_code=original_agreement_code,
                last_file_sequence=last_file_sequence,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
