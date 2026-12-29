"""Remessa Bradesco Multipag CNAB 240, arquivo 089 e lotes 045, 040 ou 012."""

from datetime import datetime
from functools import partial

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric, _tax_id,
    _tax_id_alphanumeric, _text,
    _transfer, _unique_schedule_number,
    _require_account_representation, _require_batch_remittances, _zero_padded_reference,
)
from ._cnab240_acbr_vehicle_tax import _VEHICLE_TAX_PAYMENTS, _acbr_vehicle_tax_batch_details
from ._cnab240_batch_address import _batch_address_fields
from ._cnab240_boleto import _append_j53, _boleto_segments, _conventional_boleto, _preflight_dda, _validate_dda_flag
from ._cnab240_darj import (
    _acbr_darj_batch_details, _require_acbr_darj_payments, _resolve_acbr_darj_compatibility,
)
from ._cnab240_federal_tax import _GPS_CONTRIBUTOR_CODES, _darf_contributor, _federal_tax_segment
from ._cnab240_fgts import _FGTS_AGREEMENT_BY_REVENUE, _fgts_collection_barcode, _fgts_w1_segment
from ._cnab240_segment_c import _segment_c
from ._cnab240_supplier import _acbr_supplier_segment_b_record, _concession_segment
from ._pix import (
    _INTERNATIONAL_STATIC_KEY, _pix_address_kind, _pix_banking_data, _transfer_b_fields, _transfer_txid_message_fields,
)
from ._tax_return import valid_numeric_registration
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount, Beneficiary, BoletoPayment, BradescoAuthenticatedPayment, BradescoCheckPayment, BradescoOrderPayment, BradescoRetentionPayment,
    BradescoScheduleInstruction,
    BradescoSegment5, BradescoSegment5Payment, BradescoTaxSegment5Data, BradescoTaxSegmentB, BradescoTaxSegmentBPayment,
    Cnab240Retention, Company, ConcessionPayment, DarfContributorPayment, DarfPayment, DarfSimplesPayment, DarjPayment, FGTSPayment, GareSpPayment,
    DpvatPayment, GpsPayment, IdentifiedParty, IpvaPayment, LicensingPayment, PaymentRemittance,
    PixTransferPayment, PostalAddress,
)


_GARE_SP_TAX_CODES = {"ICMS": "22", "DR": "23", "ITCMD": "24"}
_MAX_ACCOUNT_DETAIL_RECORDS = 99999
_TAX_SEGMENT_B_PAYMENTS = (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, DarfContributorPayment)
_FEBRABAN_VEHICLE_TAX_PROFILE = "febraban_compatibility"


def _optional_identifier(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _resolve_febraban_vehicle_tax_compatibility(tax_profile: str | None) -> Diagnostic | bool:
    """Valida o opt-in que corrige N5--N7 conforme o padrão FEBRABAN."""
    if tax_profile is None:
        return False
    if tax_profile != _FEBRABAN_VEHICLE_TAX_PROFILE:
        return Diagnostic(
            "invalid_field", "Informe tax_profile como febraban_compatibility ou acbr_compatibility.", "tax_profile",
        )
    return True


def _bradesco_vehicle_tax_identifier(value: str, field: str) -> str:
    if field == "our_number":
        if value != "":
            raise _InvalidField("our_number", "Deixe o Nosso Número em branco na inclusão de tributos Bradesco.")
        return " " * 20
    return _identifier(value, 20, field)


def _build_febraban_vehicle_tax(remittance: PaymentRemittance | None, dda: bool, *,
                                allow_maintenance: bool = False) -> bytes:
    """Emite N5--N7 Bradesco com as 240 posições do padrão FEBRABAN."""
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    _validate_dda_flag(dda)
    if dda:
        raise _InvalidField("dda", "O vínculo DDA não é suportado pelos tributos veiculares Bradesco.")
    entries = remittance.payments
    maintenance = isinstance(entries, tuple) and bool(entries) and isinstance(entries[0], BradescoScheduleInstruction)
    segment5s = None
    if maintenance:
        if not allow_maintenance:
            raise _InvalidField("tax_reschedule_profile", "A manutenção veicular exige perfil ACBr explícito.")
        if not all(isinstance(entry, BradescoScheduleInstruction) for entry in entries):
            raise _InvalidField("payments", "Separe inclusões e instruções em lotes distintos.")
        payments = tuple(entry.original_payment for entry in entries)
        complements = tuple(() for _ in entries)
    else:
        if isinstance(entries, tuple):
            unpacked = []
            segment5s = []
            for entry in entries:
                if isinstance(entry, BradescoSegment5Payment):
                    if not isinstance(entry.payment, _VEHICLE_TAX_PAYMENTS):
                        raise _InvalidField("payment", "O segmento 5 veicular exige guia sem complemento B.")
                    segment = entry.segment_5
                    if (not isinstance(segment, BradescoSegment5)
                            or not isinstance(segment.tax_data, BradescoTaxSegment5Data)
                            or segment.tax_data.serialization != "acbr_compatibility"):
                        raise _InvalidField("tax_data.serialization", "O segmento 5 veicular exige dados no perfil acbr_compatibility.")
                    unpacked.append(entry.payment)
                    segment5s.append(segment)
                else:
                    unpacked.append(entry)
                    segment5s.append(None)
            entries = tuple(unpacked)
        payments, complements = _compatibility_tax_complements(entries, _VEHICLE_TAX_PAYMENTS)
        if sum(1 + len(segments) + (segment5 is not None)
               for segments, segment5 in zip(complements, segment5s)) > _MAX_ACCOUNT_DETAIL_RECORDS:
            raise _InvalidField("payments", "O lote admite até 99999 registros de detalhe.")
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe uma tupla com ao menos uma guia veicular.")
    if len(payments) > 99999:
        raise _InvalidField("payments", "O lote de tributos veiculares admite até 99999 guias.")
    payment_type = next((kind for kind in _VEHICLE_TAX_PAYMENTS if isinstance(payments[0], kind)), None)
    if payment_type is None:
        error = _InvalidField(
            "payments", "O perfil FEBRABAN aceita somente IPVA, DPVAT ou licenciamento Bradesco.",
        )
        error.reference = _payment_reference(payments[0])
        raise error
    for payment in payments:
        reference = _payment_reference(payment)
        try:
            if not isinstance(payment, payment_type):
                raise _InvalidField("payments", "Separe os tipos de guia em lotes distintos.")
            _bradesco_vehicle_tax_identifier(payment.payer_reference, "payer_reference")
            _bradesco_vehicle_tax_identifier(payment.our_number, "our_number")
            revenue = _digits(payment.revenue_code, 6, "revenue_code")
            if not revenue.strip("0"):
                raise _InvalidField("revenue_code", "Informe um código de receita diferente de zero.")
            document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
            if not valid_numeric_registration(document, cpf=len(payment.taxpayer_tax_id) == 11):
                raise _InvalidField("taxpayer_tax_id", "Informe um CPF ou CNPJ válido.")
        except _InvalidField as error:
            error.reference = reference
            raise
    details, form, total = _acbr_vehicle_tax_batch_details(
        payments, "237", _bradesco_vehicle_tax_identifier,
        mixed_message="Separe os tipos de guia em lotes distintos.",
    )
    if maintenance:
        seen_numbers: set[str] = set()
        updated = []
        for sequence, (entry, detail, payment) in enumerate(zip(entries, details, payments), 1):
            try:
                updated.append(_schedule_record(entry, detail, sequence, seen_numbers, allow_tax_reschedule=True))
            except _InvalidField as error:
                error.reference = _payment_reference(payment)
                raise
        details = updated
    details = _attach_compatibility_tax_complements(details, payments, complements, segment5s=segment5s, form=form)
    company = _company_fields(remittance.company)
    header = _bradesco_payment_header(remittance, company)
    batch = _bradesco_payment_batch(company, "22", form, "012", payment_indicator=True)
    return _finish_transfer_file("237", header, batch, details, total)


def _segment_5_integer(value: int, field: str, *, document_type: bool = False) -> str:
    if type(value) is not int or not 0 <= value <= 99999:
        raise _InvalidField(field, "Informe um inteiro de até 5 posições.")
    if document_type and value not in (0, 1, 2, 3, 4, 5):
        raise _InvalidField(field, "Informe um tipo de documento de 1 a 5.")
    return f"{value:05d}"


def _segment_5_time(value: str, field: str = "debit_time") -> str:
    if value == "":
        return "000000"
    raw = _digits(value, 6, field, exact=True)
    if int(raw[:2]) > 23 or int(raw[2:4]) > 59 or int(raw[4:]) > 59:
        raise _InvalidField(field, "Informe um horário HHMMSS válido.")
    return raw


def _segment_5_tax_tail(data: BradescoTaxSegment5Data) -> str:
    if not isinstance(data, BradescoTaxSegment5Data):
        raise _InvalidField("tax_data", "Informe os dados tributários do segmento 5 Bradesco.")
    if data.serialization not in ("bank_numeric", "acbr_compatibility"):
        raise _InvalidField("tax_data.serialization", "Informe bank_numeric ou acbr_compatibility.")
    if not any((data.version, data.effective_time, data.revenue_code, data.municipality_code,
                data.license_plate, data.aiim_number, data.active_debt, data.exercise, data.single_installment)):
        raise _InvalidField("tax_data", "Informe ao menos um dado tributário do segmento 5.")
    def number(value: str, width: int, field: str) -> str:
        return "0" * width if value == "" else _digits(value, width, field)
    def text_or_number(value: str, width: int, field: str) -> str:
        return (_optional_identifier(value, width, field) if data.serialization == "acbr_compatibility"
                else number(value, width, field))
    return "".join((
        _optional_identifier(data.version, 3, "tax_data.version"),
        _segment_5_time(data.effective_time, "tax_data.effective_time"),
        _optional_identifier(data.revenue_code, 6, "tax_data.revenue_code"),
        number(data.municipality_code, 4, "tax_data.municipality_code"),
        (_optional_identifier(data.license_plate, 7, "tax_data.license_plate")
         if data.serialization == "acbr_compatibility" else _optional_text(data.license_plate, 7, "tax_data.license_plate")),
        text_or_number(data.aiim_number, 9, "tax_data.aiim_number"),
        text_or_number(data.active_debt, 13, "tax_data.active_debt"),
        number(data.exercise, 4, "tax_data.exercise"),
        _optional_identifier(data.single_installment, 10, "tax_data.single_installment"),
        " " * 33,
    ))


def _segment_5(segment_5: BradescoSegment5, sequence: int, payment: object, form: str) -> str:
    if not isinstance(segment_5, BradescoSegment5):
        raise _InvalidField("segment_5", "Informe o complemento Bradesco do segmento 5.")
    valid_form = ((isinstance(payment, AccountPayment) and form in ("01", "03"))
                  or (isinstance(payment, BradescoOrderPayment) and form in ("02", "10", "20"))
                  or (isinstance(payment, BoletoPayment) and form in ("30", "31"))
                  or (isinstance(payment, (ConcessionPayment, FGTSPayment)) and form == "11")
                  or (isinstance(payment, GpsPayment) and form == "17")
                  or (isinstance(payment, DarfPayment) and form == "16")
                  or (isinstance(payment, DarfSimplesPayment) and form == "18")
                  or (isinstance(payment, GareSpPayment) and form in ("22", "23", "24"))
                  or (isinstance(payment, IpvaPayment) and form == "25")
                  or (isinstance(payment, DpvatPayment) and form == "27")
                  or (isinstance(payment, LicensingPayment) and form == "26"))
    if not valid_form:
        raise _InvalidField("payment", "O segmento 5 exige modalidade e forma Bradesco compatíveis.")
    values = (
        segment_5.debit_list, segment_5.debit_time, segment_5.entry_code, segment_5.statement_second_line,
        segment_5.company_usage, segment_5.document_type, segment_5.document_number, segment_5.document_series,
        segment_5.document_issue_date, segment_5.judicial_claimant_name, segment_5.judicial_process_number,
        segment_5.judicial_pis_pasep, segment_5.tax_data,
    )
    if not any(values):
        raise _InvalidField("segment_5", "Informe ao menos um dado para o segmento 5 Bradesco.")
    debit_list = "0" * 9 if segment_5.debit_list == "" else _digits(segment_5.debit_list, 9, "debit_list")
    debit_time = _segment_5_time(segment_5.debit_time)
    entry_code = _segment_5_integer(segment_5.entry_code, "entry_code")
    second_line = _segment_5_integer(segment_5.statement_second_line, "statement_second_line")
    document_type = _segment_5_integer(segment_5.document_type, "document_type", document_type=True)[-3:]
    issue_date = "0" * 8 if segment_5.document_issue_date is None else _date_field(
        segment_5.document_issue_date, "document_issue_date",
    )
    judicial = (
        segment_5.judicial_claimant_name, segment_5.judicial_process_number, segment_5.judicial_pis_pasep,
    )
    if segment_5.tax_data is not None:
        if not isinstance(segment_5.tax_data, BradescoTaxSegment5Data):
            raise _InvalidField("tax_data", "Informe os dados tributários do segmento 5 Bradesco.")
        if not (isinstance(payment, GareSpPayment) or (
                segment_5.tax_data.serialization == "acbr_compatibility"
                and isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment,
                                         IpvaPayment, DpvatPayment, LicensingPayment)))):
            raise _InvalidField("tax_data", "Dados SEFAZ-SP exigem GARE-SP ou perfil ACBr em guia tributária compatível.")
    if not isinstance(payment, (AccountPayment, BradescoOrderPayment)):
        if any(judicial):
            field = next(name for name, value in zip(
                ("judicial_claimant_name", "judicial_process_number", "judicial_pis_pasep"), judicial,
            ) if value)
            raise _InvalidField(field, "Dados judiciais são exclusivos da TED de depósito judicial.")
        tail = " " * 95 if segment_5.tax_data is None else _segment_5_tax_tail(segment_5.tax_data)
    else:
        if any(judicial) and not (
            isinstance(payment, AccountPayment) and form == "03"
            and payment.transfer_method == "TED" and payment.transfer_code == "00100"
        ):
            field = next(
                name for name, value in zip(
                    ("judicial_claimant_name", "judicial_process_number", "judicial_pis_pasep"), judicial,
                ) if value
            )
            raise _InvalidField(field, "Dados judiciais exigem TED com finalidade 00100.")
        pis_pasep = "0" * 15 if segment_5.judicial_pis_pasep == "" else _digits(
            segment_5.judicial_pis_pasep, 15, "judicial_pis_pasep",
        )
        tail = "".join((
            _optional_text(segment_5.judicial_claimant_name, 30, "judicial_claimant_name"),
            _optional_identifier(segment_5.judicial_process_number, 25, "judicial_process_number"),
            pis_pasep, " " * 25,
        ))
    return _record(
        "23700013", f"{sequence:05d}", "5", " " * 3,
        debit_list, debit_time, entry_code, second_line,
        _optional_identifier(segment_5.company_usage, 50, "company_usage"), document_type,
        _optional_identifier(segment_5.document_number, 15, "document_number"),
        _optional_identifier(segment_5.document_series, 2, "document_series"), " " * 15, issue_date,
        tail, " " * 10,
    )


