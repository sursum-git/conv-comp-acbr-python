"""Segmento N e trailer tributário do Itaú SISPAG."""

from ._cnab240 import (
    _InvalidField, _MAX_DETAIL_RECORDS, _cents, _collection_barcode48, _darf_amounts, _date_field, _digits,
    _identifier, _record, _registration_alphanumeric, _tax_id, _tax_id_alphanumeric, _text,
)
from .models import (
    DarfPayment, DarfSimplesPayment, DarjPayment, DpvatPayment, FGTSPayment, GareSpPayment, GpsPayment,
    IpvaPayment, ItauInformativeWPayment, ItauTaxSegmentB, ItauTaxSegmentBPayment, LicensingPayment, PostalAddress,
)


_TAX_FORMS = {
    GpsPayment: "17", DarfPayment: "16", DarfSimplesPayment: "18", GareSpPayment: "22",
    IpvaPayment: "25", DpvatPayment: "27", LicensingPayment: "26", DarjPayment: "21",
    FGTSPayment: "35",
}
_VehicleGuide = IpvaPayment | DpvatPayment | LicensingPayment
_TaxGuide = GpsPayment | DarfPayment | DarfSimplesPayment | GareSpPayment | DarjPayment | _VehicleGuide | FGTSPayment
_DetailAmounts = tuple[str, tuple[int, int, int, int]]
_GPS_IDS = {
    **dict.fromkeys(("1007", "1104", "1406", "1457", "1503", "1554"), ("NIT_PIS_PASEP", 11)),
    **dict.fromkeys(("2003", "2100", "2631", "2909"), ("CNPJ", 14)),
    "2208": ("CEI", 12),
}


def _tax_reference(payment: object) -> str | None:
    if isinstance(payment, ItauInformativeWPayment):
        payment = payment.payment
    guide = payment.payment if isinstance(payment, ItauTaxSegmentBPayment) else payment
    return getattr(guide, "payer_reference", getattr(guide, "reference", None))


def _tax_form(payment: object) -> str | None:
    if isinstance(payment, ItauInformativeWPayment):
        return _tax_form(payment.payment)
    if isinstance(payment, ItauTaxSegmentBPayment):
        if type(payment.payment) not in _TAX_FORMS:
            error = _InvalidField("payment", "Informe uma guia tributária Itaú para o segmento B.")
            error.reference = _tax_reference(payment)
            raise error
        return _TAX_FORMS[type(payment.payment)]
    return _TAX_FORMS.get(type(payment))


def _tax_guide_and_segments_b(payment: object) -> tuple[_TaxGuide, tuple[ItauTaxSegmentB, ...]]:
    if isinstance(payment, ItauTaxSegmentBPayment):
        guide, segments_b = payment.payment, payment.segments_b
        if type(guide) not in _TAX_FORMS:
            raise _InvalidField("payment", "Informe uma guia tributária Itaú para o segmento B.")
        if not isinstance(segments_b, tuple) or not segments_b or not all(isinstance(segment, ItauTaxSegmentB) for segment in segments_b):
            raise _InvalidField("segments_b", "Informe uma tupla não vazia de segmentos B Itaú.")
        return guide, segments_b
    if type(payment) not in _TAX_FORMS:
        raise _InvalidField("payments", "Separe os tipos de guia em lotes distintos.")
    return payment, ()


def _month_year(value: str, field: str, last_month: str = "12") -> str:
    digits = _digits(value, 6, field, exact=True)
    if not "01" <= digits[:2] <= last_month or digits[2:] == "0000":
        raise _InvalidField(field, "Informe mês e ano de competência válidos em MMAAAA.")
    return digits


def _document(payment: DarfPayment | DarfSimplesPayment | GareSpPayment | DarjPayment | _VehicleGuide, *,
              allow_alphanumeric_cnpj: bool = False) -> str:
    number = (_tax_id_alphanumeric if allow_alphanumeric_cnpj else _tax_id)(payment.taxpayer_tax_id, "taxpayer_tax_id")
    return ("1" if len(payment.taxpayer_tax_id) == 11 else "2") + number


