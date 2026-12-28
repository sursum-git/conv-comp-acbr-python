"""Segmentos de cobrança J, J52 e J53 compartilhados por adaptadores CNAB 240."""

from ._cnab240 import _InvalidField, _cents, _date_field, _digits, _identifier, _record, _tax_id, _text
from ._cnab240_supplier import _concession_segment
from .models import AccountPayment, BoletoPayment, Company, ConcessionPayment, IdentifiedParty, PixTransferPayment


def _identified_party(party: IdentifiedParty, field: str, *, tax_id_formatter=_tax_id) -> str:
    if not isinstance(party, IdentifiedParty):
        raise _InvalidField(field, "Informe o nome e o CPF ou CNPJ.")
    document = tax_id_formatter(party.tax_id, f"{field}.tax_id")
    kind = "1" if len(party.tax_id) == 11 else "2"
    return kind + document.zfill(15) + _text(party.name, 40, f"{field}.name")


def _validate_dda_flag(dda: bool) -> None:
    if type(dda) is not bool:
        raise _InvalidField("dda", "Informe um booleano para o vínculo DDA.")


def _reject_unsupported_dda(payment: BoletoPayment, bank: str) -> None:
    """Impede a omissão silenciosa de vínculo em bancos que não emitem J53."""
    if type(payment.dda_linked) is not bool:
        raise _InvalidField("dda_linked", "Informe um booleano para o vínculo DDA.")
    if payment.dda_linked:
        raise _InvalidField("dda_linked", f"O {bank} não suporta vínculo DDA por J53 nesta rota.")


_SEPARATE_ACCOUNT_PAYMENTS = "Separe os pagamentos em conta em um lote próprio."


def _preflight_dda(
    payments: tuple[object, ...], dda: bool, *, pix_detail_count: int = 2, mixed_account_message: str | None = None,
) -> None:
    """Valida o vínculo e o limite físico antes de montar um lote não vazio."""
    _validate_dda_flag(dda)
    if not isinstance(payments[0], BoletoPayment):
        if dda:
            raise _InvalidField("payments", "O vínculo DDA exige um lote de boletos.")
        return

    detail_count = 0
    for payment in payments:
        if not isinstance(payment, BoletoPayment):
            if not dda and detail_count <= 99999:
                # O próprio adaptador identifica a modalidade incompatível e a referência.
                return
            message = "Separe os tipos de pagamento em lotes distintos."
            if mixed_account_message is not None and isinstance(payment, AccountPayment):
                message = mixed_account_message
            error = _InvalidField("payments", message)
            error.reference = getattr(payment, "payer_reference", getattr(payment, "reference", None))
            raise error
        if type(payment.dda_linked) is not bool:
            error = _InvalidField("dda_linked", "Informe um booleano para o vínculo DDA.")
            error.reference = payment.payer_reference
            raise error
        pix = payment.pix_key is not None or payment.pix_txid is not None
        linked = dda or payment.dda_linked
        if pix and linked:
            error = _InvalidField("dda" if dda else "dda_linked", "O vínculo DDA exige um boleto convencional.")
            error.reference = payment.payer_reference
            raise error
        detail_count += pix_detail_count if pix else 2 + linked
    if detail_count > 99999:
        raise _InvalidField("payments", "O lote deve ter no máximo 99.999 registros de detalhe.")


def _append_j53(
    records: list[str], payment: BoletoPayment, sequence: int, bank: str, company: Company, dda: bool,
    *, tax_id_formatter=_tax_id,
) -> None:
    if dda or payment.dda_linked:
        final_payer = IdentifiedParty(company.name, company.tax_id)
        records.append(_record(
            bank, "00013", f"{sequence + len(records):05d}", "J 0053",
            _identified_party(final_payer, "company", tax_id_formatter=tax_id_formatter),
            _identified_party(payment.payer, "payer", tax_id_formatter=tax_id_formatter), " " * 109,
        ))