def _retention_payment(entry: BradescoRetentionPayment) -> tuple[AccountPayment | BradescoAuthenticatedPayment, tuple[Cnab240Retention, ...]]:
    if isinstance(entry.payment, AcbrSupplierSegmentBPayment) and not isinstance(entry.payment.payment, AccountPayment):
        raise _InvalidField("payment", "O segmento B convencional Bradesco exige pagamento em conta.")
    payment = entry.payment.payment if isinstance(entry.payment, AcbrSupplierSegmentBPayment) else entry.payment
    if not isinstance(payment, (AccountPayment, BradescoAuthenticatedPayment)):
        raise _InvalidField("payment", "Informe um pagamento em conta ou com autenticação para as retenções Bradesco.")
    retentions = entry.retentions
    if (not isinstance(retentions, tuple) or not retentions
            or not all(isinstance(retention, Cnab240Retention) for retention in retentions)):
        error = _InvalidField("retentions", "Informe uma tupla não vazia de retenções CNAB 240.")
        error.reference = payment.reference
        raise error
    return payment, retentions


def _payment_reference(payment: object) -> str | None:
    if type(payment) is DarfContributorPayment:
        payment = payment.payment
    return getattr(payment, "payer_reference", getattr(payment, "reference", None))


def _rich_b_entry(entry: object) -> AcbrSupplierSegmentBPayment | None:
    if isinstance(entry, BradescoSegment5Payment):
        entry = entry.payment
    if isinstance(entry, BradescoRetentionPayment):
        entry = entry.payment
    return entry if isinstance(entry, AcbrSupplierSegmentBPayment) else None


class _BradescoRichBLayout:
    bank = "237"

    @staticmethod
    def acbr_supplier_segment_b_tail(segment: AcbrSupplierSegmentB, form: str, government_unit: str) -> str:
        if segment.ispb is not None:
            raise _InvalidField("ispb", "O segmento B convencional Bradesco reserva ISPB em branco.")
        return _digits(segment.beneficiary_notice, 1, "beneficiary_notice", exact=True) + government_unit + " " * 8


def _rich_b_records(entry: AcbrSupplierSegmentBPayment, payment: AccountPayment, sequence: int, form: str) -> tuple[str, ...]:
    segments = entry.segments_b
    if not isinstance(segments, tuple) or not segments or not all(isinstance(s, AcbrSupplierSegmentB) for s in segments):
        raise _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B para o Bradesco.")
    records = []
    for segment in segments:
        if _registration_alphanumeric(segment.tax_id) != _registration_alphanumeric(payment.beneficiary.tax_id):
            raise _InvalidField("tax_id", "O documento do segmento B deve corresponder ao favorecido.")
        records.append(_acbr_supplier_segment_b_record(
            segment, sequence + 1 + len(records), _BradescoRichBLayout(), form,
            registration_fn=_registration_alphanumeric,
        ))
    return tuple(records)