def _money_fields(*amounts: int) -> str:
    if any(amount >= 10**14 for amount in amounts):
        raise _InvalidField("total", "O total do tributo excede 14 posições em centavos.")
    return "".join(f"{amount:014d}" for amount in amounts)


def _gps(guide: GpsPayment, *, allow_alphanumeric_cnpj: bool = False) -> _DetailAmounts:
    code = _digits(guide.revenue_code, 4, "revenue_code", exact=True)
    if code not in _GPS_IDS:
        raise _InvalidField("revenue_code", "Informe um código GPS previsto no ACBr.")
    kind, width = _GPS_IDS[code]
    if guide.contributor_type != kind:
        raise _InvalidField("contributor_type", f"A GPS de código {code} exige identificação {kind}.")
    if allow_alphanumeric_cnpj and kind == "CNPJ":
        if not isinstance(guide.contributor_id, str) or len(guide.contributor_id) != 14:
            raise _InvalidField("contributor_id", "Informe os 14 caracteres do CNPJ.")
        document = _tax_id_alphanumeric(guide.contributor_id, "contributor_id")
    else:
        document = _digits(guide.contributor_id, width, "contributor_id", exact=True).zfill(14)
    competence = _month_year(guide.competence, "competence", "13")
    principal = _cents(guide.tax_amount, "tax_amount", integer_digits=12)
    other = _cents(guide.other_entities_amount, "other_entities_amount", allow_zero=True, integer_digits=12)
    update = _cents(guide.monetary_update_amount, "monetary_update_amount", allow_zero=True, integer_digits=12)
    totals = principal, other, update, principal + other + update
    fields = "01" + code + competence + document + _money_fields(*totals)
    return fields + _date_field(guide.payment_date, "payment_date") + " " * 58, totals


