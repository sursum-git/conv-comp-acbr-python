"""Remessa Banco do Brasil CNAB 240, versão 003, para crédito em conta, boletos e guias."""

from dataclasses import replace
from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _account, _assemble_batches, _cents, _date_field, _digits,
    _identifier, _record, _registration, _registration_alphanumeric, _require_account_representation,
    _require_batch_remittances, _tax_id, _tax_id_alphanumeric, _text, _transfer,
)
from ._cnab240_boleto import _boleto_segments, _reject_unsupported_dda
from ._cnab240_batch_address import _batch_address_fields
from ._cnab240_darj import _darj_segment
from ._cnab240_federal_tax import _darf_contributor, _federal_tax_segment, _resolve_acbr_federal_tax_compatibility
from ._cnab240_fgts import _fgts_w1_segment
from ._cnab240_segment_c import _segment_c
from ._cnab240_supplier import _acbr_supplier_segment_b_record, _concession_segment
from ._pix import _STATIC_KEY, _pix_address_kind, _pix_registration, _transfer_b_fields, _transfer_txid_message_fields
from .bb_complementary import _bb_information_records
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, AccountPayment, BankAccount, BBAccountMessagePayment, BBAccountScheduleCancellation, BBJudicialDepositPayment, BBPaymentWithComplementaryInformation,
    BBRetentionPayment, BBTaxSegmentBPayment, BBTedPayment, Beneficiary, BoletoPayment,
    Cnab240Retention, Company, ConcessionPayment,
    DarfContributorPayment, DarfPayment, DarfSimplesPayment,
    DarjPayment, DpvatPayment, FGTSPayment, GareSpPayment, GpsPayment, IpvaPayment, LicensingPayment,
    IdentifiedParty, PaymentRemittance, PixTransferPayment, PostalAddress,
)


_GARE_SP_TAX_CODES = {"ICMS": "22", "DR": "23", "ITCMD": "24"}
_FGTS_REVENUE_CODES = {"0327", "0337", "0345"}
_MAX_DETAIL_RECORDS = 99_999
_MAX_FILE_RECORDS = 999_999


def _retention_payment(entry: BBRetentionPayment) -> tuple[AccountPayment, tuple[Cnab240Retention, ...]]:
    payment = entry.payment.payment if isinstance(entry.payment, AcbrSupplierSegmentBPayment) else entry.payment
    if isinstance(payment, BBTedPayment):
        payment = payment.payment
    if not isinstance(payment, AccountPayment):
        raise _InvalidField("payment", "Informe um pagamento em conta para as retenções do Banco do Brasil.")
    retentions = entry.retentions
    if (not isinstance(retentions, tuple) or not retentions
            or not all(isinstance(retention, Cnab240Retention) for retention in retentions)):
        error = _InvalidField("retentions", "Informe uma tupla não vazia de retenções CNAB 240.")
        error.reference = payment.reference
        raise error
    return payment, retentions


def _unpack_payment(entry: object) -> tuple[object, tuple[Cnab240Retention, ...]]:
    if isinstance(entry, BBRetentionPayment):
        return _retention_payment(entry)
    if isinstance(entry, AcbrSupplierSegmentBPayment):
        payment = entry.payment.payment if isinstance(entry.payment, BBTedPayment) else entry.payment
        if not isinstance(payment, AccountPayment):
            raise _InvalidField("payment", "O segmento B de fornecedor BB exige um pagamento em conta.")
        return payment, ()
    if isinstance(entry, BBTedPayment):
        if not isinstance(entry.payment, AccountPayment):
            raise _InvalidField("payment", "A TED BB exige um pagamento em conta.")
        return entry.payment, ()
    return entry, ()


def _ted_entry(entry: object) -> BBTedPayment | None:
    if isinstance(entry, (BBRetentionPayment, BBAccountScheduleCancellation)):
        entry = entry.payment if isinstance(entry, BBRetentionPayment) else entry.original_payment
    if isinstance(entry, AcbrSupplierSegmentBPayment):
        entry = entry.payment
    if not isinstance(entry, BBTedPayment):
        return None
    if entry.form not in ("41", "43"):
        error = _InvalidField("form", "Informe 41 ou 43 para a forma TED BB.")
        error.reference = getattr(entry.payment, "reference", None)
        raise error
    return entry


def _rich_b_entry(entry: object) -> AcbrSupplierSegmentBPayment | None:
    if isinstance(entry, BBRetentionPayment):
        entry = entry.payment
    return entry if isinstance(entry, AcbrSupplierSegmentBPayment) else None


def _preflight_retention_details(payments: tuple[tuple[object, tuple[Cnab240Retention, ...]], ...],
                                 rich_entries: tuple[AcbrSupplierSegmentBPayment | None, ...],
                                 ted_entries: tuple[BBTedPayment | None, ...], company: Company | None) -> None:
    """Valida e conta A/B/C antes de formatar os cabeçalhos do Banco do Brasil."""
    detail_count = 0
    for (payment, retentions), rich_entry, ted_entry in zip(payments, rich_entries, ted_entries):
        if not isinstance(payment, AccountPayment):
            continue
        try:
            records, _cents_value, _method = _segment_with_rich_b(payment, detail_count + 1, rich_entry, company=company,
                                                                  ted_form=ted_entry.form if ted_entry else None)
            for offset, retention in enumerate(retentions):
                _segment_c("001", 1, detail_count + len(records) + offset + 1, retention,
                           allow_payment_account=False)
        except _InvalidField as error:
            if error.reference is None:
                error.reference = payment.reference
            raise
        detail_count += len(records) + len(retentions)
        if detail_count > _MAX_DETAIL_RECORDS:
            error = _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
            error.reference = payment.reference
            raise error


def _company_fields(remittance: PaymentRemittance, *, pix: bool = False, alphanumeric_registration: bool = False) -> str:
    company = remittance.company
    if not isinstance(company, Company):
        raise _InvalidField("company", "Empresa obrigatória.")
    if not isinstance(company.bank_account, BankAccount):
        raise _InvalidField("bank_account", "Conta da empresa obrigatória.")
    _require_account_representation(company.bank_account, allowed_types=(None, "01"))
    if company.bank_account.bank_code != "001":
        raise _InvalidField("bank_code", "A conta de origem deve pertencer ao Banco do Brasil (001).")
    registration = (_pix_registration(company.tax_id) if pix else
                    _registration_alphanumeric(company.tax_id) if alphanumeric_registration else _registration(company.tax_id))
    return "".join((
        registration,
        _digits(company.agreement_code, 9, "agreement_code"), "0126", " " * 5,
        "TS" if remittance.test_mode else "  ",
        _account(company.bank_account, "0"), _text(company.name, 30, "name"),
    ))


