"""Remessa Sicoob CNAB 240 para pagamentos em conta, boletos, arrecadação, FGTS e tributos."""

from dataclasses import replace
from datetime import datetime
from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _require_account_representation, _require_batch_remittances, _tax_id, _tax_id_alphanumeric, _text,
    _transfer,
)
from ._cnab240_boleto import (
    _account_or_boleto_details, _append_j53, _boleto_segments, _conventional_boleto, _our_number, _payer_reference,
    _preflight_dda, _validate_dda_flag,
)
from ._cnab240_batch_address import _batch_address_fields
from ._account_return import aligned_identifier
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_federal_tax import (
    _ACBR_TAX_PAYMENTS, _FEDERAL_TAX_PAYMENTS, _GPS_CONTRIBUTOR_CODES, _acbr_tax_batch_details, _federal_tax_batch_details,
    _require_acbr_tax_payments, _resolve_acbr_federal_tax_compatibility,
)
from ._cnab240_fgts import _FGTS_AGREEMENT_BY_REVENUE, _fgts_collection_barcode, _fgts_w1_segment
from ._cnab240_supplier import (
    _acbr_supplier_segment_b_optional_text, _acbr_supplier_segment_b_record, _append_acbr_supplier_segment_c, _concession_segment,
    _preflight_acbr_supplier_details, _prepare_acbr_supplier_segment_c,
)
from ._pix import (
    _STATIC_KEY_WITH_ALPHANUMERIC_CNPJ, _pix_address_kind, _pix_registration, _transfer_b_fields,
    _transfer_txid_message_fields,
)
from ._tax_return import valid_numeric_registration
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AcbrSupplierSegmentCPayment, AccountPayment, BankAccount, Beneficiary,
    BoletoPayment, Company, ConcessionPayment, DarfContributorPayment, DarfPayment,
    DarfSimplesPayment, DarjPayment, FGTSPayment, GpsPayment, PaymentRemittance, PixTransferPayment, PostalAddress,
    SicoobAccountMessagePayment, SicoobSiapePayrollPayment,
)


_BANK = "756"


def _account_message(entry: SicoobAccountMessagePayment) -> object:
    """Valida a mensagem e devolve o pagamento com seus complementos."""
    base = entry.payment
    if isinstance(base, AcbrSupplierSegmentCPayment):
        base = base.payment
    if isinstance(base, AcbrSupplierSegmentBPayment):
        base = base.payment
    if not isinstance(base, AccountPayment):
        raise _InvalidField("payment", "A mensagem Sicoob exige pagamento convencional em conta.")
    _identifier(entry.message, 40, "message")
    return entry.payment


def _with_account_message(a: str, message: str) -> str:
    return a[:177] + _identifier(message, 40, "message") + a[217:]


class _SicoobRichBLayout:
    bank = _BANK

    @staticmethod
    def acbr_supplier_segment_b_tail(segment: AcbrSupplierSegmentB, form: str, government_unit: str) -> str:
        if segment.beneficiary_notice not in ("0", "2", "5", "6", "7"):
            raise _InvalidField("beneficiary_notice", "Informe um código de aviso Sicoob válido.")
        if government_unit != "000000":
            raise _InvalidField("government_unit_code", "A unidade centralizadora é exclusiva do SIAPE.")
        if segment.ispb is not None:
            raise _InvalidField("ispb", "O segmento B convencional Sicoob reserva o campo ISPB.")
        return segment.beneficiary_notice + government_unit + " " * 8


def _supplier_b_layout(value: str) -> str:
    if value not in ("acbr_compatibility", "sicoob_g101"):
        raise _InvalidField("supplier_b_layout", "Informe acbr_compatibility ou sicoob_g101 para o segmento B.")
    return value