def _unpack_tax_segment_b(entry: object, allowed: tuple[type, ...] = _TAX_SEGMENT_B_PAYMENTS) -> tuple[object, tuple[BradescoTaxSegmentB, ...]]:
    if not isinstance(entry, BradescoTaxSegmentBPayment):
        return entry, ()
    payment, segments_b = entry.payment, entry.segments_b
    if isinstance(payment, BradescoSegment5Payment):
        error = _InvalidField("payment", "A combinação do segmento B tributário com o segmento 5 não é suportada.")
        error.reference = _payment_reference(payment.payment)
        raise error
    if not isinstance(payment, allowed):
        error = _InvalidField("payment", "O segmento B tributário Bradesco exige uma guia compatível com o perfil.")
        error.reference = _payment_reference(payment)
        raise error
    if (not isinstance(segments_b, tuple) or not segments_b
            or not all(isinstance(segment, BradescoTaxSegmentB) for segment in segments_b)):
        error = _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B tributários Bradesco.")
        error.reference = _payment_reference(payment)
        raise error
    return payment, segments_b


def _tax_segment_b_optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _tax_segment_b_document_code(value: str) -> str:
    if not isinstance(value, str):
        raise _InvalidField("document_code", "Informe um identificador ASCII imprimível de até 15 posições.")
    value = value.strip()
    return " " * 15 if value == "" else _identifier(value, 15, "document_code")


def _tax_segment_b_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str]:
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço do segmento B tributário Bradesco.")
    postal_code = "0" * 8 if address.postal_code == "" else _digits(address.postal_code, 8, "address.postal_code")
    return (
        _tax_segment_b_optional_text(address.street, 30, "address.street"),
        _zero_padded_reference(address.number, 5, "address.number"),
        _tax_segment_b_optional_text(address.complement, 15, "address.complement"),
        _tax_segment_b_optional_text(address.neighborhood, 15, "address.neighborhood"),
        _tax_segment_b_optional_text(address.city, 20, "address.city"),
        postal_code,
        _tax_segment_b_optional_text(address.state, 2, "address.state"),
    )


def _tax_segment_b_amount(value, field: str) -> str:
    return f"{_cents(value, field, allow_zero=True, integer_digits=13):015d}"


def _tax_segment_b_integer(value: int, width: int, field: str) -> str:
    if type(value) is not int or not 0 <= value < 10**width:
        raise _InvalidField(field, f"Informe um inteiro de até {width} posições.")
    return f"{value:0{width}d}"


def _tax_segment_b(segment: BradescoTaxSegmentB, sequence: int) -> str:
    if not isinstance(segment, BradescoTaxSegmentB):
        raise _InvalidField("segments_b", "Informe um segmento B tributário Bradesco válido.")
    tax_id = _tax_id(segment.tax_id, "tax_id")
    kind = "1" if len(segment.tax_id) == 11 else "2"
    street, number, complement, neighborhood, city, postal_code, state = _tax_segment_b_address(segment.address)
    due_date = "0" * 8 if segment.due_date is None else _date_field(segment.due_date, "due_date")
    return _record(
        "23700013", f"{sequence:05d}", "B", " " * 3, kind, tax_id,
        street, number, complement, neighborhood, city, postal_code, state, due_date,
        _tax_segment_b_amount(segment.amount, "amount"),
        _tax_segment_b_amount(segment.abatement, "abatement"),
        _tax_segment_b_amount(segment.discount, "discount"),
        _tax_segment_b_amount(segment.interest, "interest"),
        _tax_segment_b_amount(segment.penalty, "penalty"),
        _tax_segment_b_document_code(segment.document_code),
        _tax_segment_b_integer(segment.notice, 1, "notice"),
        _tax_segment_b_integer(segment.government_unit_code, 6, "government_unit_code"), " " * 8,
    )


def _tax_segment_b_records(
    detail: str, segments_b: tuple[BradescoTaxSegmentB, ...], sequence: int,
) -> tuple[str, ...]:
    return (detail, *(
        _tax_segment_b(segment, sequence + 1 + offset)
        for offset, segment in enumerate(segments_b)
    ))


def _compatibility_tax_complements(entries, allowed):
    """Separa B das guias antes de aplicar os validadores compartilhados."""
    if not isinstance(entries, tuple) or not entries:
        raise _InvalidField("payments", "Informe uma tupla com ao menos uma guia tributária.")
    unpacked = tuple(_unpack_tax_segment_b(entry, allowed) for entry in entries)
    if sum(1 + len(segments) for _, segments in unpacked) > _MAX_ACCOUNT_DETAIL_RECORDS:
        raise _InvalidField("payments", "O lote admite até 99999 registros de detalhe.")
    return tuple(payment for payment, _ in unpacked), tuple(segments for _, segments in unpacked)


def _attach_compatibility_tax_complements(details, payments, complements, *, segment5s=None, form=None):
    """Numera N e B fisicamente sem alterar os valores das guias."""
    result = []
    if segment5s is None:
        segment5s = (None,) * len(payments)
    for detail, payment, segments, segment5 in zip(details, payments, complements, segment5s):
        sequence = len(result) + 1
        detail = detail[:8] + f"{sequence:05d}" + detail[13:]
        try:
            result.extend(_tax_segment_b_records(detail, segments, sequence))
            if segment5 is not None:
                result.append(_segment_5(segment5, len(result) + 1, payment, form))
        except _InvalidField as error:
            error.reference = _payment_reference(payment)
            raise
    return result


def _unpack_bradesco_payment(entry: object) -> tuple[object, tuple[Cnab240Retention, ...], BradescoSegment5 | None]:
    """Separa os complementos Bradesco sem alterar o tipo público do pagamento-base."""
    segment_5 = None
    payment = entry
    if isinstance(entry, BradescoSegment5Payment):
        payment, segment_5 = entry.payment, entry.segment_5
        if not isinstance(segment_5, BradescoSegment5):
            error = _InvalidField("segment_5", "Informe o complemento Bradesco do segmento 5.")
            error.reference = _payment_reference(payment)
            raise error
    if isinstance(payment, BradescoRetentionPayment):
        base, retentions = _retention_payment(payment)
        return base, retentions, segment_5
    if isinstance(payment, AcbrSupplierSegmentBPayment):
        if not isinstance(payment.payment, AccountPayment):
            raise _InvalidField("payment", "O segmento B convencional Bradesco exige pagamento em conta.")
        return payment.payment, (), segment_5
    if segment_5 is not None and isinstance(payment, BradescoSegment5Payment):
        error = _InvalidField("segment_5", "Informe apenas um segmento 5 por pagamento.")
        error.reference = _payment_reference(payment.payment)
        raise error
    if segment_5 is not None and isinstance(payment, BradescoTaxSegmentBPayment):
        error = _InvalidField("payment", "A combinação do segmento B tributário com o segmento 5 não é suportada.")
        error.reference = _payment_reference(payment.payment)
        raise error
    if segment_5 is not None and not isinstance(payment, (AccountPayment, BradescoOrderPayment, BoletoPayment, ConcessionPayment, FGTSPayment, *_TAX_SEGMENT_B_PAYMENTS)):
        error = _InvalidField("payment", "O segmento 5 Bradesco exige conta, boleto, arrecadação ou guia tributária compatível.")
        error.reference = _payment_reference(payment)
        raise error
    return payment, (), segment_5


def _unpack_bradesco_entry(
    entry: object,
) -> tuple[object, tuple[Cnab240Retention, ...], BradescoSegment5 | None, tuple[BradescoTaxSegmentB, ...]]:
    payment, tax_segments_b = _unpack_tax_segment_b(entry)
    payment, retentions, segment_5 = _unpack_bradesco_payment(payment)
    return payment, retentions, segment_5, tax_segments_b


def _preflight_account_details(
    payments: tuple[
        tuple[object, tuple[Cnab240Retention, ...], BradescoSegment5 | None, tuple[BradescoTaxSegmentB, ...]], ...
    ], entries: tuple[object, ...],
) -> None:
    """Impede que B/C/5 extrapolem o sequencial físico de cinco posições do lote."""
    detail_count = 0
    for (payment, retentions, segment_5, _tax_segments_b), entry in zip(payments, entries):
        if isinstance(payment, AccountPayment):
            rich = _rich_b_entry(entry)
            if rich is not None and (not isinstance(rich.segments_b, tuple) or not rich.segments_b):
                raise _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B para o Bradesco.")
            detail_count += 1 + (len(rich.segments_b) if rich else 1) + len(retentions) + (segment_5 is not None)
            reference = payment.reference
        else:
            continue
        if detail_count > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")
            error.reference = reference
            raise error


def _preflight_boleto_details(
    payments: tuple[
        tuple[object, tuple[Cnab240Retention, ...], BradescoSegment5 | None, tuple[BradescoTaxSegmentB, ...]], ...
    ], dda: bool,
) -> None:
    """Conta J/J52/J53/5 antes da formatação dos cabeçalhos do Bradesco."""
    detail_count = 0
    for payment, _retentions, segment_5, _tax_segments_b in payments:
        if not isinstance(payment, BoletoPayment):
            return
        pix = payment.pix_key is not None or payment.pix_txid is not None
        detail_count += 2 if pix else 2 + bool(dda or payment.dda_linked)
        detail_count += segment_5 is not None
        if detail_count > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")
            error.reference = payment.payer_reference
            raise error