def _pix_field(value: str | None, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _InvalidField(field, "Informe a chave PIX e o TXID juntos.")
    if not value.isascii() or not value.isprintable() or len(value) > width:
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return value.ljust(width)


_CONVENTIONAL_J52 = "0" * 16 + " " * 93


def _conventional_complement(sacador: IdentifiedParty | None, *, tax_id_formatter=_tax_id) -> str:
    return _CONVENTIONAL_J52 if sacador is None else _identified_party(
        sacador, "sacador_avalista", tax_id_formatter=tax_id_formatter,
    ) + " " * 53


def _j_amounts(payment: BoletoPayment, *, qr: bool = False, allow_zero_payment: bool = False,
               require_zero_nominal: bool = True) -> tuple[str, int]:
    amounts = []
    for field in ("title_amount", "discount", "addition"):
        cents = _cents(getattr(payment, field), field, allow_zero=qr or field != "title_amount")
        if qr and require_zero_nominal and cents:
            raise _InvalidField(field, "Informe zero neste campo para o QR Code.")
        amounts.append(f"{cents:015d}")
    paid = _cents(payment.payment_amount, "payment_amount", allow_zero=allow_zero_payment)
    due = "00000000" if qr and payment.due_date is None else _date_field(payment.due_date, "due_date")
    return "".join((due, *amounts, _date_field(payment.payment_date, "payment_date"), f"{paid:015d}", "0" * 15)), paid


def _j52_segments(payment: BoletoPayment, start: int, bank: str, complements=(_CONVENTIONAL_J52,),
                  *, movement: str = "00", movement_type: str = " ", beneficiary_field: str | None = None,
                  tax_id_formatter=_tax_id) -> list[str]:
    payer = _identified_party(payment.payer, "payer", tax_id_formatter=tax_id_formatter)
    if beneficiary_field is None:
        beneficiary_field = _identified_party(payment.beneficiary, "beneficiary", tax_id_formatter=tax_id_formatter)
    parties = payer + beneficiary_field
    return [_record(bank, "00013", f"{sequence:05d}", "J", movement_type, movement, "52", parties, complement)
            for sequence, complement in enumerate(complements, start=start)]


def _payer_reference(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _our_number(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _identifier(value, width, field)


def _conventional_boleto(
    payment: BoletoPayment, sequence: int, bank: str, *, payer_reference_formatter=_payer_reference,
    our_number_formatter=_our_number, j52_movement: str, movement: str = "000", tax_id_formatter=_tax_id,
) -> tuple[list[str], str, int]:
    """Serializa um boleto em reais, com J52 convencional, nas formas 30 e 31."""
    if payment.pix_key is not None or payment.pix_txid is not None:
        field = "pix_key" if payment.pix_key is not None else "pix_txid"
        raise _InvalidField(field, "O J52 convencional não aceita dados PIX.")
    records, cents = _boleto_segments(
        payment, sequence, bank, payer_reference_formatter=payer_reference_formatter,
        our_number_formatter=our_number_formatter, j52_movement=j52_movement,
        j52_sacador_avalista=payment.sacador_avalista, movement=movement, tax_id_formatter=tax_id_formatter,
    )
    if payment.barcode[3] != "9":
        raise _InvalidField("barcode", "Informe um código de barras de boleto em reais.")
    form = "30" if payment.barcode.startswith(bank) else "31"
    return records, form, cents


def _account_or_boleto_details(
    payments, account_segments, boleto_segments, *, concession_bank=None, pix_segments=None,
    account_record_extension=None,
):
    """Monta um lote homogêneo de uma modalidade habilitada pelo banco.

    ``account_record_extension`` permite a perfis específicos acrescentarem
    segmentos após o A/B sem replicar as regras de homogeneidade do lote.
    """
    first = payments[0]
    details = []
    batch_form = None
    total = 0
    for index, payment in enumerate(payments):
        sequence = len(details) + 1
        reference = None
        try:
            if isinstance(payment, ConcessionPayment) and concession_bank is not None:
                reference = payment.payer_reference
                if not isinstance(first, ConcessionPayment):
                    raise _InvalidField("payments", "Separe a arrecadação em um lote próprio.")
                detail, cents = _concession_segment(payment, sequence, concession_bank)
                records, form = (detail,), "11"
            elif isinstance(payment, BoletoPayment) and boleto_segments is not None:
                reference = payment.payer_reference
                if not isinstance(first, BoletoPayment):
                    raise _InvalidField("payments", "Separe os boletos em um lote próprio.")
                records, form, cents = boleto_segments(payment, sequence)
                if batch_form is not None and form != batch_form:
                    raise _InvalidField("barcode", "Separe as formas de lançamento em lotes distintos.")
            elif isinstance(payment, PixTransferPayment) and pix_segments is not None:
                reference = payment.reference
                if not isinstance(first, PixTransferPayment):
                    raise _InvalidField("payments", "Separe as transferências Pix em um lote próprio.")
                a, b, form, cents = pix_segments(payment, sequence)
                records = (a, b)
            elif isinstance(payment, AccountPayment):
                reference = payment.reference
                if not isinstance(first, AccountPayment):
                    raise _InvalidField("payments", _SEPARATE_ACCOUNT_PAYMENTS)
                a, b, form, cents = account_segments(payment, sequence)
                records = (a, b)
                if account_record_extension is not None:
                    records = account_record_extension(records, payment, sequence, index)
                if payment.transfer_method != first.transfer_method:
                    raise _InvalidField("transfer_method", "Separe crédito interno, TED e DOC em lotes distintos.")
                if batch_form is not None and form != batch_form:
                    raise _InvalidField("payments", "Separe as formas de lançamento em lotes distintos.")
            else:
                raise _InvalidField("payments", "Informe um tipo de pagamento aceito pelo lote.")
        except _InvalidField as error:
            error.reference = reference
            raise
        batch_form = form
        details.extend(records)
        total += cents
    return details, batch_form, total


def _boleto_segments(
    payment: BoletoPayment, index: int, bank: str, *, other_bank_only: bool = False,
    occurrence: str = " " * 10, our_number_formatter=_identifier, additional_pix_j52: bool = False,
    optional_txid: bool = False, payer_reference_formatter=_text, j52_movement: str = "00",
    j52_sacador_avalista: IdentifiedParty | None = None, qr_blank_barcode: bool = False,
    qr_blank_beneficiary: bool = False, qr_optional_nominal: bool = False, movement: str = "000",
    tax_id_formatter=_tax_id,
) -> tuple[list[str], int]:
    if qr_blank_barcode:
        if payment.barcode not in ("", " " * 44, "0" * 44):
            raise _InvalidField("barcode", "No QR Pix, informe o código de barras em branco ou com 44 zeros.")
        barcode = payment.barcode or " " * 44
    else:
        barcode = _digits(payment.barcode, 44, "barcode", exact=True)
    if other_bank_only and barcode.startswith(bank):
        raise _InvalidField("barcode", "A forma 31 exige um boleto emitido por outro banco.")
    amounts, paid = _j_amounts(payment, qr=qr_optional_nominal, require_zero_nominal=False)
    beneficiary_name = " " * 30 if qr_blank_beneficiary and payment.beneficiary_name == "" else _text(
        payment.beneficiary_name, 30, "beneficiary_name",
    )
    beneficiary_field = " " * 56 if (
        qr_blank_beneficiary and isinstance(payment.beneficiary, IdentifiedParty)
        and payment.beneficiary.name == "" and payment.beneficiary.tax_id == ""
    ) else None
    detail = _record(
        bank, "00013", f"{index:05d}", "J", movement, barcode,
        beneficiary_name,
        amounts,
        payer_reference_formatter(payment.payer_reference, 20, "payer_reference"),
        our_number_formatter(payment.our_number, 20, "our_number"),
        "09", " " * 6, occurrence,
    )
    conventional = _conventional_complement(j52_sacador_avalista, tax_id_formatter=tax_id_formatter)
    complements = [conventional]
    if payment.pix_key is not None or payment.pix_txid is not None:
        key = _pix_field(payment.pix_key, 79, "pix_key")
        if optional_txid and payment.pix_txid in (None, ""):
            txid = " " * 30
        else:
            txid = _pix_field(payment.pix_txid, 30, "pix_txid")
        pix = key + txid
        complements = [*complements, pix] if additional_pix_j52 else [pix]
    return [detail, *_j52_segments(
        payment, index + 1, bank, complements, movement=j52_movement, beneficiary_field=beneficiary_field,
        tax_id_formatter=tax_id_formatter,
    )], paid