def _darf(guide: DarfPayment | DarfSimplesPayment, *, allow_alphanumeric_cnpj: bool = False) -> _DetailAmounts:
    period = _date_field(guide.period, "period")
    document = _document(guide, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    if document[0] == "1":
        # O Anexo C do SISPAG exige CPF alinhado à esquerda nas formas 16 e 18.
        document = "1" + guide.taxpayer_tax_id.ljust(14)
    if isinstance(guide, DarfSimplesPayment):
        gross = _cents(guide.gross_revenue, "gross_revenue", allow_zero=True, integer_digits=7)
        rate = _cents(guide.percentage, "percentage", allow_zero=True, integer_digits=2)
        fields = "036106" + document + period + f"{gross:09d}{rate:04d}    "
    else:
        revenue = _digits(guide.revenue_code, 4, "revenue_code")
        reference = "0" * 17 if guide.reference == "" else _digits(guide.reference, 17, "reference")
        fields = "02" + revenue + document + period + reference
    principal, penalty, interest, paid = _darf_amounts(guide, width=14)
    fields += _money_fields(principal, penalty, interest, paid)
    fields += _date_field(guide.due_date, "due_date") + _date_field(guide.payment_date, "payment_date") + " " * 30
    return fields, (principal, 0, penalty + interest, paid)


def _gare(guide: GareSpPayment) -> _DetailAmounts:
    if guide.tax_type != "ICMS":
        raise _InvalidField("tax_type", "O SISPAG utiliza a forma 22 para GARE-SP ICMS.")
    principal = _cents(guide.revenue_amount, "revenue_amount", integer_digits=12)
    penalty = _cents(guide.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    interest = _cents(guide.interest_amount, "interest_amount", allow_zero=True, integer_digits=12)
    paid = principal + interest + penalty
    fields = "".join((
        "05", _digits(guide.revenue_code, 4, "revenue_code"), _document(guide),
        _digits(guide.state_registration, 12, "state_registration"),
        _digits(guide.label_number, 13, "label_number"),
        _month_year(guide.reference, "reference"),
        _digits(guide.installment_number, 13, "installment_number"),
        _money_fields(principal, interest, penalty, paid),
        _date_field(guide.due_date, "due_date"), _date_field(guide.payment_date, "payment_date"), " " * 11,
    ))
    return fields, (principal, 0, interest + penalty, paid)


def _darj(guide: DarjPayment) -> _DetailAmounts:
    principal = _cents(guide.principal_amount, "principal_amount", integer_digits=12)
    update = _cents(guide.monetary_update_amount, "monetary_update_amount", allow_zero=True, integer_digits=12)
    mora = _cents(guide.mora_amount, "mora_amount", allow_zero=True, integer_digits=12)
    penalty = _cents(guide.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=12)
    charges = update + mora + penalty
    paid = principal + charges
    fields = "".join((
        "04", _digits(guide.revenue_code, 4, "revenue_code"), _document(guide),
        _digits(guide.state_registration, 8, "state_registration"), _digits(guide.origin_document, 16, "origin_document"),
        " ", _money_fields(principal, update, mora, penalty, paid), _date_field(guide.due_date, "due_date"),
        _date_field(guide.payment_date, "payment_date"), _digits(guide.period_or_installment, 6, "period_or_installment"),
        " " * 10,
    ))
    return fields, (principal, 0, charges, paid)


def _renavam_fields(guide: _VehicleGuide) -> tuple[str, str]:
    old = _digits("0" if guide.renavam == "" else guide.renavam, 9, "renavam")
    new = _digits("0" if guide.new_renavam == "" else guide.new_renavam, 12, "new_renavam")
    if bool(int(old)) == bool(int(new)):
        raise _InvalidField("renavam", "Informe o RENAVAM em exatamente um dos dois campos.")
    return old, new


def _vehicle(guide: _VehicleGuide) -> _DetailAmounts:
    if guide.revenue_code != "":
        raise _InvalidField("revenue_code", "O Itaú reserva este campo. Informe uma string vazia.")
    year = _digits(guide.exercise, 4, "exercise", exact=True)
    old, new = _renavam_fields(guide)
    state = guide.state
    if not isinstance(state, str) or len(state) != 2 or not state.isascii() or not state.isalpha():
        raise _InvalidField("state", "Informe a sigla da UF.")
    state = state.upper()
    if isinstance(guide, (IpvaPayment, DpvatPayment)) and state not in ("SP", "MG"):
        raise _InvalidField("state", "O SISPAG documenta IPVA e DPVAT para SP e MG.")
    plate = guide.plate
    if not isinstance(plate, str) or len(plate) != 7 or not plate.isascii() or not plate.isalnum():
        raise _InvalidField("plate", "Informe os sete caracteres da placa sem separadores.")
    paid = _cents(guide.amount, "amount", integer_digits=12)
    discount = 0
    if isinstance(guide, DpvatPayment):
        municipality = _digits("0" if guide.municipality == "" else guide.municipality, 5, "municipality")
        if municipality != "00000":
            raise _InvalidField("municipality", "Para DPVAT use município vazio ou zerado.")
        tax, option, due = "08", "0", "00000000"
    else:
        municipality = _digits(guide.municipality, 5, "municipality")
        due = _date_field(guide.due_date, "due_date")
        if isinstance(guide, IpvaPayment):
            tax = "07"
            option = _digits(guide.payment_option, 1, "payment_option", exact=True)
            if not "1" <= option <= "8" or (option == "2" and state == "MG"):
                raise _InvalidField("payment_option", "Opção de pagamento de IPVA incompatível com a UF.")
            discount = _cents(guide.discount, "discount", allow_zero=True, integer_digits=12)
            if option == "2" and discount:
                raise _InvalidField("discount", "A opção 2 de IPVA exige desconto zero.")
        else:
            # TpTributoToStr(ttLicenciamento) retorna uma string vazia no ACBr.
            tax = "  "
            option = " " if guide.payment_option == "" else _identifier(guide.payment_option, 1, "payment_option")
            if guide.withdrawal_option != "":
                raise _InvalidField("withdrawal_option", "O Itaú usa payment_option. Deixe withdrawal_option vazio.")

    principal = paid + discount
    fields = "".join((
        tax, " " * 4, _document(guide), year, old, state, municipality, plate.upper(), option,
        _money_fields(principal, discount, paid), due, _date_field(guide.payment_date, "payment_date"),
        " " * 29, new,
    ))
    return fields, (principal, discount, 0, paid)


def _fgts(guide: FGTSPayment) -> _DetailAmounts:
    if guide.contributor_type == "CNPJ":
        kind, width = "1", 14
    elif guide.contributor_type == "CEI":
        kind, width = "2", 12
    else:
        raise _InvalidField("contributor_type", "Informe CNPJ ou CEI para o FGTS.")
    document = _digits(guide.contributor_id, width, "contributor_id", exact=True).zfill(14)
    paid = _cents(guide.payment_amount, "payment_amount", integer_digits=12)
    fields = "".join((
        "11", _digits(guide.revenue_code, 4, "revenue_code"), kind, document, _collection_barcode48(guide.barcode),
        _digits(guide.fgts_identifier, 16, "fgts_identifier"), _digits(guide.seal_number, 9, "seal_number"),
        _digits(guide.seal_digit, 2, "seal_digit"), _identifier(guide.contributor_name, 30, "contributor_name"),
        _date_field(guide.payment_date, "payment_date"), _money_fields(paid), " " * 30,
    ))
    return fields, (paid, 0, 0, paid)


def _tax_data(guide: _TaxGuide, *, allow_alphanumeric_cnpj: bool = False) -> _DetailAmounts:
    if isinstance(guide, FGTSPayment):
        return _fgts(guide)
    if isinstance(guide, GpsPayment):
        fields, totals = _gps(guide, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
        name, name_field = guide.contributor_name, "contributor_name"
    else:
        if isinstance(guide, GareSpPayment):
            fields, totals = _gare(guide)
        elif isinstance(guide, DarjPayment):
            fields, totals = _darj(guide)
        elif isinstance(guide, (IpvaPayment, DpvatPayment, LicensingPayment)):
            fields, totals = _vehicle(guide)
        else:
            fields, totals = _darf(guide, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
        name, name_field = guide.taxpayer_name, "taxpayer_name"
    return fields + (" " * 30 if name == "" else _identifier(name, 30, name_field)), totals


def _tax_segment(guide: _TaxGuide, seq: int, *, allow_alphanumeric_cnpj: bool = False) -> _DetailAmounts:
    if guide.our_number != "":
        raise _InvalidField("our_number", "Deixe o nosso número vazio na remessa Itaú.")
    fields, totals = _tax_data(guide, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
    line = _record(
        "34100013", f"{seq:05d}", "N000", fields,
        " " * 20 if guide.payer_reference == "" else _identifier(guide.payer_reference, 20, "payer_reference"),
        " " * 25,
    )
    return line, totals


def _gare_receipt_segment(messages: tuple[str, ...], seq: int, *, allow_blank: bool = False,
                          preserve_case: bool = False) -> str:
    if not isinstance(messages, tuple) or not 1 <= len(messages) <= 4 or (not allow_blank and not any(messages)):
        raise _InvalidField("receipt_messages", "Informe até quatro linhas, com pelo menos uma mensagem.")
    formatter = _identifier if preserve_case else _text
    fields = "".join(" " * 40 if msg == "" else formatter(msg, 40, "receipt_messages") for msg in messages)
    return _record("34100013", f"{seq:05d}", "W  ", fields.ljust(160), " " * 64)


def _informative_w_records(information: tuple[tuple[str, ...], ...], seq: int) -> tuple[str, ...]:
    if not isinstance(information, tuple) or not information:
        raise _InvalidField("information", "Informe uma tupla não vazia de registros W informativos.")
    return tuple(_gare_receipt_segment(messages, seq, allow_blank=True, preserve_case=True) for messages in information)


def _tax_b_optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _tax_b_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str]:
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço para o segmento B Itaú.")
    postal_code = _digits(address.postal_code, 8, "address.postal_code", exact=True)
    if not postal_code.strip("0"):
        raise _InvalidField("address.postal_code", "Informe o CEP do segmento B Itaú.")
    state = _text(address.state, 2, "address.state").rstrip()
    if len(state) != 2 or not state.isalpha():
        raise _InvalidField("address.state", "Informe a UF com duas letras.")
    return (
        _text(address.street, 30, "address.street"),
        _digits(address.number, 5, "address.number"),
        _tax_b_optional_text(address.complement, 15, "address.complement"),
        _tax_b_optional_text(address.neighborhood, 15, "address.neighborhood"),
        _text(address.city, 20, "address.city"),
        postal_code,
        state,
    )


def _tax_segment_b(segment: ItauTaxSegmentB, seq: int, *, allow_alphanumeric: bool = False) -> str:
    if not isinstance(segment, ItauTaxSegmentB):
        raise _InvalidField("segments_b", "Informe um segmento B Itaú válido.")
    if allow_alphanumeric:
        registration = _registration_alphanumeric(segment.tax_id)
        kind, tax_id = registration[0], registration[1:]
    else:
        tax_id = _tax_id(segment.tax_id, "tax_id")
        kind = "1" if len(segment.tax_id) == 11 else "2"
    street, number, complement, neighborhood, city, postal_code, state = _tax_b_address(segment.address)
    return _record(
        "34100013", f"{seq:05d}", "B", " " * 3, kind, tax_id,
        street, number, complement, neighborhood, city, postal_code, state,
        _tax_b_optional_text(segment.email, 100, "email"), " " * 13,
    )


def _tax_details(payments: tuple, *, allow_alphanumeric_cnpj: bool = False) -> tuple[list[str], str]:
    details = []
    totals = (0, 0, 0, 0)
    try:
        first = payments[0].payment if isinstance(payments[0], ItauInformativeWPayment) else payments[0]
        first_guide, _ = _tax_guide_and_segments_b(first)
    except _InvalidField as error:
        error.reference = _tax_reference(payments[0])
        raise
    standard_trailer = isinstance(first_guide, DarjPayment)
    total_limit = 10**18 if standard_trailer else 10**14
    for seq, payment in enumerate(payments, start=1):
        reference = _tax_reference(payment)
        try:
            base = payment.payment if isinstance(payment, ItauInformativeWPayment) else payment
            guide, segments_b = _tax_guide_and_segments_b(base)
            if type(guide) is not type(first_guide):
                raise _InvalidField("payments", "Separe os tipos de guia em lotes distintos.")
            informative = _informative_w_records(payment.information, seq) if isinstance(payment, ItauInformativeWPayment) else ()
            physical_records = 1 + len(segments_b)
            physical_records += len(informative)
            if isinstance(guide, GareSpPayment) and guide.receipt_messages != ():
                physical_records += 1
            if len(details) + physical_records > _MAX_DETAIL_RECORDS:
                raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
            record, amounts = _tax_segment(guide, seq, allow_alphanumeric_cnpj=allow_alphanumeric_cnpj)
            totals = tuple(a + b for a, b in zip(totals, amounts))
            largest_total = totals[3] if standard_trailer else max(totals)
            if largest_total >= total_limit:
                raise _InvalidField("total", "O valor acumulado excede o campo do trailer do lote.")
            details.append(record)
            federal = isinstance(guide, (GpsPayment, DarfPayment, DarfSimplesPayment))
            details.extend(_tax_segment_b(segment, seq, allow_alphanumeric=allow_alphanumeric_cnpj and federal)
                           for segment in segments_b)
            if isinstance(guide, GareSpPayment) and guide.receipt_messages != ():
                details.append(_gare_receipt_segment(guide.receipt_messages, seq))
            details.extend(informative)
        except _InvalidField as error:
            error.reference = reference
            raise
    if standard_trailer:
        # GeraRegistro5 do ACBr não inclui flTributoDARJ na lista de quatro acumuladores.
        return details, f"{totals[3]:018d}" + "0" * 18 + " " * 181
    return details, _money_fields(*totals) + " " * 161