def _rich_supplier_b(entry: AcbrSupplierSegmentBPayment, sequence: int, form: str,
                     supplier_b_layout: str) -> tuple[str, ...]:
    payment = entry.payment
    if not isinstance(payment, AccountPayment) or not isinstance(payment.beneficiary, Beneficiary):
        raise _InvalidField("payment", "Informe um pagamento em conta com favorecido identificado.")
    if (not isinstance(entry.segments_b, tuple) or not entry.segments_b
            or not all(isinstance(segment, AcbrSupplierSegmentB) for segment in entry.segments_b)):
        raise _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B de fornecedor Sicoob.")
    records = []
    for segment in entry.segments_b:
        if _registration_alphanumeric(segment.tax_id) != _registration_alphanumeric(payment.beneficiary.tax_id):
            raise _InvalidField("tax_id", "O documento do segmento B deve corresponder ao favorecido.")
        if segment.due_date is None:
            raise _InvalidField("due_date", "Informe o vencimento do documento no segmento B.")
        if isinstance(segment.address, PostalAddress):
            number = segment.address.number
            if number != "" and (not isinstance(number, str) or not number.isascii() or not number.isdigit()):
                raise _InvalidField("address.number", "Informe somente dígitos no número do endereço.")
        if supplier_b_layout == "sicoob_g101":
            if not isinstance(segment.address, PostalAddress):
                raise _InvalidField("address", "Informe o endereço do segmento B Sicoob.")
            street = _acbr_supplier_segment_b_optional_text(segment.address.street, 35, "address.street")
            city = _acbr_supplier_segment_b_optional_text(segment.address.city, 15, "address.city")
            validated_segment = replace(segment, address=replace(segment.address, street="", city=""))
        else:
            validated_segment = segment
        record = _acbr_supplier_segment_b_record(
            validated_segment, sequence + len(records), _SicoobRichBLayout(), form,
            registration_fn=_registration_alphanumeric,
        )
        if supplier_b_layout == "sicoob_g101":
            record = record[:32] + street + record[62:97] + city + record[117:]
        records.append(record)
    return tuple(records)


def _account_fields(account: BankAccount, *, allow_blank_branch_digit: bool = False) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    combined_digit = account.branch_account_digit
    return _account(
        account, None if combined_digit == " " else combined_digit,
        allow_blank_branch_digit=allow_blank_branch_digit,
    )


def _company_fields(company: Company) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    _require_account_representation(company.bank_account, allowed_types=(None, "01"))
    if company.bank_account.bank_code != _BANK:
        raise _InvalidField("bank_code", "Informe uma conta de origem Sicoob (756).")
    return "".join((
        _registration_alphanumeric(company.tax_id), _digits(company.agreement_code, 20, "agreement_code"),
        account, _text(company.name, 30, "name"),
    ))


def _pix_b(payment: PixTransferPayment, account: BankAccount, sequence: int) -> str:
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "O Pix Sicoob não representa um número de conta de pagamento separado.")
    for field in ("bank_code", "branch_number", "account_number"):
        if int(getattr(account, field)) == 0:
            raise _InvalidField(field, "Informe os dados bancários do favorecido.")
    _digits(account.account_digit, 1, "account_digit", exact=True)
    if account.account_type not in ("01", "02", "03"):
        raise _InvalidField("account_type", "Informe conta corrente (01), de pagamento (02) ou poupança (03).")
    registration = _pix_registration(payment.beneficiary.tax_id)
    if not registration[1:].strip("0"):
        raise _InvalidField("tax_id", "Informe o CPF ou CNPJ do favorecido.")
    if payment.message != "":
        raise _InvalidField("message", "O Sicoob reserva a área de mensagem em branco no Pix.")
    if payment.pix_key is None:
        if payment.ispb is not None:
            raise _InvalidField("ispb", "O Pix por dados bancários Sicoob não aceita ISPB.")
        fields = (
            "B05 " + registration
            + _transfer_txid_message_fields(payment, txid_width=35, message_width=60, allow_txid=True)
            + account.account_type + " " * 97
        )
    else:
        fields = _transfer_b_fields(payment, registration, static_keys=_STATIC_KEY_WITH_ALPHANUMERIC_CNPJ,
                                    reserved_width=35, message_width=60, key_width=99, allow_txid=True)
    return _record(_BANK, "00013", f"{sequence:05d}", fields, "000000", " " * 8)