def _preflight_tax_segment_b_details(
    payments: tuple[
        tuple[object, tuple[Cnab240Retention, ...], BradescoSegment5 | None, tuple[BradescoTaxSegmentB, ...]], ...
    ],
) -> None:
    """Conta O/N e complementos antes da formatação do lote tributário."""
    detail_count = 0
    for payment, _retentions, segment_5, tax_segments_b in payments:
        if not isinstance(payment, (ConcessionPayment, FGTSPayment, *_TAX_SEGMENT_B_PAYMENTS)):
            continue
        detail_count += 1 + isinstance(payment, FGTSPayment) + len(tax_segments_b) + (segment_5 is not None)
        if detail_count > _MAX_ACCOUNT_DETAIL_RECORDS:
            error = _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")
            error.reference = _payment_reference(payment)
            raise error


def _company_fields(company: Company, *, allow_alphanumeric: bool = False) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Empresa obrigatória.")
    account = company.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta da empresa obrigatória.")
    _require_account_representation(account, allowed_types=(None, "01"))
    if account.bank_code != "237":
        raise _InvalidField("bank_code", "A conta de origem deve pertencer ao Bradesco (237).")
    return "".join((
        (_registration_alphanumeric if allow_alphanumeric else _registration)(company.tax_id),
        _identifier(company.agreement_code, 20, "agreement_code"),
        _account(account, account.branch_account_digit), _text(company.name, 30, "name"),
    ))


def _segments(
    payment: AccountPayment | PixTransferPayment, index: int, company_registration: str,
) -> tuple[str, str, int, str]:
    beneficiary = payment.beneficiary
    pix = isinstance(payment, PixTransferPayment)
    if pix and isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("bank_account", "Informe a conta completa do favorecido para o Pix Multipag.")
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Favorecido obrigatório.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta do favorecido obrigatória.")
    _require_account_representation(account, allowed_types=("01", "02", "03") if pix else (None, "01", "03"))
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    account_fields = _account(account, account.branch_account_digit)
    pix_by_bank_data = pix and payment.pix_key is None
    complementary_purpose = " " * 5
    if not pix_by_bank_data:
        registration = _registration_alphanumeric(beneficiary.tax_id)
    if pix:
        if destination == "000":
            raise _InvalidField("bank_code", "Informe o banco de destino.")
        if int(account.branch_number) == 0:
            raise _InvalidField("branch_number", "Informe a agência do favorecido.")
        if int(account.account_number) == 0:
            raise _InvalidField("account_number", "Informe o número da conta do favorecido.")
        if pix_by_bank_data:
            registration, banking_data = _pix_banking_data(
                beneficiary.tax_id, payment.ispb, account.account_type, registration_fn=_registration_alphanumeric,
            )
            ispb = banking_data[14:22]
            txid_message = _transfer_txid_message_fields(payment, txid_width=35, message_width=60, allow_txid=True)
            fields = f"B05 {registration}{txid_message}{account.account_type}" + " " * 97
        else:
            if account.account_type not in ("01", "02", "03"):
                raise _InvalidField("account_type", "Informe o tipo de conta do favorecido (01, 02 ou 03).")
            ispb = _digits(payment.ispb, 8, "ispb", exact=True)
            banking_data = registration[1:] + ispb + account.account_type
            fields = _transfer_b_fields(
                payment, registration, static_keys=_INTERNATIONAL_STATIC_KEY,
                reserved_width=35, message_width=60, key_width=99, allow_txid=True, allow_ispb=True,
            )
        method, chamber, doc, ted = "45", "009", "  ", "     "
        information = banking_data + " " * 16
        identification = _record("23700013", f"{index + 1:05d}", fields, "000000", ispb)
    else:
        if payment.ispb is not None:
            raise _InvalidField("ispb", "O ISPB não é representado nesta rota de transferência convencional Bradesco.")
        if account.account_type == "03" and destination == "237":
            if payment.transfer_method is not None or payment.transfer_code is not None:
                raise _InvalidField("account_type", "Crédito em poupança interna não aceita TED ou DOC.")
            if payment.clearing_house_code != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno em poupança.")
            method, doc, ted, chamber = "05", "  ", "     ", "000"
        else:
            if account.account_type == "03" and payment.transfer_method != "TED":
                raise _InvalidField("account_type", "Para poupança externa informe TED.")
            method, doc, ted = _transfer(payment, destination, "237")
            chamber = payment.clearing_house_code
            if destination == "237" and chamber != "000":
                raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito interno.")
            if payment.transfer_method == "TED":
                if destination == "000":
                    raise _InvalidField("bank_code", "A TED Bradesco exige banco COMPE externo.")
                complementary_purpose = ("PP" if account.account_type == "03" else "CC") + " " * 3
                if registration == company_registration:
                    method = "43"
        information = " " * 40
        identification = _record(
            "23700013", f"{index + 1:05d}", "B   ", registration,
            " " * 30, "00000", " " * 50, "0" * 8, " " * 2,
            "0" * 8, "0" * 75, " " * 15, "0", "0" * 6, " " * 8,
        )
    cents = _cents(payment.amount)
    detail = _record(
        "23700013", f"{index:05d}", "A000", chamber, destination,
        account_fields, _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, information,
        doc, ted, complementary_purpose, "0", " " * 10,
    )
    return detail, identification, cents, method


def _payroll_segments(payment: AccountPayment, sequence: int, company_registration: str) -> tuple[str, str, int]:
    """Gera A/B de folha Bradesco somente para crédito interno em conta corrente."""
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payments", "A folha Bradesco aceita somente pagamentos em conta.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o empregado favorecido da folha Bradesco.")
    cpf = _digits(beneficiary.tax_id, 11, "tax_id", exact=True)
    if not valid_numeric_registration(cpf.zfill(14), cpf=True):
        raise _InvalidField("tax_id", "Informe um CPF válido para o empregado da folha Bradesco.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária do empregado.")
    if account.bank_code != "237":
        raise _InvalidField("bank_code", "A folha Bradesco aceita somente crédito interno no banco 237.")
    if not _digits(account.branch_number, 5, "branch_number").strip("0"):
        raise _InvalidField("branch_number", "Informe a agência do empregado.")
    if not _digits(account.account_number, 12, "account_number").strip("0"):
        raise _InvalidField("account_number", "Informe a conta do empregado.")
    if account.account_type not in (None, "01"):
        raise _InvalidField("account_type", "A folha Bradesco aceita somente conta corrente.")
    if account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "A folha Bradesco não aceita conta de pagamento.")
    if payment.transfer_method is not None:
        raise _InvalidField("transfer_method", "A folha Bradesco não admite TED ou DOC.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "A folha Bradesco não admite finalidade de transferência.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "A folha Bradesco não admite ISPB.")
    if payment.bb_conventional_b is not False:
        raise _InvalidField("bb_conventional_b", "A folha Bradesco não admite complemento exclusivo do BB.")
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para a folha Bradesco.")
    detail, identification, cents, method = _segments(payment, sequence, company_registration)
    if method != "01":
        raise _InvalidField("transfer_method", "A folha Bradesco aceita somente crédito interno.")
    return detail, identification, cents


def _bradesco_order_notice(value: int) -> str:
    if type(value) is not int or value not in (0, 2, 5, 6, 7):
        raise _InvalidField("notice", "Informe 0, 2, 5, 6 ou 7 para o aviso ao favorecido.")
    return str(value)