def _account_b_segment(tax_id: str, index: int, ispb_field: str, *, alphanumeric: bool = False) -> str:
    return _record(
        "00100013", f"{index:05d}", "B   ",
        _registration_alphanumeric(tax_id) if alphanumeric else _registration(tax_id),
        " " * 30, "0" * 5, " " * 50, "0" * 5, " " * 5, "0" * 83,
        " " * 15, "0", "0" * 6, ispb_field,
    )


def _account_message_record(line: str, message: str) -> str:
    """Preenche informação 2 sem sobrescrever o indicador de poupança BB."""
    savings = line[177:179] == "11"
    text = _identifier(message, 38 if savings else 40, "message")
    if not savings and text[:2] == "11":
        raise _InvalidField("message", "A mensagem não pode começar com 11, reservado à poupança BB.")
    information = ("11" if savings else "") + text
    return line[:177] + information + line[217:]


def _judicial_segments(entry: BBJudicialDepositPayment, index: int, *, movement: str) -> tuple[tuple[str, ...], int]:
    payment = entry.payment
    if not isinstance(payment, AccountPayment) or not isinstance(payment.beneficiary, Beneficiary):
        raise _InvalidField("payment", "Informe o pagamento em conta e o favorecido do depósito judicial.")
    account = payment.beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta judicial favorecida.")
    _require_account_representation(account, allowed_types=(None, "01"))
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    if destination == "000":
        raise _InvalidField("bank_code", "Informe o código do banco favorecido.")
    if not _digits(account.branch_number, 5, "branch_number").strip("0"):
        raise _InvalidField("branch_number", "Informe a agência da conta judicial favorecida.")
    if not _digits(account.account_number, 12, "account_number").strip("0"):
        raise _InvalidField("account_number", "Informe a conta judicial favorecida.")
    chamber = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    if destination == "001" and account.branch_account_digit is not None:
        raise _InvalidField("branch_account_digit", "Omitir o DV combinado para favorecido do Banco do Brasil.")
    if (chamber, payment.transfer_method) not in (("018", "TED"), ("988", "TED"), ("700", "DOC")):
        raise _InvalidField("clearing_house_code", "Informe câmara e método TED/DOC previstos no leiaute judicial BB.")
    if payment.transfer_code is not None:
        raise _InvalidField("transfer_code", "O leiaute judicial BB reserva a finalidade DOC/TED em branco.")
    if type(payment.bb_conventional_b) is not bool:
        raise _InvalidField("bb_conventional_b", "A opção de segmento B deve ser booleana.")
    if chamber == "988":
        ispb = _digits(payment.ispb, 8, "ispb", exact=True)
        if (ispb == "00000000") != (destination == "001"):
            raise _InvalidField("ispb", "O ISPB 00000000 identifica o Banco do Brasil (001).")
    elif payment.ispb is not None:
        raise _InvalidField("ispb", "O ISPB só é aceito para TED pela câmara 988.")
    else:
        ispb = " " * 8
    identifier = _identifier(entry.judicial_identifier, 40, "judicial_identifier")
    cents = _cents(payment.amount)
    a = _record(
        "00100013", f"{index:05d}", "A" + movement, chamber, destination,
        _account(account, account.branch_account_digit), _text(payment.beneficiary.name, 30, "name"),
        _text(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, identifier, " " * 12, "0" * 11,
    )
    include_b = chamber == "988" or payment.bb_conventional_b
    if index + include_b > _MAX_DETAIL_RECORDS:
        raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
    _tax_id(payment.beneficiary.tax_id)
    return ((a, _account_b_segment(payment.beneficiary.tax_id, index + 1, ispb)) if include_b else (a,)), cents


def _segment(payment: AccountPayment, index: int, *, movement: str = "000",
             company: Company | None = None, ted_form: str | None = None) -> tuple[tuple[str, ...], int, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Favorecido obrigatório.")
    account = beneficiary.bank_account
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Conta do favorecido obrigatória.")
    _require_account_representation(account, allowed_types=(None, "01", "03"))
    _registration_alphanumeric(beneficiary.tax_id)
    destination = _digits(account.bank_code, 3, "bank_code", exact=True)
    if destination == "001" and account.branch_account_digit is not None:
        raise _InvalidField("branch_account_digit", "Omitir o DV combinado para favorecido do Banco do Brasil.")
    savings = account.account_type == "03"
    if savings and (destination != "001" or payment.transfer_method is not None
                    or payment.transfer_code is not None or payment.ispb is not None):
        raise _InvalidField("account_type", "A poupança BB exige crédito interno sem TED, DOC ou ISPB.")
    if savings and payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito em poupança BB.")
    if type(payment.bb_conventional_b) is not bool:
        raise _InvalidField("bb_conventional_b", "A opção de segmento B convencional deve ser booleana.")
    ispb_ted = payment.clearing_house_code == "988"
    if ispb_ted and destination == "001":
        raise _InvalidField("clearing_house_code", "A câmara 988 exige TED para banco externo.")
    if ispb_ted and payment.transfer_method != "TED":
        raise _InvalidField("transfer_method", "A câmara 988 exige TED.")
    method, doc, ted = _transfer(payment, destination, "001", ted_chambers=("018", "988"))
    if ted_form is not None:
        if ted_form not in ("41", "43"):
            raise _InvalidField("form", "Informe 41 ou 43 para a forma TED BB.")
        if payment.transfer_method != "TED" or destination == "001":
            raise _InvalidField("form", "A forma 41 ou 43 exige TED para outro banco.")
        if payment.clearing_house_code != "018":
            raise _InvalidField("clearing_house_code", "As formas 41/43 exigem câmara 018 neste perfil BB.")
        if not isinstance(company, Company):
            raise _InvalidField("company", "Informe a empresa para verificar a titularidade da TED BB.")
        same_owner = _registration_alphanumeric(beneficiary.tax_id) == _registration_alphanumeric(company.tax_id)
        if same_owner != (ted_form == "43"):
            raise _InvalidField("form", "Use 43 para mesma titularidade e 41 para titularidade diferente.")
        method = ted_form
    if savings:
        method = "05"
    if ispb_ted and payment.bb_conventional_b:
        raise _InvalidField("bb_conventional_b", "TED pela câmara 988 já utiliza o segmento B com ISPB.")
    if ispb_ted and payment.ispb is None:
        raise _InvalidField("ispb", "Informe o ISPB para TED pela câmara 988.")
    if not ispb_ted and payment.ispb is not None:
        raise _InvalidField("ispb", "O ISPB só é aceito para TED pela câmara 988.")
    include_b = ispb_ted or payment.bb_conventional_b
    if any(char.isalpha() for char in beneficiary.tax_id) and not include_b:
        raise _InvalidField("bb_conventional_b", "O CNPJ alfanumérico do favorecido exige segmento B convencional.")
    if index + include_b > _MAX_DETAIL_RECORDS:
        raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
    cents = _cents(payment.amount)
    clearing_house = _digits(payment.clearing_house_code, 3, "clearing_house_code", exact=True)
    line = _record(
        "00100013", f"{index:05d}", "A" + movement, clearing_house,
        destination, _account(account, account.branch_account_digit),
        _text(beneficiary.name, 30, "name"), _text(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "BRL", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, ("11" + " " * 38 if savings else " " * 40), doc, ted,
        " " * 5, "0" * 11,
    )
    if not include_b:
        return (line,), cents, method
    ispb_field = _digits(payment.ispb, 8, "ispb", exact=True) if ispb_ted else " " * 8
    return (line, _account_b_segment(beneficiary.tax_id, index + 1, ispb_field, alphanumeric=True)), cents, method


class _BBRichBLayout:
    """Cauda B convencional do writer ACBr; não representa ISPB da câmara 988."""

    bank = "001"

    @staticmethod
    def acbr_supplier_segment_b_tail(segment: AcbrSupplierSegmentB, form: str, government_unit: str) -> str:
        if segment.ispb is not None:
            raise _InvalidField("ispb", "O B convencional BB de compatibilidade reserva ISPB em branco.")
        return _digits(segment.beneficiary_notice, 1, "beneficiary_notice", exact=True) + government_unit + " " * 8


def _segment_with_rich_b(payment: AccountPayment, index: int,
                         entry: AcbrSupplierSegmentBPayment | None, *, company: Company | None = None,
                         ted_form: str | None = None) -> tuple[tuple[str, ...], int, str]:
    """Acrescenta a lista B explícita sem mudar o comportamento do B padrão."""
    if entry is None:
        return _segment(payment, index, company=company, ted_form=ted_form)
    segments = entry.segments_b
    if not isinstance(segments, tuple) or not all(isinstance(item, AcbrSupplierSegmentB) for item in segments):
        raise _InvalidField("segments_b", "Informe uma tupla de segmentos B de compatibilidade ACBr.")
    if not segments:
        return _segment(payment, index, company=company, ted_form=ted_form)
    if type(payment.bb_conventional_b) is not bool:
        raise _InvalidField("bb_conventional_b", "A opção de segmento B convencional deve ser booleana.")
    if payment.clearing_house_code == "988":
        raise _InvalidField("segments_b", "O B de compatibilidade ACBr não representa ISPB da câmara 988.")
    if index + int(payment.bb_conventional_b) + len(segments) > _MAX_DETAIL_RECORDS:
        raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
    # O B explícito satisfaz a exigência para CNPJ alfanumérico; o B neutro só é mantido se solicitado.
    base, cents, form = _segment(replace(payment, bb_conventional_b=True), index, company=company, ted_form=ted_form)
    records = list(base if payment.bb_conventional_b else base[:1])
    for segment in segments:
        if _registration_alphanumeric(segment.tax_id) != _registration_alphanumeric(payment.beneficiary.tax_id):
            raise _InvalidField("tax_id", "O documento do segmento B deve corresponder ao favorecido.")
        records.append(_acbr_supplier_segment_b_record(
            segment, index + len(records), _BBRichBLayout(), form,
            registration_fn=_registration_alphanumeric,
        ))
    return tuple(records), cents, form


def _pix_segments(payment: PixTransferPayment, sequence: int) -> tuple[tuple[str, str], int]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, (IdentifiedParty, Beneficiary)):
        raise _InvalidField("beneficiary", "Informe o nome e a inscrição do favorecido Pix.")
    if payment.message != "":
        raise _InvalidField("message", "O BB reserva a informação 11 em branco na transferência Pix.")
    # O BB divide o Seu Número em documentos dos extratos (6 + 6) e controle da empresa (8).
    reference = _digits(payment.reference, 20, "reference", exact=True)
    cents = _cents(payment.amount)
    if payment.pix_key is None:
        if not isinstance(beneficiary, Beneficiary) or not isinstance(beneficiary.bank_account, BankAccount):
            raise _InvalidField("beneficiary", "Pix por dados bancários exige favorecido com conta.")
        account = beneficiary.bank_account
        _require_account_representation(account, allowed_types=("01", "02", "03"))
        destination = _digits(account.bank_code, 3, "bank_code", exact=True)
        if not _digits(account.account_number, 12, "account_number").strip("0"):
            raise _InvalidField("account_number", "Informe a conta identificável do favorecido.")
        if destination == "001" and account.branch_account_digit is not None:
            raise _InvalidField("branch_account_digit", "Omitir o DV combinado para favorecido do Banco do Brasil.")
        if destination == "000":
            ispb = _digits(payment.ispb, 8, "ispb", exact=True)
            if ispb == "00000000":
                raise _InvalidField("ispb", "Informe ISPB identificável quando o banco não tiver código COMPE.")
        else:
            if payment.ispb is not None:
                raise _InvalidField("ispb", "Informe ISPB somente para instituição sem código COMPE.")
            ispb = "0" * 8
        account_fields = destination + _account(account, account.branch_account_digit,
                                                  allow_blank_branch_digit=True, allow_blank_account_digit=True)
        fields = ("B005" + _pix_registration(beneficiary.tax_id)
                  + _transfer_txid_message_fields(payment, txid_width=35, message_width=60, allow_txid=True)
                  + account.account_type.ljust(99))
    else:
        account_fields = "0" * 8 + " " + "0" * 12 + "  "
        fields = _transfer_b_fields(payment, _pix_registration(beneficiary.tax_id), static_keys=_STATIC_KEY,
                                    reserved_width=35, message_width=60, key_width=99, allow_txid=True,
                                    allow_ispb=True, document_in_registration_only=True, numeric_key_code=True)
        ispb = "0" * 8 if payment.ispb is None else _digits(payment.ispb, 8, "ispb", exact=True)
    a = _record("00100013", f"{sequence:05d}", "A000009", account_fields,
                _text(beneficiary.name, 30, "name"), reference, _date_field(payment.payment_date, "payment_date"),
                "BRL", "0" * 15, f"{cents:015d}", " " * 20, "0" * 23, " " * 52, "0" * 11)
    b = _record("00100013", f"{sequence + 1:05d}", fields, "0" * 6, ispb)
    return (a, b), cents


def _tax_references(payment, movement: str) -> tuple[str, str]:
    bank_reference = _identifier if movement == "999" else _text
    return _text(payment.payer_reference, 20, "payer_reference"), bank_reference(payment.our_number, 20, "our_number")


def _bb_federal_tax_segment(payment: GpsPayment | DarfPayment | DarfSimplesPayment, index: int,
                            movement: str, contributor_override: tuple[str, str] | None = None,
                            *, allow_alphanumeric_cnpj: bool = False) -> tuple[str, int]:
    revenue_code = "6106" if isinstance(payment, DarfSimplesPayment) else payment.revenue_code
    return _federal_tax_segment(
        payment, index, "001", _digits(revenue_code, 6, "revenue_code"),
        *_tax_references(payment, movement), "0" * 10, movement=movement,
        darf_contributor_override=contributor_override, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj,
    )


def _bb_fgts_segments(payment: FGTSPayment, sequence: int, *, movement: str = "000") -> tuple[tuple[str, str], int]:
    revenue = _digits(payment.revenue_code, 4, "revenue_code")
    if revenue not in _FGTS_REVENUE_CODES:
        raise _InvalidField("revenue_code", "Informe a receita 0327, 0337 ou 0345 para o FGTS Banco do Brasil.")
    barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if barcode[0] != "8" or barcode[1] != "5" or barcode[15:19] != "0182":
        raise _InvalidField("barcode", "Informe o código FGTS de arrecadação 5 do convênio Caixa 0182.")
    concession = ConcessionPayment(
        barcode, payment.concessionaire_name, payment.due_date, payment.payment_date,
        payment.payment_amount, payment.payer_reference, payment.our_number,
    )
    detail, cents = _concession_segment(concession, sequence, "001", occurrences="0" * 10, movement=movement)
    return (detail, _fgts_w1_segment(payment, sequence + 1, "001", occurrences="0" * 10)), cents


def _gare_sp_segment(payment: GareSpPayment, index: int, tax_code: str, movement: str) -> tuple[str, int]:
    if payment.receipt_messages != ():
        raise _InvalidField("receipt_messages", "O gerador do Banco do Brasil não oferece mensagens na GARE-SP.")
    revenue_code = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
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
        "00100013", f"{index:05d}", "N", movement,
        *_tax_references(payment, movement),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{total:015d}",
        revenue_code, document_type, document, tax_code, _date_field(payment.due_date, "due_date"),
        _digits(payment.state_registration, 12, "state_registration"), _digits(payment.label_number, 13, "label_number"),
        reference, _digits(payment.installment_number, 13, "installment_number"),
        f"{revenue:015d}", f"{interest:014d}", f"{penalty:014d}", " ", "0" * 10,
    )
    return detail, total


def _bb_darj_segment(payment: DarjPayment, index: int, movement: str) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    registration = _digits(payment.state_registration, 8, "state_registration", exact=True)
    origin = _digits(payment.origin_document, 16, "origin_document")
    period = _digits(payment.period_or_installment, 6, "period_or_installment", exact=True)
    if not "01" <= period[:2] <= "12":
        raise _InvalidField("period_or_installment", "Informe o período MMAAAA com mês de 01 a 12.")
    payer_reference, our_number = _tax_references(payment, movement)
    return _darj_segment(
        payment, index, "001", revenue=revenue, payer_reference=payer_reference,
        our_number=our_number, registration=registration, origin=origin,
        period=period, occurrences="0" * 10, movement=movement,
    )


def _vehicle_tax_segment(
    payment: IpvaPayment | DpvatPayment | LicensingPayment, index: int, form: str, movement: str,
) -> tuple[str, int]:
    revenue = _digits(payment.revenue_code, 6, "revenue_code")
    document = _tax_id(payment.taxpayer_tax_id, "taxpayer_tax_id")
    document_type = "01" if len(payment.taxpayer_tax_id) == 14 else "02"
    cents = _cents(payment.amount)
    withdrawal_option = (
        _text(payment.withdrawal_option, 1, "withdrawal_option") if isinstance(payment, LicensingPayment) else ""
    )
    detail = _record(
        "00100013", f"{index:05d}", "N", movement,
        *_tax_references(payment, movement),
        _text(payment.taxpayer_name, 30, "taxpayer_name"),
        _date_field(payment.payment_date, "payment_date"), f"{cents:015d}",
        revenue, document_type, document, form, _digits(payment.exercise, 4, "exercise", exact=True),
        _digits(payment.renavam, 9, "renavam"), _text(payment.state, 2, "state"),
        _digits(payment.municipality, 5, "municipality"), _text(payment.plate, 7, "plate"),
        _text(payment.payment_option, 1, "payment_option") if isinstance(payment, IpvaPayment) else "5",
        withdrawal_option, _digits(payment.new_renavam, 12, "new_renavam"),
        # A posição 230 completa a reserva antes das ocorrências nas posições 231 a 240.
        " " * (55 - len(withdrawal_option)), " ", "0" * 10,
    )
    return detail, cents


def _build(remittance: PaymentRemittance, *, cancel_concessions: bool, cancel_scheduled: bool,
           payroll: bool = False, cancel_fgts: bool = False, payroll_cancellation: bool = False,
           allow_alphanumeric_tax_cnpj: bool = False, batch_message: str | None = None,
           company_address: PostalAddress | None = None, batch_message_profile: str | None = None) -> bytes:
    if batch_message_profile not in (None, "acbr_compatibility"):
        raise _InvalidField("batch_message_profile", "Informe o perfil acbr_compatibility ou omita-o.")
    if batch_message not in (None, "") and batch_message_profile != "acbr_compatibility":
        raise _InvalidField("batch_message_profile", "Mensagem de lote BB exige perfil acbr_compatibility.")
    if not isinstance(cancel_concessions, bool):
        raise _InvalidField("cancel_concessions", "A opção de exclusão de arrecadações deve ser booleana.")
    if not isinstance(cancel_scheduled, bool):
        raise _InvalidField("cancel_scheduled", "A opção de exclusão de agendamentos deve ser booleana.")
    movement = "999" if cancel_scheduled or cancel_concessions or cancel_fgts else "000"
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    if not isinstance(remittance.generated_at, datetime):
        raise _InvalidField("generated_at", "Data e hora da geração obrigatórias.")
    if not isinstance(remittance.test_mode, bool):
        raise _InvalidField("test_mode", "O modo de teste deve ser booleano.")
    if not isinstance(remittance.payments, tuple) or not remittance.payments:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 99999 pagamentos.")
    message_entries = tuple(entry if isinstance(entry, BBAccountMessagePayment) else None
                            for entry in remittance.payments)
    input_entries = tuple(entry.payment if isinstance(entry, BBAccountMessagePayment) else entry
                          for entry in remittance.payments)
    if cancel_fgts:
        references: set[str] = set()
        barcodes: set[str] = set()
        bank_numbers: set[str] = set()
        for payment in remittance.payments:
            try:
                if not isinstance(payment, FGTSPayment):
                    raise _InvalidField("payments", "A exclusão FGTS exige lote exclusivo de guias FGTS.")
                reference = _identifier(payment.payer_reference, 20, "payer_reference")
                barcode = _digits(payment.barcode, 44, "barcode", exact=True)
                bank_number = "" if payment.our_number == "" else _identifier(payment.our_number, 20, "our_number")
                if not reference.strip(" 0") or reference in references:
                    raise _InvalidField("payer_reference", "Informe referência original identificável e única.")
                if barcode in barcodes:
                    raise _InvalidField("barcode", "O código de barras não pode se repetir na exclusão.")
                if bank_number.strip(" 0") and bank_number in bank_numbers:
                    raise _InvalidField("our_number", "O Nosso Número não pode se repetir na exclusão.")
                references.add(reference)
                barcodes.add(barcode)
                if bank_number.strip(" 0"):
                    bank_numbers.add(bank_number)
            except _InvalidField as error:
                error.reference = getattr(payment, "payer_reference", None)
                raise
    if payroll:
        for entry in input_entries:
            payment = entry.original_payment if payroll_cancellation and isinstance(entry, BBAccountScheduleCancellation) else entry
            try:
                if payroll_cancellation and not isinstance(entry, BBAccountScheduleCancellation):
                    raise _InvalidField("payments", "A exclusão de folha BB exige BBAccountScheduleCancellation.")
                if not isinstance(payment, AccountPayment):
                    raise _InvalidField("payments", "A folha BB exige pagamentos em conta exclusivos.")
                if not isinstance(payment.beneficiary, Beneficiary) or not isinstance(payment.beneficiary.bank_account, BankAccount):
                    raise _InvalidField("beneficiary", "Informe o favorecido e a conta do empregado.")
                if payment.beneficiary.bank_account.bank_code != "001":
                    raise _InvalidField("bank_code", "A folha BB exige conta de destino no banco 001.")
                if payment.clearing_house_code != "000":
                    raise _InvalidField("clearing_house_code", "A folha BB exige câmara 000.")
                if payment.transfer_method is not None:
                    raise _InvalidField("transfer_method", "A folha BB não aceita TED ou DOC.")
                if payment.transfer_code is not None:
                    raise _InvalidField("transfer_code", "A folha BB não aceita finalidade TED ou DOC.")
                if payment.ispb is not None:
                    raise _InvalidField("ispb", "A folha BB não aceita ISPB.")
            except _InvalidField as error:
                error.reference = getattr(payment, "reference", None)
                raise
    information_entries = tuple(entry if isinstance(entry, BBPaymentWithComplementaryInformation) else None
                                for entry in input_entries)
    entries = tuple(entry.payment if isinstance(entry, BBPaymentWithComplementaryInformation) else entry
                    for entry in input_entries)
    tax_b_entries = tuple(entry if isinstance(entry, BBTaxSegmentBPayment) else None for entry in entries)
    entries = tuple(entry.payment if isinstance(entry, BBTaxSegmentBPayment) else entry for entry in entries)
    contributor_entries = tuple(entry if type(entry) is DarfContributorPayment else None for entry in entries)
    entries = tuple(entry.payment if type(entry) is DarfContributorPayment else entry for entry in entries)
    rich_entries = tuple(_rich_b_entry(entry) for entry in entries)
    ted_entries = tuple(_ted_entry(entry) for entry in entries)
    payments = tuple(_unpack_payment(entry) for entry in entries)
    first_payment = payments[0][0]
    if any(retentions for _payment, retentions in payments) or any(entry is not None for entry in rich_entries):
        _preflight_retention_details(payments, rich_entries, ted_entries, remittance.company)
    if not isinstance(first_payment, (AccountPayment, BBAccountScheduleCancellation)) and len(remittance.payments) > _MAX_DETAIL_RECORDS:
        raise _InvalidField("payments", "Informe uma tupla com 1 a 99999 pagamentos.")
    pix = isinstance(first_payment, PixTransferPayment)
    alphanumeric_registration = not payroll and (
        isinstance(first_payment, (AccountPayment, BBAccountScheduleCancellation))
        or (isinstance(first_payment, BoletoPayment) and all(
            not isinstance(payment, BoletoPayment) or (payment.pix_key is None and payment.pix_txid is None)
            for payment, _retentions in payments
        ))
    )
    company_fields = _company_fields(remittance, pix=pix, alphanumeric_registration=alphanumeric_registration)
    bank_name = "BANCO DO BRASIL SA" if pix else "BANCO DO BRASIL"
    header = _record(
        "00100000", " " * 9, company_fields, bank_name.ljust(30),
        " " * 10, "1", _date_field(remittance.generated_at, "generated_at"), remittance.generated_at.strftime("%H%M%S"),
        f"{remittance.sequence:06d}", "003", "0" * 5, " " * 54, "0" * 15,
    )
    if isinstance(first_payment, BBAccountScheduleCancellation):
        batch_type, batch_service, batch_method = BBAccountScheduleCancellation, "20", ""
    elif isinstance(first_payment, BBJudicialDepositPayment):
        batch_type, batch_service, batch_method = BBJudicialDepositPayment, "30", "71"
    elif isinstance(first_payment, (BoletoPayment, PixTransferPayment)):
        if len(remittance.payments) * 2 > _MAX_DETAIL_RECORDS:
            raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
        batch_type, batch_service, batch_method = (PixTransferPayment, "20", "45") if pix else (BoletoPayment, "98", "")
    elif isinstance(first_payment, FGTSPayment):
        if len(remittance.payments) > _MAX_DETAIL_RECORDS // 2:
            raise _InvalidField("payments", "O lote FGTS excede 49999 guias.")
        batch_type, batch_service, batch_method = FGTSPayment, "98", "11"
    elif isinstance(first_payment, ConcessionPayment):
        batch_type, batch_service, batch_method = ConcessionPayment, "98", "11"
    elif isinstance(first_payment, DarfPayment):
        batch_type, batch_service, batch_method = DarfPayment, "98", "16"
    elif isinstance(first_payment, DarfSimplesPayment):
        batch_type, batch_service, batch_method = DarfSimplesPayment, "98", "18"
    elif isinstance(first_payment, DarjPayment):
        batch_type, batch_service, batch_method = DarjPayment, "98", "21"
    elif isinstance(first_payment, DpvatPayment):
        batch_type, batch_service, batch_method = DpvatPayment, "98", "27"
    elif isinstance(first_payment, IpvaPayment):
        batch_type, batch_service, batch_method = IpvaPayment, "98", "25"
    elif isinstance(first_payment, LicensingPayment):
        batch_type, batch_service, batch_method = LicensingPayment, "98", "26"
    elif isinstance(first_payment, GpsPayment):
        batch_type, batch_service, batch_method = GpsPayment, "98", "17"
    elif isinstance(first_payment, GareSpPayment):
        batch_type, batch_service, batch_method = GareSpPayment, "98", ""
    else:
        batch_type, batch_service, batch_method = AccountPayment, "20", ""
    if payroll:
        batch_service = "30"
    details = []
    total = 0
    for index, ((payment, retentions), information, rich_entry, ted_entry, message_entry, tax_b_entry, contributor) in enumerate(
        zip(payments, information_entries, rich_entries, ted_entries, message_entries, tax_b_entries, contributor_entries), start=1,
    ):
        if not isinstance(
            payment,
            (AccountPayment, BBAccountScheduleCancellation, BBJudicialDepositPayment, PixTransferPayment, BoletoPayment, ConcessionPayment, DarfPayment,
             DarfSimplesPayment, DarjPayment, DpvatPayment,
             FGTSPayment,
             GareSpPayment, GpsPayment, IpvaPayment, LicensingPayment),
        ):
            raise _InvalidField("payments", f"Pagamento {index} ausente ou inválido.")
        if isinstance(payment, BBAccountScheduleCancellation):
            original_payment = payment.original_payment.payment if isinstance(payment.original_payment, BBTedPayment) else payment.original_payment
            reference = original_payment.reference if isinstance(original_payment, AccountPayment) else None
        elif isinstance(payment, BBJudicialDepositPayment):
            reference = payment.payment.reference if isinstance(payment.payment, AccountPayment) else None
        else:
            reference = payment.reference if isinstance(payment, (AccountPayment, PixTransferPayment)) else payment.payer_reference
        try:
            contributor_override = _darf_contributor(contributor)[1] if contributor else None
            if tax_b_entry is not None:
                if not isinstance(payment, (GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment,
                                            DarjPayment, IpvaPayment, DpvatPayment, LicensingPayment)):
                    raise _InvalidField("payment", "O B tributário BB exige uma guia N1 a N8.")
                if cancel_scheduled or cancel_concessions or cancel_fgts or payroll:
                    raise _InvalidField("segments_b", "O B tributário BB aceita somente inclusão.")
                if (not isinstance(tax_b_entry.segments_b, tuple) or not tax_b_entry.segments_b
                        or not all(isinstance(segment, AcbrSupplierSegmentB) for segment in tax_b_entry.segments_b)):
                    raise _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B.")
            if message_entry is not None and not isinstance(payment, (AccountPayment, BBAccountScheduleCancellation)):
                raise _InvalidField("payment", "A mensagem BB exige pagamento em conta ou seu cancelamento.")
            if information is not None and not isinstance(payment, (
                ConcessionPayment, GpsPayment, DarfPayment, DarfSimplesPayment, GareSpPayment,
                DarjPayment, IpvaPayment, DpvatPayment, LicensingPayment,
            )):
                raise _InvalidField("payment", "As informações W BB exigem arrecadação O ou guia tributária N.")
            if isinstance(payment, BBAccountScheduleCancellation) and not isinstance(original_payment, AccountPayment):
                raise _InvalidField("original_payment", "Informe o AccountPayment original do agendamento BB.")
            if isinstance(payment, FGTSPayment) and (cancel_concessions or cancel_scheduled):
                raise _InvalidField("payments", "A manutenção de guias FGTS não é suportada pelo Banco do Brasil.")
            if cancel_concessions and not isinstance(payment, ConcessionPayment):
                raise _InvalidField("payments", "A exclusão de arrecadações exige um lote exclusivo de concessionárias.")
            if cancel_scheduled and isinstance(payment, (AccountPayment, PixTransferPayment)):
                raise _InvalidField("payments", "A exclusão de agendamentos exige um lote de boletos, tributos ou arrecadações.")
            if not isinstance(payment, batch_type):
                if pix or isinstance(payment, PixTransferPayment):
                    raise _InvalidField("payments", "Transferências Pix exigem lote exclusivo.")
                if batch_type is FGTSPayment or isinstance(payment, FGTSPayment):
                    raise _InvalidField("payments", "Guias FGTS exigem um lote exclusivo.")
                if batch_type is ConcessionPayment or isinstance(payment, ConcessionPayment):
                    raise _InvalidField("payments", "Pagamentos de arrecadação exigem um lote exclusivo.")
                if batch_type is LicensingPayment or isinstance(payment, LicensingPayment):
                    if isinstance(first_payment, LicensingPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias de licenciamento exigem um lote exclusivo.")
                if batch_type is DpvatPayment or isinstance(payment, DpvatPayment):
                    if isinstance(first_payment, DpvatPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias DPVAT exigem um lote exclusivo.")
                if batch_type is IpvaPayment or isinstance(payment, IpvaPayment):
                    if isinstance(first_payment, IpvaPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias IPVA exigem um lote exclusivo.")
                if batch_type is DarjPayment or isinstance(payment, DarjPayment):
                    if isinstance(first_payment, DarjPayment):
                        reference = first_payment.payer_reference
                    raise _InvalidField("payments", "Guias DARJ exigem um lote exclusivo.")
                if isinstance(payment, GareSpPayment) or batch_type is GareSpPayment:
                    raise _InvalidField("payments", "Guias GARE-SP exigem um lote exclusivo.")
                if isinstance(payment, DarfSimplesPayment) or batch_type is DarfSimplesPayment:
                    raise _InvalidField("payments", "Guias de DARF Simples exigem um lote exclusivo.")
                if isinstance(payment, GpsPayment) or batch_type is GpsPayment:
                    raise _InvalidField("payments", "Guias GPS exigem um lote exclusivo.")
                if isinstance(payment, DarfPayment) or batch_type is DarfPayment:
                    raise _InvalidField("payments", "DARFs exigem um lote exclusivo.")
                raise _InvalidField("payments", "Boletos e pagamentos em conta exigem lotes distintos.")
            if isinstance(payment, BBAccountScheduleCancellation):
                if cancel_concessions or cancel_scheduled:
                    raise _InvalidField("payments", "A exclusão em conta BB usa somente BBAccountScheduleCancellation.")
                records, cents, method = _segment(original_payment, len(details) + 1, movement="999", company=remittance.company,
                                                  ted_form=ted_entry.form if ted_entry else None)
                if message_entry is not None:
                    records = (_account_message_record(records[0], message_entry.message), *records[1:])
                if batch_method and method != batch_method:
                    raise _InvalidField("transfer_method", "Crédito interno e TED/DOC exigem lotes distintos.")
                batch_method = method
                details.extend(records)
            elif isinstance(payment, BBJudicialDepositPayment):
                records, cents = _judicial_segments(payment, len(details) + 1, movement=movement)
                if details and records[0][79:85] != details[0][79:85]:
                    raise _InvalidField("reference", "Use o mesmo documento do pagador nas posições 80–85 em todo o lote judicial.")
                details.extend(records)
            elif isinstance(payment, BoletoPayment):
                _reject_unsupported_dda(payment, "Banco do Brasil")
                if payment.sacador_avalista is not None and (payment.pix_key is not None or payment.pix_txid is not None):
                    raise _InvalidField("sacador_avalista", "O J52 Pix reserva a posição do sacador/avalista.")
                fgts_pix = payment.pix_key is not None and payment.barcode in ("", " " * 44, "0" * 44)
                if fgts_pix:
                    if _pix_address_kind(payment.pix_key, allow_https=False) != "dynamic":
                        raise _InvalidField("pix_key", "Informe a URL do QR Code dinâmico do FGTS Digital.")
                    if payment.pix_txid not in (None, ""):
                        raise _InvalidField("pix_txid", "Deixe o TXID em branco no FGTS Digital BB.")
                    if not isinstance(payment.beneficiary, IdentifiedParty) or payment.beneficiary.tax_id != "00360305000104":
                        raise _InvalidField("beneficiary.tax_id", "Informe o CNPJ da Caixa para FGTS Digital.")
                    if not isinstance(payment.payer, IdentifiedParty) or payment.payer.tax_id != remittance.company.tax_id:
                        raise _InvalidField("payer.tax_id", "Informe o CPF ou CNPJ da empresa convenente.")
                    payment = replace(payment, barcode="0" * 44)
                records, cents = _boleto_segments(
                    payment, len(details) + 1, "001",
                    occurrence="0" * 10, our_number_formatter=_identifier if cancel_scheduled else _text,
                    movement=movement, j52_movement=movement[1:],
                    j52_sacador_avalista=payment.sacador_avalista if payment.pix_key is None else None,
                    tax_id_formatter=(_tax_id_alphanumeric
                                      if payment.pix_key is None and payment.pix_txid is None else _tax_id),
                    optional_txid=fgts_pix, qr_blank_barcode=fgts_pix,
                )
                if fgts_pix and cents != (int(records[0][99:114]) - int(records[0][114:129])
                                          + int(records[0][129:144])):
                    raise _InvalidField("payment_amount", "O pagamento deve corresponder ao valor da guia com descontos e acréscimos.")
                method = "47" if fgts_pix else "30" if records[0][17:20] == "001" else "31"
                if batch_method and method != batch_method:
                    raise _InvalidField("barcode", "Separe boletos BB e de outros bancos em lotes distintos.")
                batch_method = method
                details.extend(records)
            elif isinstance(payment, PixTransferPayment):
                records, cents = _pix_segments(payment, len(details) + 1)
                if payment.reference[6:12] != first_payment.reference[6:12]:
                    raise _InvalidField("reference", "Use o mesmo documento do pagador nas posições 80–85 de cada A do lote.")
                details.extend(records)
            elif isinstance(payment, FGTSPayment):
                records, cents = _bb_fgts_segments(payment, len(details) + 1, movement=movement)
                details.extend(records)
            elif isinstance(payment, ConcessionPayment):
                detail, cents = _concession_segment(
                    payment, len(details) + 1, "001", occurrences="0" * 10, movement=movement,
                )
                details.append(detail)
            elif isinstance(payment, (DarfPayment, DarfSimplesPayment, GpsPayment)):
                detail, cents = _bb_federal_tax_segment(
                    payment, len(details) + 1, movement, contributor_override,
                    allow_alphanumeric_cnpj=allow_alphanumeric_tax_cnpj,
                )
                details.append(detail)
            elif isinstance(payment, DarjPayment):
                detail, cents = _bb_darj_segment(payment, len(details) + 1, movement)
                details.append(detail)
            elif isinstance(payment, (IpvaPayment, DpvatPayment, LicensingPayment)):
                detail, cents = _vehicle_tax_segment(payment, len(details) + 1, batch_method, movement)
                details.append(detail)
            elif isinstance(payment, GareSpPayment):
                tax_type = payment.tax_type
                if not isinstance(tax_type, str) or tax_type not in _GARE_SP_TAX_CODES:
                    raise _InvalidField("tax_type", "Informe ICMS, DR ou ITCMD para GARE-SP.")
                tax_code = _GARE_SP_TAX_CODES[tax_type]
                if batch_method and tax_code != batch_method:
                    raise _InvalidField("payments", "Guias GARE-SP de tributos diferentes exigem lotes distintos.")
                batch_method = tax_code
                detail, cents = _gare_sp_segment(payment, len(details) + 1, tax_code, movement)
                details.append(detail)
            else:
                records, cents, method = _segment_with_rich_b(payment, len(details) + 1, rich_entry, company=remittance.company,
                                                              ted_form=ted_entry.form if ted_entry else None)
                if batch_method and method != batch_method:
                    raise _InvalidField("transfer_method", "Crédito interno e TED/DOC exigem lotes distintos.")
                batch_method = method
                records = list(records)
                if message_entry is not None:
                    records[0] = _account_message_record(records[0], message_entry.message)
                records.extend(
                    _segment_c("001", 1, len(details) + len(records) + 1, retention,
                               allow_payment_account=False)
                    for retention in retentions
                )
                details.extend(records)
            if tax_b_entry is not None:
                if len(details) + len(tax_b_entry.segments_b) > _MAX_DETAIL_RECORDS:
                    raise _InvalidField("segments_b", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
                for segment in tax_b_entry.segments_b:
                    details.append(_acbr_supplier_segment_b_record(
                        segment, len(details) + 1, _BBRichBLayout(), batch_method,
                        registration_fn=_registration_alphanumeric,
                    ))
            if information is not None:
                if not isinstance(information.information, tuple):
                    raise _InvalidField("information", "Informe uma tupla de informações W.")
                if len(details) + len(information.information) > _MAX_DETAIL_RECORDS:
                    raise _InvalidField("information", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
                details.extend(_bb_information_records(information.information, len(details) + 1))
            if len(details) > _MAX_DETAIL_RECORDS:
                raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
        except _InvalidField as error:
            error.reference = reference
            raise
        total += cents
    if total >= 10**18:
        raise _InvalidField("total", "Total do lote excede 18 posições em centavos.")
    count = len(details)
    batch_header = _record(
        "00100011C", batch_service, batch_method, "003 ", company_fields,
        " " * 70, "0" * 5, " " * 35, "0" * 5, "   " if pix else "000", " " * 10, "0" * 10,
    )
    message_field = batch_header[102:142] if batch_message in (None, "") else _text(batch_message, 40, "batch_message")
    address_field = batch_header[142:222] if company_address is None else _batch_address_fields(company_address)
    batch_header = batch_header[:102] + message_field + address_field + batch_header[222:]
    batch_trailer = _record(
        "00100015", " " * 9, f"{count + 2:06d}", f"{total:018d}",
        "0" * 24, " " * 165, "0" * 10,
    )
    trailer = _record(
        "00199999", " " * 9, "000001", f"{count + 4:06d}", "000000", " " * 205,
    )
    return "\r\n".join((header, batch_header, *details, batch_trailer, trailer, "")).encode("ascii")


def generate_fgts_cancellation(remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                               company_address: PostalAddress | None = None,
                               batch_message_profile: str | None = None) -> GenerationResult:
    """Gera exclusão estrutural O/W1 de FGTS; requer homologação do convênio."""
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de exclusão FGTS.")
        return GenerationResult(content=_build(remittance, cancel_concessions=False, cancel_scheduled=False, cancel_fgts=True,
                                               batch_message=batch_message, company_address=company_address,
                                               batch_message_profile=batch_message_profile))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def generate_payroll(remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                     company_address: PostalAddress | None = None,
                     batch_message_profile: str | None = None) -> GenerationResult:
    """Gera folha BB em lote próprio, sem presumir a obrigatoriedade de B."""
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de folha.")
        return GenerationResult(content=_build(remittance, cancel_concessions=False, cancel_scheduled=False, payroll=True,
                                               batch_message=batch_message, company_address=company_address,
                                               batch_message_profile=batch_message_profile))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def generate_payroll_cancellation(remittance: PaymentRemittance | None, *, batch_message: str | None = None,
                                  company_address: PostalAddress | None = None,
                                  batch_message_profile: str | None = None) -> GenerationResult:
    """Gera exclusão estrutural da folha BB, sujeita à homologação do convênio."""
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de exclusão de folha.")
        return GenerationResult(content=_build(remittance, cancel_concessions=False, cancel_scheduled=False,
                                               payroll=True, payroll_cancellation=True, batch_message=batch_message,
                                               company_address=company_address, batch_message_profile=batch_message_profile))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def generate(remittance: PaymentRemittance | None, *, cancel_concessions: bool = False,
             cancel_scheduled: bool = False, tax_profile: str | None = None, batch_message: str | None = None,
             company_address: PostalAddress | None = None, batch_message_profile: str | None = None) -> GenerationResult:
    tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
    if isinstance(tax, Diagnostic):
        return GenerationResult(errors=(tax,))
    try:
        if not isinstance(remittance, PaymentRemittance):
            raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
        return GenerationResult(content=_build(
            remittance, cancel_concessions=cancel_concessions, cancel_scheduled=cancel_scheduled,
            allow_alphanumeric_tax_cnpj=tax, batch_message=batch_message, company_address=company_address,
            batch_message_profile=batch_message_profile,
        ))
    except _InvalidField as error:
        return GenerationResult(errors=(
            Diagnostic("invalid_field", str(error), error.field, error.reference),
        ))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))


def generate_batches(remittances: tuple[PaymentRemittance, ...], *, cancel_concessions: bool = False,
                     cancel_scheduled: bool = False, payroll_batches: tuple[int, ...] = (),
                     payroll_cancellation_batches: tuple[int, ...] = (), tax_profile: str | None = None,
                     batch_messages: tuple[str | None, ...] | None = None,
                     company_addresses: tuple[PostalAddress | None, ...] | None = None,
                     batch_message_profile: str | None = None) -> GenerationResult:
    """Monta lotes BB com o mesmo contexto e cabeçalho, sem alterar o gerador unitário."""
    tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
    if isinstance(tax, Diagnostic):
        return GenerationResult(errors=(tax,))
    try:
        remittances = _require_batch_remittances(remittances)
        for values, field in ((batch_messages, "batch_messages"), (company_addresses, "company_addresses")):
            if values is not None and (not isinstance(values, tuple) or len(values) != len(remittances)):
                raise _InvalidField(field, "Informe uma entrada por lote.")
        if (not isinstance(payroll_batches, tuple)
                or any(type(index) is not int or not 1 <= index <= len(remittances) for index in payroll_batches)
                or len(set(payroll_batches)) != len(payroll_batches)):
            raise _InvalidField("payroll_batches", "Informe índices de lotes de folha, únicos e iniciados em 1.")
        if (not isinstance(payroll_cancellation_batches, tuple)
                or any(type(index) is not int or not 1 <= index <= len(remittances) for index in payroll_cancellation_batches)
                or len(set(payroll_cancellation_batches)) != len(payroll_cancellation_batches)
                or set(payroll_cancellation_batches) & set(payroll_batches)):
            raise _InvalidField("payroll_cancellation_batches", "Informe índices únicos de exclusão de folha, distintos da inclusão.")
        if (payroll_batches or payroll_cancellation_batches) and (cancel_concessions or cancel_scheduled):
            raise _InvalidField("payroll_batches", "Lotes de folha não aceitam opções globais de cancelamento.")
        payroll_indexes = set(payroll_batches) | set(payroll_cancellation_batches)
        cancellation_indexes = set(payroll_cancellation_batches)
        header = None
        batches = []
        record_count = 2
        for index, remittance in enumerate(remittances, 1):
            rows = _build(remittance, cancel_concessions=cancel_concessions,
                          cancel_scheduled=cancel_scheduled, payroll=index in payroll_indexes,
                          payroll_cancellation=index in cancellation_indexes,
                          allow_alphanumeric_tax_cnpj=tax,
                          batch_message=None if batch_messages is None else batch_messages[index - 1],
                          company_address=None if company_addresses is None else company_addresses[index - 1],
                          batch_message_profile=batch_message_profile,
                          ).decode("ascii").splitlines()
            if header is None:
                header = rows[0]
            elif rows[0] != header:
                raise _InvalidField("remittances", "As remessas multilote devem usar o mesmo header de arquivo.")
            batch = rows[1:-1]
            record_count += len(batch)
            if record_count > _MAX_FILE_RECORDS:
                raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
            batches.append(batch)
        return GenerationResult(content=_assemble_batches("001", header, batches, "000000" + " " * 205))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