def _conventional_transfer_fields(
    payment: AccountPayment, destination: str, account: BankAccount, *, company_registration: str | None,
) -> tuple[str, str, str]:
    if account.account_type not in (None, "01", "03"):
        raise _InvalidField("account_type", "Informe conta corrente (None ou 01) ou poupança Sicoob (03).")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "A transferência convencional Sicoob não aceita conta de pagamento.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A transferência convencional Sicoob não aceita ISPB.")
    form, doc, ted = _transfer(payment, destination, _BANK)
    if account.account_type == "03":
        if destination == _BANK:
            if payment.clearing_house_code != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito em poupança Sicoob.")
            return "05", doc, ted
        if payment.transfer_method != "TED":
            raise _InvalidField("account_type", "Para poupança externa informe TED.")
    if form == "01" and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
    if payment.transfer_method == "TED":
        if destination == "000":
            raise _InvalidField("bank_code", "Informe um banco COMPE externo para TED.")
        beneficiary_registration = _registration_alphanumeric(payment.beneficiary.tax_id)
        return ("43" if beneficiary_registration == company_registration else "41"), doc, ted
    return form, doc, ted


def _segments(
    payment: AccountPayment | PixTransferPayment, sequence: int, *, company_registration: str | None = None,
) -> tuple[str, str, str, int]:
    if isinstance(payment, AccountPayment) and payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "O complemento exclusivo do BB não se aplica ao Sicoob.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        if isinstance(payment, PixTransferPayment):
            raise _InvalidField("bank_account", "Informe o favorecido com os dados da conta para o Pix Sicoob.")
        raise _InvalidField("beneficiary", "Informe o favorecido.")
    account = _account_fields(beneficiary.bank_account, allow_blank_branch_digit=True)
    destination = _digits(beneficiary.bank_account.bank_code, 3, "bank_code", exact=True)
    if isinstance(payment, PixTransferPayment):
        identification = _pix_b(payment, beneficiary.bank_account, sequence + 1)
        form, chamber, doc, ted = "45", "009", "  ", "00000"
        information = " " * 38 + beneficiary.bank_account.account_type
    else:
        form, doc, ted = _conventional_transfer_fields(
            payment, destination, beneficiary.bank_account, company_registration=company_registration,
        )
        chamber = payment.clearing_house_code
        information = " " * 40
    cents = _cents(payment.amount)
    detail = _record(
        _BANK, "00013", f"{sequence:05d}", "A000", chamber, destination, account,
        _text(beneficiary.name, 30, "name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, information, doc, ted,
        "PP   " if isinstance(payment, AccountPayment) and payment.transfer_method == "TED"
        and beneficiary.bank_account.account_type == "03" else " " * 5, "0", " " * 10,
    )
    if isinstance(payment, AccountPayment):
        identification = _record(
            _BANK, "00013", f"{sequence + 1:05d}", "B   ", _registration_alphanumeric(beneficiary.tax_id),
            " " * 30, "00000", " " * 50, "0" * 8, "  ", "0" * 83, " " * 15, "0" * 7, " " * 8,
        )
    return detail, identification, form, cents


def _boleto(payment: BoletoPayment, sequence: int, *, company: Company, dda: bool) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        records, form, cents = _conventional_boleto(payment, sequence, _BANK, j52_movement="01",
                                                    tax_id_formatter=_tax_id_alphanumeric)
        _append_j53(records, payment, sequence, _BANK, company, dda, tax_id_formatter=_tax_id_alphanumeric)
        return records, form, cents
    _pix_address_kind(payment.pix_key, allow_https=True)
    txid = payment.pix_txid
    if txid is None or (isinstance(txid, str) and txid.strip() == "***"):
        raise _InvalidField("pix_txid", "Informe o TXID da cobrança Pix.")
    if payment.barcode == "0" * 44:
        raise _InvalidField("barcode", "Informe o código de barras da cobrança Pix.")
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "Omita o sacador/avalista no J52-Pix.")
    records, cents = _boleto_segments(
        payment, sequence, _BANK, j52_movement="01",
        payer_reference_formatter=_payer_reference, our_number_formatter=_our_number,
        tax_id_formatter=_tax_id_alphanumeric,
    )
    if payment.payment_amount != payment.title_amount - payment.discount + payment.addition:
        raise _InvalidField("payment_amount", "Informe o valor nominal menos o desconto mais o acréscimo.")
    return records, "47", cents