def _bradesco_order_payment_segments(payment: BradescoOrderPayment, sequence: int) -> tuple[str, str, int]:
    """Gera A/B da OP sem inventar os campos contratuais do segmento A."""
    if not isinstance(payment, BradescoOrderPayment):
        raise _InvalidField("payments", "Informe uma Ordem de Pagamento Bradesco.")
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido da Ordem de Pagamento Bradesco.")
    tax_id = _tax_id(beneficiary.tax_id, "tax_id")
    cpf = len(beneficiary.tax_id) == 11
    if not valid_numeric_registration(tax_id, cpf=cpf):
        raise _InvalidField("tax_id", "Informe um CPF ou CNPJ válido para a Ordem de Pagamento Bradesco.")
    account = payment.destination_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("destination_account", "Informe os dados contratuais de destino da Ordem de Pagamento.")
    bank_code = _digits(account.bank_code, 3, "bank_code", exact=True)
    account_fields = _account(
        account, account.branch_account_digit, allow_blank_branch_digit=True, allow_blank_account_digit=True,
    )
    chamber = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    if isinstance(payment, BradescoCheckPayment) and chamber != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para cheque administrativo.")
    address = payment.address if payment.address is not None else PostalAddress("", "", "", "", "")
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço opcional do favorecido da Ordem de Pagamento.")
    street, number, complement, neighborhood, city, postal_code, state = _tax_segment_b_address(address)
    due_date = "0" * 8 if payment.due_date is None else _date_field(payment.due_date, "due_date")
    receipt_message = " " * 40 if payment.receipt_message == "" else _text(
        payment.receipt_message, 40, "receipt_message",
    )
    notice = _bradesco_order_notice(payment.notice)
    cents = _cents(payment.amount)
    detail = _record(
        "23700013", f"{sequence:05d}", "A000", chamber, bank_code, account_fields,
        _text(beneficiary.name, 30, "beneficiary.name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, receipt_message, " " * 2, " " * 5, " " * 2, " " * 3, notice, " " * 10,
    )
    registration = ("1" if cpf else "2") + tax_id
    identification = _record(
        "23700013", f"{sequence + 1:05d}", "B", " " * 3, registration,
        street, number, complement, neighborhood, city, postal_code, state, due_date,
        _tax_segment_b_amount(payment.document_amount, "document_amount"),
        _tax_segment_b_amount(payment.abatement, "abatement"),
        _tax_segment_b_amount(payment.discount, "discount"),
        _tax_segment_b_amount(payment.interest, "interest"),
        _tax_segment_b_amount(payment.penalty, "penalty"),
        _optional_identifier(payment.beneficiary_document, 15, "beneficiary_document"), notice, "0" * 6, " " * 8,
    )
    return detail, identification, cents


def _order_form(payment: BradescoOrderPayment) -> str:
    if isinstance(payment, BradescoAuthenticatedPayment):
        return "20"
    return "02" if isinstance(payment, BradescoCheckPayment) else "10"


def _bradesco_payment_header(remittance: PaymentRemittance, company: str, *, pix: bool = False) -> str:
    return _record(
        "23700000", " " * 9, company, "BANCO BRADESCO S.A".ljust(30), " " * 10,
        "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "089", "01600", "PIX" if pix else "   ", " " * 66,
    )


def _bradesco_payment_batch(
    company: str, service: str, form: str, layout: str, *, payment_indicator: bool,
) -> str:
    return _record(
        "23700011C", service, form, layout, " ", company, " " * 70, "00000", " " * 35,
        "0" * 8, " " * 2, "01" if payment_indicator else "  ", " " * 16,
    )


def _build_bradesco_order_payments(
    remittance: PaymentRemittance, payments: tuple[BradescoOrderPayment | BradescoSegment5Payment, ...],
) -> bytes:
    company = _company_fields(remittance.company)
    details: list[str] = []
    total = 0
    first_payment = payments[0].payment if isinstance(payments[0], BradescoSegment5Payment) else payments[0]
    first_payment = first_payment.payment if isinstance(first_payment, BradescoRetentionPayment) else first_payment
    form = _order_form(first_payment)
    for entry in payments:
        base = entry.payment if isinstance(entry, BradescoSegment5Payment) else entry
        base = base.payment if isinstance(base, BradescoRetentionPayment) else base
        reference = base.reference if isinstance(base, BradescoOrderPayment) else None
        try:
            payment, retentions, segment_5 = _unpack_bradesco_payment(entry)
            if len(details) + 2 + len(retentions) + (segment_5 is not None) > _MAX_ACCOUNT_DETAIL_RECORDS:
                raise _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")
            a, b, cents = _bradesco_order_payment_segments(payment, len(details) + 1)
            c_records = tuple(_segment_c("237", 1, len(details) + 3 + offset, retention)
                              for offset, retention in enumerate(retentions))
            if segment_5 is not None:
                five = _segment_5(segment_5, len(details) + 3 + len(retentions), payment, form)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((a, b))
        details.extend(c_records)
        if segment_5 is not None:
            details.append(five)
        total += cents
    header = _bradesco_payment_header(remittance, company)
    batch = _bradesco_payment_batch(company, "20", form, "045", payment_indicator=True)
    return _finish_transfer_file("237", header, batch, details, total)


def _our_number(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _tax_segment(payment: GpsPayment | DarfPayment, sequence: int, *, contributor_override: tuple[str, str] | None = None,
                 allow_alphanumeric_cnpj: bool = False) -> tuple[str, int, str]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
    if revenue == "0000":
        raise _InvalidField("revenue_code", "Informe um código de receita diferente de zero.")
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o Nosso Número em branco na inclusão de tributos Bradesco.")
    if isinstance(payment, GpsPayment):
        form, field = "17", "contributor_id"
        kind = payment.contributor_type
        if not isinstance(kind, str) or kind not in _GPS_CONTRIBUTOR_CODES:
            raise _InvalidField("contributor_type", "Informe um tipo de identificação aceito para a GPS Bradesco.")
        cpf = (kind == "CPF") if kind in ("CPF", "CNPJ") else None
        if (allow_alphanumeric_cnpj and kind == "CNPJ" and isinstance(payment.contributor_id, str)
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
    else:
        form, field = "16", "taxpayer_tax_id"
        if revenue == "6106":
            raise _InvalidField("revenue_code", "A receita 6106 identifica DARF Simples (N3).")
        if contributor_override is None:
            document = (_tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id)(payment.taxpayer_tax_id, field)
            cpf = None if any(char.isalpha() for char in document) else len(payment.taxpayer_tax_id) == 11
        else:
            document, cpf = contributor_override[1], None
    if cpf is not None and not valid_numeric_registration(document, cpf=cpf):
        raise _InvalidField(field, "Informe um CPF ou CNPJ válido.")
    reference = _identifier(payment.payer_reference, 20, "payer_reference")
    detail, cents = _federal_tax_segment(payment, sequence, "237", revenue + "  ", reference, " " * 20, " " * 10,
                                         darf_contributor_override=contributor_override,
                                         allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    return detail, cents, form


def _darf_simples_segment(payment: DarfSimplesPayment, sequence: int, *, contributor_override: tuple[str, str] | None = None,
                          allow_alphanumeric_cnpj: bool = False) -> tuple[str, int, str]:
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o Nosso Número em branco na inclusão de tributos Bradesco.")
    if payment.due_date is not None:
        raise _InvalidField("due_date", "Não informe vencimento na inclusão de DARF Simples Bradesco.")
    if contributor_override is None:
        document = (_tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id)(payment.taxpayer_tax_id, "taxpayer_tax_id")
        cpf = None if any(char.isalpha() for char in document) else len(payment.taxpayer_tax_id) == 11
        if cpf is not None and not valid_numeric_registration(document, cpf=cpf):
            raise _InvalidField("taxpayer_tax_id", "Informe um CPF ou CNPJ válido.")
    reference = _identifier(payment.payer_reference, 20, "payer_reference")
    detail, cents = _federal_tax_segment(payment, sequence, "237", "6106  ", reference, " " * 20, " " * 10,
                                         darf_contributor_override=contributor_override,
                                         allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    return detail, cents, "18"


def _gare_sp_segment(payment: GareSpPayment, sequence: int, tax_code: str) -> tuple[str, int]:
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o Nosso Número em branco na inclusão de GARE-SP Bradesco.")
    if payment.receipt_messages != ():
        raise _InvalidField("receipt_messages", "A inclusão de GARE-SP Bradesco não oferece mensagens de comprovante.")
    revenue_code = _digits(payment.revenue_code, 4, "revenue_code", exact=True)
    if revenue_code == "0000":
        raise _InvalidField("revenue_code", "Informe um código de receita diferente de zero.")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    cpf = len(payment.taxpayer_tax_id) == 11
    if not valid_numeric_registration(document, cpf=cpf):
        raise _InvalidField("taxpayer_tax_id", "Informe um CPF ou CNPJ válido.")
    reference = _digits(payment.reference, 6, "reference", exact=True)
    if not "01" <= reference[:2] <= "12" or reference[2:] == "0000":
        raise _InvalidField("reference", "Informe uma referência MMAAAA com mês de 01 a 12 e ano diferente de 0000.")
    revenue = _cents(payment.revenue_amount, "revenue_amount")
    interest = _cents(payment.interest_amount, "interest_amount", allow_zero=True, integer_digits=12)
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    total = revenue + interest + penalty
    if total >= 10**15:
        raise _InvalidField("total", "Total da GARE-SP excede 15 posições em centavos.")
    detail = _record(
        "23700013", f"{sequence:05d}", "N000",
        _identifier(payment.payer_reference, 20, "payer_reference"), " " * 20,
        _text(payment.taxpayer_name, 30, "taxpayer_name"), _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue_code + "  ", "02" if cpf else "01", document, tax_code, _date_field(payment.due_date, "due_date"),
        _digits(payment.state_registration, 12, "state_registration", exact=True),
        _digits(payment.label_number, 13, "label_number"), reference,
        _digits(payment.installment_number, 13, "installment_number"),
        f"{revenue:015d}", f"{interest:014d}", f"{penalty:014d}", " " * 11,
    )
    return detail, total


def _fgts_segments(payment: FGTSPayment, sequence: int) -> tuple[tuple[str, str], int]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code")
    agreement = _FGTS_AGREEMENT_BY_REVENUE.get(revenue)
    if agreement is None:
        raise _InvalidField("revenue_code", "Informe uma receita FGTS contratada para a remessa Bradesco.")
    barcode = _fgts_collection_barcode(payment, agreement)
    concession = ConcessionPayment(
        barcode, payment.concessionaire_name, payment.due_date, payment.payment_date,
        payment.payment_amount, payment.payer_reference, payment.our_number,
    )
    detail, cents = _concession_segment(concession, sequence, "237")
    return (detail, _fgts_w1_segment(payment, sequence + 1, "237")), cents


def _bradesco_boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(
            payment, sequence, "237", payer_reference_formatter=_text,
            our_number_formatter=_our_number, j52_movement="00", tax_id_formatter=_tax_id_alphanumeric,
        )
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "A identificação do sacador ocupa o mesmo campo da chave Pix.")
    # O G102 permite omitir o TXID do QR estático. O QR dinâmico contém a URL da cobrança.
    static_key = _pix_address_kind(payment.pix_key, allow_https=True) == "static"
    records, cents = _boleto_segments(
        payment, sequence, "237", our_number_formatter=_our_number, optional_txid=static_key,
        tax_id_formatter=_tax_id_alphanumeric,
    )
    return records, "47", cents


def _schedule_record(instruction: BradescoScheduleInstruction, primary: str, sequence: int, seen: set[str], *,
                     allow_tax_reschedule: bool = False) -> str:
    number = _unique_schedule_number(instruction.our_number, seen, "Bradesco")
    if primary[13] == "A":
        date_start, number_start = 93, 134
    elif primary[13] == "N":
        date_start, number_start = 87, 37
    elif primary[13] == "O":
        date_start, number_start = 99, 142
        original_number = primary[number_start:number_start + 20]
        if original_number.strip() and original_number != number:
            raise _InvalidField("our_number", "O Nosso Número da arrecadação diverge do identificador da instrução.")
    else:
        date_start, number_start = 144, 202
        original_number = primary[number_start:number_start + 20]
        if original_number.strip() and original_number != number:
            raise _InvalidField("our_number", "O Nosso Número do boleto diverge do identificador da instrução.")
    fields = list(primary)
    fields[8:13] = f"{sequence:05d}"
    fields[number_start:number_start + 20] = number
    if instruction.action == "reschedule":
        if primary[13] == "N" and not allow_tax_reschedule:
            raise _InvalidField("action", "GPS e DARF Bradesco aceitam somente cancelamento.")
        if primary[13] == "O":
            raise _InvalidField("action", "A arrecadação Bradesco aceita somente cancelamento.")
        fields[14:17] = "519"
        fields[date_start:date_start + 8] = _date_field(instruction.new_payment_date, "new_payment_date")
    elif instruction.action in ("block", "unblock"):
        if instruction.new_payment_date is not None:
            raise _InvalidField("new_payment_date", "Bloqueio e liberação usam a data do agendamento original.")
        if primary[13] not in ("A", "J"):
            raise _InvalidField("action", "Bloqueio e liberação Bradesco aceitam somente pagamentos A ou J.")
        fields[14:17] = "510" if instruction.action == "block" else "511"
    elif instruction.action == "cancel":
        if instruction.new_payment_date is not None:
            raise _InvalidField("new_payment_date", "A exclusão usa a data do agendamento original.")
        fields[14:17] = "999"
    else:
        raise _InvalidField("action", "Informe cancel, reschedule, block ou unblock.")
    return "".join(fields)


def _build_payroll(remittance: PaymentRemittance | None, *, maintenance: bool = False,
                   seen_numbers: set[str] | None = None) -> bytes:
    """Gera inclusão ou manutenção estrutural de folha em C/30/01/045."""
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe uma tupla com pelo menos um empregado.")
    limit = 99999 if maintenance else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"A folha Bradesco admite até {limit} empregados por lote.")
    company = _company_fields(remittance.company)
    company_registration = _registration(remittance.company.tax_id)
    details: list[str] = []
    numbers = seen_numbers if seen_numbers is not None else set()
    total = 0
    for entry in payments:
        payment = entry.original_payment if maintenance and isinstance(entry, BradescoScheduleInstruction) else entry
        reference = getattr(payment, "reference", None)
        try:
            if maintenance and not isinstance(entry, BradescoScheduleInstruction):
                raise _InvalidField("payments", "Informe instruções de manutenção da folha Bradesco.")
            # Na manutenção somente A é emitido; evita criar um B fictício de sequência 100000.
            temporary_sequence = 1 if maintenance else len(details) + 1
            detail, identification, cents = _payroll_segments(payment, temporary_sequence, company_registration)
            if maintenance:
                detail = _schedule_record(entry, detail, len(details) + 1, numbers)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend((detail,) if maintenance else (detail, identification))
        total += cents
    header = _bradesco_payment_header(remittance, company)
    batch = _bradesco_payment_batch(company, "30", "01", "045", payment_indicator=True)
    return _finish_transfer_file("237", header, batch, details, total)


def _build(remittance: PaymentRemittance, dda: bool, *, allow_alphanumeric_tax_cnpj: bool = False,
           allow_tax_reschedule: bool = False) -> bytes:
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not payments:
        raise _InvalidField("payments", "Informe uma tupla com pelo menos um pagamento.")
    if allow_alphanumeric_tax_cnpj:
        for entry in payments:
            if isinstance(entry, BradescoScheduleInstruction):
                entry = entry.original_payment
            while isinstance(entry, (BradescoTaxSegmentBPayment, BradescoSegment5Payment)):
                entry = entry.payment
            if isinstance(entry, _VEHICLE_TAX_PAYMENTS):
                raise _InvalidField("tax_profile", "Tributos veiculares exigem o perfil febraban_compatibility.")
    order_bases = tuple(entry.payment if isinstance(entry, BradescoSegment5Payment) else entry for entry in payments)
    order_bases = tuple(entry.payment if isinstance(entry, BradescoRetentionPayment) else entry for entry in order_bases)
    if any(isinstance(payment, BradescoOrderPayment) for payment in order_bases):
        first_is_order = isinstance(order_bases[0], BradescoOrderPayment)
        first_form = _order_form(order_bases[0]) if first_is_order else None
        if not all(isinstance(payment, BradescoOrderPayment)
                   and _order_form(payment) == first_form for payment in order_bases):
            invalid = (
                next(payment for payment in order_bases if not isinstance(payment, BradescoOrderPayment)
                     or _order_form(payment) != first_form)
                if first_is_order
                else next(payment for payment in order_bases if isinstance(payment, BradescoOrderPayment))
            )
            error = _InvalidField("payments", "Separe os pagamentos por modalidade em lotes distintos.")
            error.reference = _payment_reference(invalid)
            raise error
        _preflight_dda(order_bases, dda)
        return _build_bradesco_order_payments(remittance, payments)
    maintenance = isinstance(payments[0], BradescoScheduleInstruction)
    prepared = () if maintenance else tuple(_unpack_bradesco_entry(entry) for entry in payments)
    first = payments[0].original_payment if maintenance else prepared[0][0]
    if type(first) is DarfContributorPayment:
        first = first.payment
    concession_batch = isinstance(first, ConcessionPayment)
    fgts_batch = isinstance(first, FGTSPayment)
    gare_sp_batch = isinstance(first, GareSpPayment)
    darf_simples_batch = isinstance(first, DarfSimplesPayment)
    tax_batch = isinstance(first, (GpsPayment, DarfPayment))
    limit = 49999 if fgts_batch else 99999 if concession_batch or gare_sp_batch or darf_simples_batch or tax_batch or maintenance else 49999
    if len(payments) > limit:
        raise _InvalidField("payments", f"O lote admite até {limit} pagamentos desta modalidade.")
    if maintenance:
        _validate_dda_flag(dda)
        if dda:
            raise _InvalidField("dda", "O vínculo DDA é exclusivo da inclusão de boletos no Bradesco.")
        for entry in payments:
            if not isinstance(entry, BradescoScheduleInstruction):
                continue
            payment = entry.original_payment
            if isinstance(payment, BradescoTaxSegmentBPayment):
                error = _InvalidField(
                    "original_payment", "A manutenção Bradesco não aceita guia tributária acompanhada de segmento B.",
                )
                error.reference = _payment_reference(payment.payment)
                raise error
            if isinstance(payment, BoletoPayment) and payment.dda_linked is not False:
                error = _InvalidField("dda_linked", "Informe False para o vínculo DDA na manutenção Bradesco.")
                error.reference = payment.payer_reference
                raise error
    else:
        _preflight_dda(tuple(payment for payment, _retentions, _segment_5_data, _tax_segments_b in prepared), dda)
        if isinstance(first, AccountPayment):
            _preflight_account_details(prepared, payments)
        elif isinstance(first, BoletoPayment):
            _preflight_boleto_details(prepared, dda)
        elif isinstance(first, (ConcessionPayment, FGTSPayment, *_TAX_SEGMENT_B_PAYMENTS)):
            _preflight_tax_segment_b_details(prepared)
    allow_alphanumeric = isinstance(first, (AccountPayment, BoletoPayment, PixTransferPayment))
    company = _company_fields(remittance.company, allow_alphanumeric=allow_alphanumeric)
    company_registration = (_registration_alphanumeric if allow_alphanumeric else _registration)(
        remittance.company.tax_id
    )
    details = []
    batch_method = None
    mixed_batch = "Separe os pagamentos por modalidade em lotes distintos."
    total = 0
    seen_numbers = set()
    for entry_index, entry in enumerate(payments):
        reference = None
        try:
            instruction = isinstance(entry, BradescoScheduleInstruction)
            if maintenance != instruction:
                raise _InvalidField("payments", "Envie as instruções de manutenção separadas das inclusões.")
            if instruction:
                payment, retentions, segment_5_data, tax_segments_b = entry.original_payment, (), None, ()
            else:
                payment, retentions, segment_5_data, tax_segments_b = prepared[entry_index]
            contributor_override = None
            if type(payment) is DarfContributorPayment:
                reference = _payment_reference(payment)
                payment, contributor_override = _darf_contributor(payment)
            if instruction and isinstance(payment, FGTSPayment):
                reference = payment.payer_reference
                raise _InvalidField("original_payment", "A manutenção de guias FGTS aguarda cobertura da remessa Bradesco.")
            if instruction and isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment)):
                reference = payment.payer_reference
                if entry.action != "cancel" and not (allow_tax_reschedule and entry.action == "reschedule"):
                    raise _InvalidField("action", "Os tributos Bradesco aceitam somente cancelamento; reagendamento exige perfil ACBr explícito.")
            if instruction and isinstance(payment, ConcessionPayment):
                reference = payment.payer_reference
                if entry.action != "cancel":
                    raise _InvalidField("action", "A arrecadação Bradesco aceita somente cancelamento.")
            if instruction and not (isinstance(
                payment, (AccountPayment, BradescoOrderPayment, ConcessionPayment, GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment),
            ) or (isinstance(payment, BoletoPayment) and payment.pix_key is None and payment.pix_txid is None)):
                raise _InvalidField("original_payment", "Informe um pagamento em conta, OP, boleto convencional ou arrecadação O.")
            # A manutenção transmite só o registro principal. Seu sequencial é atribuído após a seleção.
            sequence = 1 if instruction else len(details) + 1
            if isinstance(payment, BradescoOrderPayment):
                reference = payment.reference
                if (not isinstance(first, BradescoOrderPayment)
                        or isinstance(payment, BradescoCheckPayment) != isinstance(first, BradescoCheckPayment)):
                    raise _InvalidField("payments", mixed_batch)
                a, _b, cents = _bradesco_order_payment_segments(payment, sequence)
                records, method = (a,), _order_form(payment)
                if batch_method is not None and method != batch_method:
                    raise _InvalidField("payments", "Separe os pagamentos por modalidade em lotes distintos.")
            elif isinstance(payment, (AccountPayment, PixTransferPayment)):
                reference = payment.reference
                payment_class = PixTransferPayment if isinstance(payment, PixTransferPayment) else AccountPayment
                if not isinstance(first, payment_class):
                    raise _InvalidField("payments", mixed_batch)
                a, b, cents, method = _segments(payment, sequence, company_registration)
                if method == "05" and retentions:
                    raise _InvalidField("retentions", "As retenções Bradesco não aceitam crédito em poupança.")
                if method == "43" and retentions:
                    raise _InvalidField("retentions", "As retenções Bradesco não aceitam TED de mesma titularidade.")
                rich = _rich_b_entry(entry)
                b_records = _rich_b_records(rich, payment, sequence, method) if rich is not None else (b,)
                records = (a, *b_records, *(
                    _segment_c("237", 1, sequence + 1 + len(b_records) + offset, retention)
                    for offset, retention in enumerate(retentions)
                ))
                if segment_5_data is not None:
                    if not isinstance(payment, AccountPayment):
                        raise _InvalidField("payment", "O segmento 5 Bradesco não aceita Pix.")
                    if method == "05":
                        raise _InvalidField("payment", "O segmento 5 Bradesco não aceita crédito em poupança.")
                    if method == "43":
                        raise _InvalidField("payment", "O segmento 5 Bradesco não aceita TED de mesma titularidade.")
                    records += (_segment_5(segment_5_data, sequence + len(records), payment, method),)
                if isinstance(payment, AccountPayment) and payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Crédito interno, TED e DOC exigem lotes distintos.")
                if isinstance(payment, AccountPayment) and batch_method is not None and method != batch_method:
                    if {method, batch_method} <= {"03", "43"}:
                        raise _InvalidField(
                            "transfer_method", "Separe TED ordinária e TED de mesma titularidade em lotes distintos.",
                        )
                    raise _InvalidField("account_type", "Separe crédito em conta corrente e poupança em lotes distintos.")
            elif isinstance(payment, BoletoPayment):
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", mixed_batch)
                records, method, cents = _bradesco_boleto(payment, sequence)
                if not instruction and method in ("30", "31"):
                    _append_j53(records, payment, sequence, "237", remittance.company, dda,
                                tax_id_formatter=_tax_id_alphanumeric)
                if segment_5_data is not None:
                    if method not in ("30", "31"):
                        raise _InvalidField("payment", "O segmento 5 Bradesco exige boleto convencional.")
                    records.append(_segment_5(segment_5_data, sequence + len(records), payment, method))
                if batch_method is not None and method != batch_method:
                    raise _InvalidField("barcode", "Separe os títulos próprios, de outros bancos e Pix em lotes distintos.")
            elif isinstance(payment, ConcessionPayment):
                reference = payment.payer_reference
                if not concession_batch:
                    raise _InvalidField("payments", mixed_batch)
                detail, cents = _concession_segment(payment, sequence, "237")
                records, method = (detail,), "11"
            elif isinstance(payment, FGTSPayment):
                reference = payment.payer_reference
                if not fgts_batch:
                    raise _InvalidField("payments", mixed_batch)
                records, cents = _fgts_segments(payment, sequence)
                method = "11"
            elif isinstance(payment, GareSpPayment):
                reference = payment.payer_reference
                if not gare_sp_batch:
                    raise _InvalidField("payments", mixed_batch)
                if not isinstance(payment.tax_type, str):
                    raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para a GARE-SP Bradesco.")
                tax_code = _GARE_SP_TAX_CODES.get(payment.tax_type)
                if tax_code is None:
                    raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para a GARE-SP Bradesco.")
                if batch_method is not None and tax_code != batch_method:
                    raise _InvalidField("payments", "Separe as GARE-SP por modalidade em lotes distintos.")
                detail, cents = _gare_sp_segment(payment, sequence, tax_code)
                records = _tax_segment_b_records(detail, tax_segments_b, sequence)
                method = tax_code
            elif isinstance(payment, DarfSimplesPayment):
                reference = payment.payer_reference
                if not darf_simples_batch:
                    raise _InvalidField("payments", mixed_batch)
                detail, cents, method = _darf_simples_segment(payment, sequence, contributor_override=contributor_override,
                                                               allow_alphanumeric_cnpj=allow_alphanumeric_tax_cnpj)
                records = _tax_segment_b_records(detail, tax_segments_b, sequence)
            elif isinstance(payment, (GpsPayment, DarfPayment)):
                reference = payment.payer_reference
                if not tax_batch or isinstance(payment, GpsPayment) != isinstance(first, GpsPayment):
                    raise _InvalidField("payments", mixed_batch)
                detail, cents, method = _tax_segment(payment, sequence, contributor_override=contributor_override,
                                                     allow_alphanumeric_cnpj=allow_alphanumeric_tax_cnpj)
                records = _tax_segment_b_records(detail, tax_segments_b, sequence)
            else:
                raise _InvalidField("payments", "Informe um pagamento em conta, Pix por chave, boleto, concessionária, FGTS, GARE-SP, GPS ou DARF.")
            if segment_5_data is not None and isinstance(payment, (ConcessionPayment, FGTSPayment, *_TAX_SEGMENT_B_PAYMENTS)):
                records = (*records, _segment_5(segment_5_data, sequence + len(records), payment, method))
            if instruction:
                records = (_schedule_record(entry, records[0], len(details) + 1, seen_numbers,
                                            allow_tax_reschedule=allow_tax_reschedule),)
        except _InvalidField as error:
            error.reference = reference
            raise
        details.extend(records)
        batch_method = method
        total += cents
    pix = batch_method in ("45", "47")
    account_batch = isinstance(first, (AccountPayment, BradescoOrderPayment, PixTransferPayment))
    collection_batch = concession_batch or fgts_batch or gare_sp_batch or darf_simples_batch or tax_batch
    if collection_batch:
        service, layout = "22", "012"
    else:
        service, layout = "20", "045" if account_batch else "040"
    header = _bradesco_payment_header(remittance, company, pix=pix)
    batch = _bradesco_payment_batch(
        company, service, batch_method, layout, payment_indicator=pix or account_batch or collection_batch,
    )
    return _finish_transfer_file("237", header, batch, details, total)


def _build_acbr_darj(remittance: PaymentRemittance | None, dda: bool) -> bytes:
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O modo de teste do Bradesco depende do convênio e não é indicado no arquivo.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    _validate_dda_flag(dda)
    if dda:
        raise _InvalidField("dda", "O perfil DARJ ACBr não aceita vínculo DDA.")
    payments, complements = _compatibility_tax_complements(remittance.payments, (DarjPayment,))
    payments = _require_acbr_darj_payments(
        payments, mixed_message="DARJ exige um lote exclusivo no Bradesco.",
    )
    company = _company_fields(remittance.company)
    header = _record(
        "23700000", " " * 9, company, "BANCO BRADESCO S.A".ljust(30), " " * 10,
        "1", _date_field(generated, "generated_at"), generated.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "089", "01600", "   ", " " * 66,
    )
    details, batch_form, total = _acbr_darj_batch_details(
        payments, "237", mixed_message="DARJ exige um lote exclusivo no Bradesco.",
    )
    details = _attach_compatibility_tax_complements(details, payments, complements)
    batch = _record(
        "23700011C", "22", batch_form, "040", " ", company, " " * 70, "00000", " " * 35,
        "0" * 8, " " * 20,
    )
    return _finish_transfer_file("237", header, batch, details, total)


def _batch_header_options(row: str, message: str | None, address: PostalAddress | None) -> str:
    """Acrescenta mensagem e endereço preservando os demais campos do lote."""
    message_field = row[102:142] if message in (None, "") else _text(message, 40, "batch_message")
    address_field = row[142:222] if address is None else _batch_address_fields(address)
    return row[:102] + message_field + address_field + row[222:]


def _single_batch_header_options(content: bytes, message: str | None, address: PostalAddress | None) -> bytes:
    if message is None and address is None:
        return content
    rows = content.decode("ascii").splitlines()
    rows[1] = _batch_header_options(rows[1], message, address)
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def _build_batches(
    remittances: tuple[PaymentRemittance, ...], *, dda: bool, darj_profile: bool, vehicle_tax_profile: bool,
    payroll_batches: tuple[int, ...] = (), payroll_maintenance_batches: tuple[int, ...] = (),
    allow_alphanumeric_tax_cnpj: bool = False, allow_tax_reschedule: bool = False,
    batch_messages: tuple[str | None, ...] | None = None,
    company_addresses: tuple[PostalAddress | None, ...] | None = None,
) -> bytes:
    remittances = _require_batch_remittances(remittances)
    for values, field in ((batch_messages, "batch_messages"), (company_addresses, "company_addresses")):
        if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
            raise _InvalidField(field, "Informe uma entrada por lote.")
    if (not isinstance(payroll_batches, tuple)
            or any(type(index) is not int or not 1 <= index <= len(remittances) for index in payroll_batches)
            or len(set(payroll_batches)) != len(payroll_batches)):
        raise _InvalidField("payroll_batches", "Informe números únicos de lotes de folha existentes, a partir de 1.")
    if (not isinstance(payroll_maintenance_batches, tuple)
            or any(type(index) is not int or not 1 <= index <= len(remittances) for index in payroll_maintenance_batches)
            or len(set(payroll_maintenance_batches)) != len(payroll_maintenance_batches)
            or set(payroll_batches) & set(payroll_maintenance_batches)):
        raise _InvalidField("payroll_maintenance_batches", "Informe lotes de manutenção de folha válidos e distintos da inclusão.")
    selected_payroll = frozenset(payroll_batches) | frozenset(payroll_maintenance_batches)
    _validate_dda_flag(dda)
    if selected_payroll and dda:
        raise _InvalidField("dda", "O vínculo DDA não é aplicável aos lotes de folha.")
    if (darj_profile or vehicle_tax_profile) and len(selected_payroll) == len(remittances):
        raise _InvalidField("payroll_batches", "O perfil tributário exige ao menos um lote tributário.")
    if darj_profile:
        builder = partial(_build_acbr_darj, dda=dda)
    elif vehicle_tax_profile:
        builder = partial(_build_febraban_vehicle_tax, dda=dda, allow_maintenance=allow_tax_reschedule)
    else:
        builder = partial(_build, dda=dda, allow_alphanumeric_tax_cnpj=allow_alphanumeric_tax_cnpj,
                          allow_tax_reschedule=allow_tax_reschedule)
    seen_numbers: set[str] = set()
    files = [(_build_payroll(remittance, maintenance=index in payroll_maintenance_batches, seen_numbers=seen_numbers)
              if index in selected_payroll else builder(remittance))
             .decode("ascii").splitlines() for index, remittance in enumerate(remittances, 1)]
    for index, rows in enumerate(files):
        message = None if batch_messages is None else batch_messages[index]
        address = None if company_addresses is None else company_addresses[index]
        rows[1] = _batch_header_options(rows[1], message, address)
    if allow_tax_reschedule:
        tax_instructions: set[tuple[str, str]] = set()
        for rows in files:
            form = rows[1][11:13]
            if form not in ("16", "17", "18", "22", "23", "24", "25", "26", "27"):
                continue
            for row in rows[2:-2]:
                if row[7] != "3" or row[13] != "N" or row[14:17] not in ("519", "999"):
                    continue
                identity = (form, row[37:57])
                if identity in tax_instructions:
                    raise _InvalidField("our_number", "O arquivo contém mais de uma instrução para o mesmo Nosso Número e modalidade tributária.")
                tax_instructions.add(identity)
    forms = [rows[1][11:13] for rows in files]
    pix_forms = {"45", "47"}
    if any(form in pix_forms for form in forms) and not all(form in pix_forms for form in forms):
        raise _InvalidField("remittances", "Separe os lotes Pix das demais formas de pagamento.")
    header = files[0][0]
    if any(rows[0] != header for rows in files[1:]):
        raise _InvalidField("remittances", "As remessas multilote devem usar o mesmo header de arquivo.")
    return _assemble_batches("237", header, [rows[1:-1] for rows in files], "000000" + " " * 205)


class BradescoPagForGenerator:
    """Gera um lote Multipag de pagamentos ou instruções de manutenção."""

    def generate_payroll(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                         company_address: PostalAddress | None = None) -> GenerationResult:
        """Gera a inclusão de folha Bradesco em ``237/089/C/30/01/045``."""
        try:
            return GenerationResult(content=_single_batch_header_options(
                _build_payroll(remittance), batch_message, company_address,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_payroll_maintenance(self, remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                                     company_address: PostalAddress | None = None) -> GenerationResult:
        """Gera instruções A de folha; a aceitação depende do convênio Bradesco."""
        try:
            return GenerationResult(content=_single_batch_header_options(
                _build_payroll(remittance, maintenance=True), batch_message, company_address,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False, darj_profile: str | None = None,
        tax_profile: str | None = None, tax_reschedule_profile: str | None = None,
        batch_message: str | None = None, company_address: PostalAddress | None = None,
    ) -> GenerationResult:
        if tax_reschedule_profile not in (None, "acbr_compatibility"):
            return GenerationResult(errors=(Diagnostic("invalid_field", "Perfil de reagendamento tributário inválido.", "tax_reschedule_profile"),))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        federal_tax = tax_profile == "acbr_compatibility"
        tax = _resolve_febraban_vehicle_tax_compatibility(None if federal_tax else tax_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if darj and (tax or federal_tax):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile",
            ),))
        if tax_reschedule_profile and darj:
            return GenerationResult(errors=(Diagnostic("invalid_field", "O reagendamento tributário ACBr não cobre DARJ.", "tax_reschedule_profile"),))
        try:
            if not isinstance(remittance, PaymentRemittance):
                raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
            if darj:
                content = _build_acbr_darj(remittance, dda)
            elif tax:
                content = _build_febraban_vehicle_tax(remittance, dda, allow_maintenance=tax_reschedule_profile is not None)
            else:
                content = _build(remittance, dda, allow_alphanumeric_tax_cnpj=federal_tax,
                                 allow_tax_reschedule=tax_reschedule_profile is not None)
            return GenerationResult(content=_single_batch_header_options(content, batch_message, company_address))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(
        self, remittances: tuple[PaymentRemittance, ...], *, dda: bool = False, darj_profile: str | None = None,
        tax_profile: str | None = None, payroll_batches: tuple[int, ...] = (),
        payroll_maintenance_batches: tuple[int, ...] = (), tax_reschedule_profile: str | None = None,
        batch_messages: tuple[str | None, ...] | None = None,
        company_addresses: tuple[PostalAddress | None, ...] | None = None,
    ) -> GenerationResult:
        """Gera um arquivo Multipag Bradesco com lotes independentes de contexto comum."""
        if tax_reschedule_profile not in (None, "acbr_compatibility"):
            return GenerationResult(errors=(Diagnostic("invalid_field", "Perfil de reagendamento tributário inválido.", "tax_reschedule_profile"),))
        darj = _resolve_acbr_darj_compatibility(darj_profile)
        federal_tax = tax_profile == "acbr_compatibility"
        tax = _resolve_febraban_vehicle_tax_compatibility(None if federal_tax else tax_profile)
        if isinstance(darj, Diagnostic):
            return GenerationResult(errors=(darj,))
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        if darj and (tax or federal_tax):
            return GenerationResult(errors=(Diagnostic(
                "invalid_field", "Não combine tax_profile com darj_profile.", "tax_profile",
            ),))
        if tax_reschedule_profile and darj:
            return GenerationResult(errors=(Diagnostic("invalid_field", "O reagendamento tributário ACBr não cobre DARJ.", "tax_reschedule_profile"),))
        try:
            return GenerationResult(content=_build_batches(
                remittances, dda=dda, darj_profile=darj, vehicle_tax_profile=tax, payroll_batches=payroll_batches,
                payroll_maintenance_batches=payroll_maintenance_batches, allow_alphanumeric_tax_cnpj=federal_tax,
                allow_tax_reschedule=tax_reschedule_profile is not None,
                batch_messages=batch_messages, company_addresses=company_addresses,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