def _gps_registration(payment: GpsPayment, *, allow_alphanumeric_cnpj: bool = False) -> None:
    kind = payment.contributor_type
    if not isinstance(kind, str) or kind not in _GPS_CONTRIBUTOR_CODES:
        raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para a GPS Sicoob.")
    if kind not in ("CPF", "CNPJ"):
        document = _digits(payment.contributor_id, 14, "contributor_id")
        if not document.strip("0"):
            raise _InvalidField("contributor_id", "Informe uma identificação de contribuinte diferente de zero.")
        return
    cpf = kind == "CPF"
    if (allow_alphanumeric_cnpj and not cpf and isinstance(payment.contributor_id, str)
            and any(char.isalpha() for char in payment.contributor_id)):
        _tax_id_alphanumeric(payment.contributor_id, "contributor_id")
        return
    document = _digits(payment.contributor_id, 11 if cpf else 14, "contributor_id", exact=True)
    if not valid_numeric_registration(document.zfill(14), cpf=cpf):
        raise _InvalidField("contributor_id", "Informe um CPF ou CNPJ válido.")


def _tax_profile(payment: GpsPayment | DarfPayment | DarfSimplesPayment, *,
                 contributor_override: tuple[str, str] | None = None,
                 allow_alphanumeric_cnpj: bool = False) -> tuple[str, str]:
    if isinstance(payment, GpsPayment):
        _gps_registration(payment, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
        competence = _digits(payment.competence, 6, "competence", exact=True)
        if competence[2:] == "0000":
            raise _InvalidField("competence", "Informe um ano válido para a competência da GPS.")
        revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
        if revenue == "0000":
            raise _InvalidField("revenue_code", "Informe o código da receita da GPS.")
        return "17", revenue

    if contributor_override is None:
        alpha = (allow_alphanumeric_cnpj and isinstance(payment.taxpayer_tax_id, str)
                 and any(char.isalpha() for char in payment.taxpayer_tax_id))
        document = (_tax_id_alphanumeric(payment.taxpayer_tax_id, "taxpayer_tax_id") if alpha
                    else _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id"))
        if not alpha and not valid_numeric_registration(document, cpf=len(payment.taxpayer_tax_id) == 11):
            raise _InvalidField("taxpayer_tax_id", "Informe um CPF ou CNPJ válido.")
    if isinstance(payment, DarfSimplesPayment):
        if payment.due_date is not None:
            raise _InvalidField("due_date", "O DARF Simples N3 do Sicoob não possui campo de vencimento.")
        return "18", "6106"

    revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
    if revenue in ("0000", "6106"):
        raise _InvalidField("revenue_code", "Informe o código da receita de DARF normal.")
    return "16", revenue


def _tax_identifier(value: str, field: str) -> str:
    return " " * 20 if value == "" else _identifier(value, 20, field)


def _tax_batch_details(payments, *, allow_alphanumeric_cnpj: bool = False) -> tuple[list[str], str, int]:
    return _federal_tax_batch_details(
        payments, _BANK, partial(_tax_profile, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj), _tax_identifier,
        mixed_message="Informe um único tipo de tributo por lote Sicoob.", allow_darf_contributor=True,
        allow_alphanumeric_cnpj=allow_alphanumeric_cnpj,
    )


def _fgts_segments(payment: FGTSPayment, sequence: int) -> tuple[tuple[str, str], int]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code")
    agreement = _FGTS_AGREEMENT_BY_REVENUE.get(revenue)
    if agreement is None:
        raise _InvalidField("revenue_code", "Informe uma receita FGTS contratada para a remessa Sicoob.")
    barcode = _fgts_collection_barcode(payment, agreement)
    concession = ConcessionPayment(
        barcode, "FGTS", payment.due_date, payment.payment_date,
        payment.payment_amount, payment.payer_reference, payment.our_number,
    )
    detail, cents = _concession_segment(concession, sequence, _BANK)
    detail = detail[:61] + " " * 30 + detail[91:]
    return (detail, _fgts_w1_segment(payment, sequence + 1, _BANK)), cents


def _fgts_batch_details(payments) -> tuple[list[str], str, int]:
    details = []
    total = 0
    for payment in payments:
        reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
        try:
            if not isinstance(payment, FGTSPayment):
                raise _InvalidField("payments", "Separe as guias FGTS em um lote próprio.")
            records, cents = _fgts_segments(payment, len(details) + 1)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        total += cents
    return details, "11", total


def _payroll_name(value: str) -> str:
    name = _text(value, 40, "payroll_name")
    if not aligned_identifier(name):
        raise _InvalidField("payroll_name", "Informe um nome de folha identificável e alinhado à esquerda.")
    return name


def _siape_fields(entry: SicoobSiapePayrollPayment) -> str:
    values = ((entry.agency_code, 5, "agency_code"), (entry.uapg, 9, "uapg"),
              (entry.management_unit, 6, "management_unit"))
    for value, width, field in values:
        if not isinstance(value, str) or len(value) != width or not value.isascii() or not value.isalnum():
            raise _InvalidField(field, f"Informe exatamente {width} caracteres alfanuméricos ASCII.")
    if entry.functional_status not in (None, "1", "2", "3", "4", "5", "6"):
        raise _InvalidField("functional_status", "Informe a situação funcional entre 1 e 6, ou omita-a.")
    return "".join(value for value, _, _ in values) + " " * 18 + (entry.functional_status or " ") + " "


def _payroll_details(payments: tuple[object, ...]) -> tuple[list[str], int]:
    details: list[str] = []
    total = 0
    for entry in payments:
        payment = entry.payment if isinstance(entry, (SicoobSiapePayrollPayment, SicoobAccountMessagePayment)) else entry
        reference = getattr(payment, "reference", getattr(payment, "payer_reference", None))
        try:
            if not isinstance(payment, AccountPayment):
                raise _InvalidField("payments", "A folha Sicoob aceita somente pagamentos em conta.")
            if payment.ispb is not None:
                raise _InvalidField("ispb", "A folha Sicoob não admite ISPB.")
            if payment.bb_conventional_b is not False:
                raise _InvalidField("bb_conventional_b", "A folha Sicoob não admite o complemento exclusivo do BB.")
            a, b, form, cents = _segments(payment, len(details) + 1)
            if form != "01":
                raise _InvalidField("transfer_method", "A folha Sicoob aceita somente crédito interno.")
            if isinstance(entry, SicoobSiapePayrollPayment):
                a = a[:177] + _siape_fields(entry) + a[217:]
            elif isinstance(entry, SicoobAccountMessagePayment):
                a = _with_account_message(a, entry.message)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((a, b))
        total += cents
    return details, total


def _build_payroll(remittance: PaymentRemittance | None, payroll_name: str, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "Selecione o ambiente de teste no canal do Sicoob.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    if len(payments) > 49999:
        raise _InvalidField("payments", "O lote de folha comporta até 49999 pagamentos.")
    _validate_dda_flag(dda)
    if dda:
        raise _InvalidField("dda", "A folha Sicoob não admite vínculo DDA.")
    company = _company_fields(remittance.company)
    name = _payroll_name(payroll_name)
    header = _record(
        _BANK, "00000", " " * 9, company, "SICOOB".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08701600", " " * 69,
    )
    details, total = _payroll_details(payments)
    batch = _record(
        _BANK, "00011C", "30", "01", "045", " ", company,
        name, " " * 30, "00000", " " * 35, "00000000", "  ", "01", " " * 16,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build(remittance: PaymentRemittance | None, dda: bool, *, tax_profile: bool = False,
           supplier_b_layout: str = "acbr_compatibility") -> bytes:
    _supplier_b_layout(supplier_b_layout)
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "Selecione o ambiente de teste no canal do Sicoob.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe um lote com pelo menos um pagamento.")
    message_entries = tuple(entry if isinstance(entry, SicoobAccountMessagePayment) else None for entry in payments)
    payments = tuple(_account_message(entry) if isinstance(entry, SicoobAccountMessagePayment) else entry
                     for entry in payments)
    if tax_profile:
        if dda:
            raise _InvalidField("dda", "O perfil tributário ACBr não aceita DDA.")
        _require_acbr_tax_payments(
            tuple(payment.payment if type(payment) is DarfContributorPayment else payment for payment in payments),
            mixed_message="Informe um único tipo de tributo por lote Sicoob.",
        )
    prepared_segment_c = _prepare_acbr_supplier_segment_c(payments, name="Sicoob", supported=True)
    rich_b_entries = tuple(payment if isinstance(payment, AcbrSupplierSegmentBPayment) else None
                           for payment, _retentions in prepared_segment_c)
    for entry in rich_b_entries:
        if entry is not None and not isinstance(entry.payment, AccountPayment):
            raise _InvalidField("payment", "O segmento B de fornecedor exige um pagamento em conta.")
        if entry is not None and (not isinstance(entry.segments_b, tuple) or not entry.segments_b
                                  or not all(isinstance(segment, AcbrSupplierSegmentB) for segment in entry.segments_b)):
            error = _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B de fornecedor Sicoob.")
            error.reference = entry.payment.reference
            raise error
    _preflight_acbr_supplier_details(tuple(
        (entry.payment, entry.segments_b, retentions) if isinstance(entry, AcbrSupplierSegmentBPayment)
        else (entry, None, retentions)
        for entry, retentions in prepared_segment_c
    ))
    payments = tuple(payment.payment if isinstance(payment, AcbrSupplierSegmentBPayment) else payment
                     for payment, _retentions in prepared_segment_c)
    fgts_batch = isinstance(payments[0], FGTSPayment)
    tax_batch = (type(payments[0]) is DarfContributorPayment
                 or isinstance(payments[0], _ACBR_TAX_PAYMENTS if tax_profile else _FEDERAL_TAX_PAYMENTS))
    limit = 49999 if fgts_batch else 99999 if tax_batch or isinstance(payments[0], ConcessionPayment) else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote comporta até {limit} pagamentos desta modalidade.")
    _preflight_dda(payments, dda)
    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "SICOOB".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08701600", " " * 69,
    )
    if fgts_batch:
        details, batch_form, total = _fgts_batch_details(payments)
    else:
        fgts = next((payment for payment in payments if isinstance(payment, FGTSPayment)), None)
        if fgts is not None:
            error = _InvalidField("payments", "Separe as guias FGTS em um lote próprio.")
            error.reference = fgts.payer_reference
            raise error
    if tax_batch:
        details, batch_form, total = (_acbr_tax_batch_details(
            payments, _BANK, mixed_message="Informe um único tipo de tributo por lote Sicoob."
        ) if tax_profile and type(payments[0]) is not DarfContributorPayment and not isinstance(payments[0], _FEDERAL_TAX_PAYMENTS) else _tax_batch_details(payments, allow_alphanumeric_cnpj=tax_profile))
    elif not fgts_batch:
        serialize_boleto = partial(_boleto, company=remittance.company, dda=dda)
        supplier_segments = partial(_segments, company_registration=_registration_alphanumeric(remittance.company.tax_id))

        def append_segment_c(records, _payment, sequence, index):
            if message_entries[index] is not None:
                records = (_with_account_message(records[0], message_entries[index].message), *records[1:])
            rich_b = rich_b_entries[index]
            if rich_b is not None:
                records = (records[0], *_rich_supplier_b(rich_b, sequence + 1, "", supplier_b_layout))
            elif supplier_b_layout == "sicoob_g101":
                b = records[1]
                records = (records[0], b[:32] + b[32:62] + " " * 5 + b[62:97] + b[97:112] + b[117:])
            return _append_acbr_supplier_segment_c(
                records, _BANK, sequence, prepared_segment_c[index][1],
            )

        details, batch_form, total = _account_or_boleto_details(
            payments, supplier_segments, serialize_boleto, concession_bank=_BANK, pix_segments=supplier_segments,
            account_record_extension=append_segment_c,
        )
    if fgts_batch or tax_batch or batch_form == "11":
        service, version = "22", "012"
    else:
        service, version = "20", "040" if isinstance(payments[0], BoletoPayment) else "045"
    debit = "  " if batch_form in ("30", "31", "47") else "01"
    batch = _record(
        _BANK, "00011C", service, batch_form, version, " ", company,
        " " * 70, "00000", " " * 35, "00000000", "  ", debit, " " * 16,
    )
    if tax_batch:
        return _finish_transfer_file(_BANK, header, batch, details, total, batch_reserved=" " * 199)
    return _finish_transfer_file(_BANK, header, batch, details, total)


def _build_acbr_darj(remittance: PaymentRemittance | None, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "Selecione o ambiente de teste no canal do Sicoob.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    _validate_dda_flag(dda)
    if dda:
        raise _InvalidField("dda", "O perfil DARJ ACBr não aceita vínculo DDA.")
    payments = _require_acbr_darj_payments(
        remittance.payments, mixed_message="DARJ exige um lote exclusivo no Sicoob.",
    )
    company = _company_fields(remittance.company)
    header = _record(
        _BANK, "00000", " " * 9, company, "SICOOB".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "08701600", " " * 69,
    )
    details, batch_form, total = _acbr_darj_batch_details(
        payments, _BANK, mixed_message="DARJ exige um lote exclusivo no Sicoob.",
    )
    batch = _record(
        _BANK, "00011C", "22", batch_form, "012", " ", company,
        " " * 70, "00000", " " * 35, "00000000", "  ", "01", " " * 16,
    )
    return _finish_transfer_file(_BANK, header, batch, details, total, batch_reserved=" " * 199)


def _batch_header_options(row: str, message: str | None, address: PostalAddress | None,
                          payment_indicator: str | None = None) -> str:
    if row[9:11] == "30" and message is not None:
        raise _InvalidField("batch_message", "O nome obrigatório da folha não pode ser substituído por mensagem.")
    message_field = row[102:142] if message is None else (" " * 40 if message == "" else _text(message, 40, "batch_message"))
    address_field = row[142:222] if address is None else _batch_address_fields(address)
    indicator = row[222:224]
    if payment_indicator is not None:
        if payment_indicator not in ("01", "02", "03"):
            raise _InvalidField("payment_indicator", "Informe 01, 02 ou 03 para a forma de pagamento.")
        if row[9:11] not in ("20", "22", "30") or row[11:13] in ("30", "31", "47"):
            raise _InvalidField("payment_indicator", "A modalidade não possui campo P014 para forma de pagamento.")
        indicator = payment_indicator
    return row[:102] + message_field + address_field + indicator + row[224:]


def _with_batch_header_options(content: bytes, message: str | None, address: PostalAddress | None,
                               payment_indicator: str | None = None) -> bytes:
    if message is None and address is None and payment_indicator is None:
        return content
    rows = content.decode("ascii").split("\r\n")
    rows[1] = _batch_header_options(rows[1], message, address, payment_indicator)
    return "\r\n".join(rows).encode("ascii")


def _build_batches(remittances: tuple[PaymentRemittance, ...], *, dda: bool, darj_profile: bool,
                   tax_profile: bool = False, payroll_names: dict[int, str] | None = None,
                   batch_messages: tuple[str | None, ...] | None = None,
                   company_addresses: tuple[PostalAddress | None, ...] | None = None,
                   payment_indicators: tuple[str | None, ...] | None = None,
                   supplier_b_layout: str = "acbr_compatibility") -> bytes:
    _supplier_b_layout(supplier_b_layout)
    remittances = _require_batch_remittances(remittances)
    if payroll_names is None:
        payroll_names = {}
    if (not isinstance(payroll_names, dict)
            or any(type(index) is not int or not 1 <= index <= len(remittances) for index in payroll_names)):
        raise _InvalidField("payroll_names", "Informe nomes de folha por número de lote existente, a partir de 1.")
    for values, field in ((batch_messages, "batch_messages"), (company_addresses, "company_addresses"),
                          (payment_indicators, "payment_indicators")):
        if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
            raise _InvalidField(field, "Informe uma entrada por lote.")
    def is_darj(remittance):
        return bool(isinstance(remittance.payments, tuple) and remittance.payments
                    and isinstance(remittance.payments[0], DarjPayment))

    if darj_profile and not any(is_darj(remittance) and index not in payroll_names
                                for index, remittance in enumerate(remittances, 1)):
        raise _InvalidField("darj_profile", "O perfil DARJ exige ao menos um lote tributário.")
    def is_tax(remittance):
        return bool(isinstance(remittance.payments, tuple) and remittance.payments
                    and (type(remittance.payments[0]) is DarfContributorPayment
                         or isinstance(remittance.payments[0], _ACBR_TAX_PAYMENTS)))

    if tax_profile and not any(is_tax(remittance) and index not in payroll_names
                               for index, remittance in enumerate(remittances, 1)):
        raise _InvalidField("tax_profile", "O perfil tributário exige ao menos um lote de tributos.")
    files = [(_build_payroll(remittance, payroll_names[index], dda) if index in payroll_names
              else _build_acbr_darj(remittance, dda) if darj_profile and is_darj(remittance)
              else _build(remittance, dda, tax_profile=bool(tax_profile and is_tax(remittance)),
                          supplier_b_layout=supplier_b_layout))
             .decode("ascii").splitlines() for index, remittance in enumerate(remittances, 1)]
    for index, rows in enumerate(files):
        message = None if batch_messages is None else batch_messages[index]
        address = None if company_addresses is None else company_addresses[index]
        indicator = None if payment_indicators is None else payment_indicators[index]
        rows[1] = _batch_header_options(rows[1], message, address, indicator)
    header = files[0][0]
    if any(rows[0] != header for rows in files[1:]):
        raise _InvalidField("remittances", "As remessas multilote devem usar o mesmo header de arquivo.")
    return _assemble_batches(_BANK, header, [rows[1:-1] for rows in files], "000000" + " " * 205)


class SicoobPagForGenerator:
    """Gera um lote Sicoob em conta, boletos, arrecadação, FGTS (O/W1) ou tributos."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False, darj_profile: str | None = None,
        tax_profile: str | None = None, batch_message: str | None = None,
        company_address: PostalAddress | None = None, payment_indicator: str | None = None,
        supplier_b_layout: str = "acbr_compatibility",
    ) -> GenerationResult:
        profile = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(profile, Diagnostic):
            return GenerationResult(errors=(profile,))
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if profile and tax:
            return GenerationResult(errors=(Diagnostic("invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile"),))
        try:
            _supplier_b_layout(supplier_b_layout)
            content = _build_acbr_darj(remittance, dda) if profile else _build(
                remittance, dda, tax_profile=tax, supplier_b_layout=supplier_b_layout)
            return GenerationResult(content=_with_batch_header_options(content, batch_message, company_address,
                                                                        payment_indicator))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll(
        self, remittance: PaymentRemittance | None, *, payroll_name: str, dda: bool = False,
        company_address: PostalAddress | None = None, payment_indicator: str | None = None,
    ) -> GenerationResult:
        """Gera uma folha exclusiva Sicoob em ``C/30/01/045``."""
        try:
            content = _build_payroll(remittance, payroll_name, dda)
            return GenerationResult(content=_with_batch_header_options(content, None, company_address,
                                                                        payment_indicator))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, dda: bool = False, darj_profile: str | None = None,
        payroll_names: dict[int, str] | None = None, tax_profile: str | None = None,
        batch_messages: tuple[str | None, ...] | None = None,
        company_addresses: tuple[PostalAddress | None, ...] | None = None,
        payment_indicators: tuple[str | None, ...] | None = None,
        supplier_b_layout: str = "acbr_compatibility",
    ) -> GenerationResult:
        """Gera um arquivo Sicoob com lotes independentes de contexto comum."""
        profile = _resolve_acbr_darj_compatibility(darj_profile)
        if isinstance(profile, Diagnostic):
            return GenerationResult(errors=(profile,))
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        try:
            return GenerationResult(content=_build_batches(remittances, dda=dda, darj_profile=profile,
                                                           payroll_names=payroll_names, tax_profile=tax,
                                                           batch_messages=batch_messages, company_addresses=company_addresses,
                                                           payment_indicators=payment_indicators,
                                                           supplier_b_layout=supplier_b_layout))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
