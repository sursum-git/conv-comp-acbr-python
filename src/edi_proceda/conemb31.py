from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

from ._fixed import ENCODING, assert_record, choice, decimal, digits, format_date, has_control_character, tax_id, text
from .diagnostics import EdiDiagnostic, EdiGenerationResult, EdiParseError, EdiValidationError
from .models import (
    Conemb31,
    Conemb31Carrier,
    Conemb31Complement,
    Conemb31Document,
    Conemb31Header,
    Conemb31Invoice,
    Conemb31Knowledge,
    Conemb31Values,
)


_KNOWLEDGE_TYPES = {
    "A", "B", "C", "D", "E", "F", "H", "I", "M", "N", "O", "P", "R", "S", "T", "U", "W", "X", "Y", "Z"
}
_TRANSPORT_MODES = {
    "12", "21", "23", "25", "31", "32", "34", "41", "43", "51", "52", "55", "101",
    "BR01", "BR02", "BR03", "BR04", "BR05", "BR06", "BR07", "BR08", "BR10", "BR11", "BR12", "BR13",
    "BR50", "BR51", "BR60", "BR80", "CTB", "C20", "C40", "C4H", "C2R", "C4R",
}
_DOCUMENT_TYPES = {"07", "08", "55", "57", "99", "CD"}
_STRICT_TAX_SUBSTITUTIONS = {"1", "2"}
_ACBR_TAX_SUBSTITUTIONS = {"1", "2", "3"}


def _automatic_id(data: Conemb31, offset: int = 0) -> str:
    header = data.header
    if not isinstance(header.sequence, int) or isinstance(header.sequence, bool):
        raise EdiValidationError(
            EdiDiagnostic("INVALID_SEQUENCE", "A sequência deve estar entre 0 e 999.", "sequence", "000")
        )
    sequence = header.sequence + offset
    if not 0 <= sequence <= 999:
        raise EdiValidationError(
            EdiDiagnostic("INVALID_SEQUENCE", "A sequência deve estar entre 0 e 999.", "sequence", "000")
        )
    return f"CON31{header.generated_at.day:02d}{header.generated_at.month:02d}{sequence:03d}"


def _provided_identifier(value: str | None, *, field: str, record: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise EdiValidationError(
            EdiDiagnostic("INVALID_TEXT", "O identificador deve ser texto.", field, record)
        )
    if not value.strip(" "):
        raise EdiValidationError(
            EdiDiagnostic("MISSING_FIELD", "O identificador não pode conter apenas espaços.", field, record)
        )
    return value


def _header(data: Conemb31) -> str:
    header = data.header
    if not isinstance(header.generated_at, datetime):
        raise EdiValidationError(
            EdiDiagnostic("INVALID_DATETIME", "A geração deve informar data e hora.", "generated_at", "000")
        )
    identifier = _provided_identifier(header.interchange_id, field="interchange_id", record="000") or _automatic_id(data)
    return assert_record(
        "000",
        "000"
        + text(header.sender, 35, field="sender", record="000")
        + text(header.recipient, 35, field="recipient", record="000")
        + format_date(header.generated_at.date(), short=True, field="generated_at", record="000")
        + f"{header.generated_at.hour:02d}{header.generated_at.minute:02d}"
        + text(identifier, 12, field="interchange_id", record="000")
        + (" " * 585),
    )


def _identifier(data: Conemb31, document: Conemb31Document, document_index: int) -> str:
    identifier = _provided_identifier(document.document_id, field="document_id", record="320") or _automatic_id(data, document_index)
    return assert_record(
        "320",
        "320" + text(identifier, 14, field="document_id", record="320") + (" " * 663),
    )


def _carrier(document: Conemb31Document) -> str:
    carrier = document.carrier
    return assert_record(
        "321",
        "321"
        + tax_id(carrier.tax_id, field="carrier.tax_id", record="321")
        + text(carrier.legal_name, 40, field="carrier.legal_name", record="321")
        + (" " * 623),
    )


def _knowledge(knowledge: Conemb31Knowledge, profile: str) -> str:
    values = knowledge.values
    if not knowledge.invoices:
        raise EdiValidationError(
            EdiDiagnostic("MISSING_FIELD", "O conhecimento deve informar ao menos uma nota embarcada.", "invoices", "322")
        )
    if len(knowledge.invoices) > 40:
        raise EdiValidationError(
            EdiDiagnostic(
                "TOO_MANY_INVOICES",
                "O CONEMB 3.1 estrito admite no máximo 40 notas por conhecimento.",
                "invoices",
                "322",
            )
        )
    if not isinstance(knowledge.cfop, str) or not knowledge.cfop.strip(" "):
        raise EdiValidationError(
            EdiDiagnostic("MISSING_FIELD", "O conhecimento deve informar CFOP.", "cfop", "322")
        )
    tax_substitutions = _STRICT_TAX_SUBSTITUTIONS if profile == "proceda_31" else _ACBR_TAX_SUBSTITUTIONS
    for invoice in knowledge.invoices:
        if not isinstance(invoice, Conemb31Invoice) or not isinstance(invoice.series, str) or not invoice.series.strip():
            raise EdiValidationError(
                EdiDiagnostic(
                    "INVALID_INVOICE",
                    "Cada nota embarcada deve informar série.",
                    "invoices.series",
                    "322",
                )
            )
    invoice_slots = "".join(
        text(invoice.series, 3, field="invoices.series", record="322")
        + digits(invoice.number, 8, field="invoices.number", record="322")
        for invoice in knowledge.invoices
    )
    invoice_slots += " " * (440 - len(invoice_slots))
    row = (
        "322"
        + text(knowledge.branch, 10, field="branch", record="322")
        + text(knowledge.series, 5, field="series", record="322")
        + text(knowledge.number, 12, field="number", record="322")
        + format_date(knowledge.issued_on, short=False, field="issued_on", record="322")
        + choice(knowledge.freight_condition, {"C", "F"}, field="freight_condition", record="322")
        + decimal(values.transported_weight, 7, 2, field="transported_weight", record="322")
        + decimal(values.total_freight, 15, 2, field="total_freight", record="322")
        + decimal(values.icms_base, 15, 2, field="icms_base", record="322")
        + decimal(values.icms_rate, 4, 2, field="icms_rate", record="322")
        + decimal(values.icms_amount, 15, 2, field="icms_amount", record="322")
        + decimal(values.freight_weight_volume, 15, 2, field="freight_weight_volume", record="322")
        + decimal(values.freight_value, 15, 2, field="freight_value", record="322")
        + decimal(values.sec_cat_value, 15, 2, field="sec_cat_value", record="322")
        + decimal(values.itr_value, 15, 2, field="itr_value", record="322")
        + decimal(values.dispatch_value, 15, 2, field="dispatch_value", record="322")
        + decimal(values.toll_value, 15, 2, field="toll_value", record="322")
        + decimal(values.ademe_gris_value, 15, 2, field="ademe_gris_value", record="322")
        + choice(knowledge.tax_substitution, tax_substitutions, field="tax_substitution", record="322")
        + (" " * 3)
        + tax_id(knowledge.issuer_tax_id, field="issuer_tax_id", record="322")
        + tax_id(knowledge.shipper_tax_id, field="shipper_tax_id", record="322")
        + invoice_slots
        + choice(knowledge.action, {"I", "C", "E"}, field="action", record="322")
        + choice(knowledge.knowledge_type, _KNOWLEDGE_TYPES, field="knowledge_type", record="322")
        + choice(knowledge.continuation, {"U", "C", " "}, field="continuation", record="322")
        + text(knowledge.cfop, 5, field="cfop", record="322")
    )
    return assert_record("322", row)


def _complement(complement: Conemb31Complement, profile: str) -> str:
    base = (
        "329"
        + text(
            choice(complement.transport_mode, _TRANSPORT_MODES | {""}, field="transport_mode", record="329"),
            5,
            field="transport_mode",
            record="329",
        )
        + decimal(complement.extra_expenses, 15, 2, field="extra_expenses", record="329")
        + decimal(complement.iss_amount, 15, 2, field="iss_amount", record="329")
        + text(complement.contractor_branch, 10, field="contractor_branch", record="329")
        + text(complement.contractor_series, 5, field="contractor_series", record="329")
        + text(complement.contractor_number, 12, field="contractor_number", record="329")
        + text(complement.collection_request, 15, field="collection_request", record="329")
        + text(complement.trip_document, 20, field="trip_document", record="329")
        + text(complement.authorization_document, 20, field="authorization_document", record="329")
    )
    if profile == "proceda_31":
        if complement.access_key or complement.document_type:
            raise EdiValidationError(
                EdiDiagnostic(
                    "UNSUPPORTED_329_EXTENSION",
                    "Chave de acesso e tipo documental exigem o perfil acbr_ve31_329.",
                    "complement",
                    "329",
                )
            )
        return assert_record("329", base + (" " * 560))
    return assert_record(
        "329",
        base
        + text(complement.access_key, 44, field="access_key", record="329")
        + text(
            choice(complement.document_type, _DOCUMENT_TYPES | {""}, field="document_type", record="329"),
            2,
            field="document_type",
            record="329",
        )
        + " "
        + (" " * 513),
    )


def _trailer(document: Conemb31Document) -> str:
    return assert_record(
        "323",
        "323"
        + decimal(len(document.knowledges), 4, 0, field="knowledge_count", record="323")
        + decimal(document.total_amount, 15, 2, field="total_amount", record="323")
        + (" " * 658),
    )


def _records(data: Conemb31) -> list[str]:
    if data.profile not in {"proceda_31", "acbr_ve31_329"}:
        raise EdiValidationError(
            EdiDiagnostic("UNSUPPORTED_PROFILE", "O perfil CONEMB informado não é suportado.", "profile")
        )
    if not data.documents:
        raise EdiValidationError(EdiDiagnostic("MISSING_DOCUMENT", "Informe ao menos um documento CONEMB.", "documents"))
    rows = [_header(data)]
    for document_index, document in enumerate(data.documents):
        if not document.knowledges:
            raise EdiValidationError(
                EdiDiagnostic("MISSING_KNOWLEDGE", "Informe ao menos um conhecimento por documento.", "knowledges", "320")
            )
        rows.extend((_identifier(data, document, document_index), _carrier(document)))
        for knowledge in document.knowledges:
            rows.append(_knowledge(knowledge, data.profile))
            if knowledge.complement is not None:
                rows.append(_complement(knowledge.complement, data.profile))
        rows.append(_trailer(document))
    return rows


class Conemb31Generator:
    def generate(self, data: Conemb31) -> EdiGenerationResult:
        if not isinstance(data, Conemb31):
            return EdiGenerationResult(
                errors=(EdiDiagnostic("INVALID_INPUT", "A entrada deve ser uma instância de Conemb31."),)
            )
        try:
            rows = _records(data)
            content = ("\r\n".join(rows) + "\r\n").encode(ENCODING)
        except EdiValidationError as exc:
            return EdiGenerationResult(errors=(exc.diagnostic,))
        except (AttributeError, TypeError):
            return EdiGenerationResult(
                errors=(EdiDiagnostic("INVALID_INPUT", "A entrada contém um modelo CONEMB inválido."),)
            )
        return EdiGenerationResult(
            content=content,
            sha256=sha256(content).hexdigest(),
            record_counts=Counter(row[:3] for row in rows),
        )


def _parse_error(code: str, message: str, *, line: int | None = None, field: str | None = None, record: str | None = None) -> EdiParseError:
    return EdiParseError(EdiDiagnostic(code, message, field=field, record=record), line=line)


def _rows(content: bytes) -> list[str]:
    if not isinstance(content, bytes):
        raise _parse_error("INVALID_CONTENT", "O arquivo CONEMB deve ser informado como bytes.")
    if not content.endswith(b"\r\n"):
        raise _parse_error("INVALID_LINE_ENDING", "O arquivo CONEMB deve terminar cada registro com CRLF.")
    raw_rows = content[:-2].split(b"\r\n")
    if not raw_rows or raw_rows == [b""]:
        raise _parse_error("EMPTY_FILE", "O arquivo CONEMB não possui registros.")
    rows: list[str] = []
    for line, raw in enumerate(raw_rows, start=1):
        if b"\r" in raw or b"\n" in raw:
            raise _parse_error("INVALID_LINE_ENDING", "O arquivo contém quebra de linha inválida.", line=line)
        if len(raw) != 680:
            record = raw[:3].decode(ENCODING, errors="replace")
            raise _parse_error(
                "INVALID_RECORD_LENGTH",
                "Cada registro CONEMB 3.1 deve ter 680 posições.",
                line=line,
                record=record,
            )
        try:
            rows.append(raw.decode(ENCODING))
        except UnicodeDecodeError as exc:  # pragma: no cover - ISO-8859-1 decodes every byte
            raise _parse_error("INVALID_ENCODING", "O arquivo não está em ISO-8859-1.", line=line) from exc
    return rows


def _field(row: str, start: int, end: int) -> str:
    return row[start:end]


def _parse_text(row: str, start: int, end: int, *, line: int, record: str, field: str) -> str:
    value = _field(row, start, end)
    if has_control_character(value):
        raise _parse_error("INVALID_TEXT", "O campo alfanumérico contém caractere inválido.", line=line, record=record, field=field)
    return value.rstrip(" ")


def _parse_digits(row: str, start: int, end: int, *, line: int, record: str, field: str) -> str:
    value = _field(row, start, end)
    if not value.isascii() or not value.isdigit():
        raise _parse_error("INVALID_NUMERIC", "O campo numérico deve conter apenas dígitos.", line=line, record=record, field=field)
    return value


def _parse_decimal(row: str, start: int, end: int, scale: int, *, line: int, record: str, field: str) -> Decimal:
    digits_value = _parse_digits(row, start, end, line=line, record=record, field=field)
    return Decimal(int(digits_value)).scaleb(-scale)


def _parse_date(row: str, start: int, end: int, pattern: str, *, line: int, record: str, field: str):
    value = _parse_digits(row, start, end, line=line, record=record, field=field)
    try:
        return datetime.strptime(value, pattern)
    except ValueError as exc:
        raise _parse_error("INVALID_DATE", "A data do registro é inválida.", line=line, record=record, field=field) from exc


def _require_code(rows: list[str], index: int, expected: str) -> str:
    if index >= len(rows):
        raise _parse_error("MISSING_RECORD", f"O registro {expected} é obrigatório.", record=expected)
    row = rows[index]
    actual = row[:3]
    if actual != expected:
        raise _parse_error(
            "INVALID_RECORD_ORDER",
            f"Era esperado o registro {expected}, mas foi encontrado {actual}.",
            line=index + 1,
            record=actual,
        )
    return row


def _require_blank(row: str, start: int, end: int, *, line: int, record: str, field: str) -> None:
    if _field(row, start, end).strip(" "):
        raise _parse_error(
            "UNSUPPORTED_EXTENSION",
            "O perfil PROCEDA 3.1 estrito não permite dados no filler reservado.",
            line=line,
            record=record,
            field=field,
        )


def _parse_header(row: str, line: int) -> Conemb31Header:
    _require_blank(row, 95, 680, line=line, record="000", field="filler")
    date_part = _parse_date(row, 73, 79, "%d%m%y", line=line, record="000", field="generated_at")
    hour = _parse_digits(row, 79, 81, line=line, record="000", field="generated_at")
    minute = _parse_digits(row, 81, 83, line=line, record="000", field="generated_at")
    try:
        generated_at = date_part.replace(hour=int(hour), minute=int(minute))
    except ValueError as exc:
        raise _parse_error("INVALID_TIME", "A hora do cabeçalho é inválida.", line=line, record="000", field="generated_at") from exc
    interchange_id = _parse_text(row, 83, 95, line=line, record="000", field="interchange_id")
    if not interchange_id:
        raise _parse_error("MISSING_FIELD", "O identificador do intercâmbio é obrigatório.", line=line, record="000", field="interchange_id")
    sequence = int(interchange_id[-3:]) if interchange_id[-3:].isdigit() else 0
    return Conemb31Header(
        sender=_parse_text(row, 3, 38, line=line, record="000", field="sender"),
        recipient=_parse_text(row, 38, 73, line=line, record="000", field="recipient"),
        generated_at=generated_at,
        sequence=sequence,
        interchange_id=interchange_id,
    )


def _parse_carrier(row: str, line: int) -> Conemb31Carrier:
    _require_blank(row, 57, 680, line=line, record="321", field="filler")
    return Conemb31Carrier(
        tax_id=_parse_digits(row, 3, 17, line=line, record="321", field="tax_id"),
        legal_name=_parse_text(row, 17, 57, line=line, record="321", field="legal_name"),
    )


def _parse_invoices(row: str, line: int) -> tuple[Conemb31Invoice, ...]:
    invoices: list[Conemb31Invoice] = []
    empty_slot_found = False
    for position in range(232, 672, 11):
        series_raw = _field(row, position, position + 3)
        number_raw = _field(row, position + 3, position + 11)
        if series_raw == " " * 3 and number_raw == " " * 8:
            empty_slot_found = True
            continue
        if empty_slot_found:
            raise _parse_error(
                "NONCONTIGUOUS_INVOICES",
                "As notas embarcadas devem ocupar slots contínuos no registro 322.",
                line=line,
                record="322",
                field="invoices",
            )
        series = _parse_text(row, position, position + 3, line=line, record="322", field="invoices.series")
        if not series:
            raise _parse_error("INVALID_INVOICE", "A nota embarcada deve informar série.", line=line, record="322", field="invoices.series")
        number = _parse_digits(row, position + 3, position + 11, line=line, record="322", field="invoices.number")
        invoices.append(Conemb31Invoice(series=series, number=number.lstrip("0") or "0"))
    return tuple(invoices)


def _parse_knowledge(row: str, line: int, profile: str) -> Conemb31Knowledge:
    _require_blank(row, 201, 204, line=line, record="322", field="filler")
    freight_condition = _field(row, 38, 39)
    tax_substitution = _field(row, 200, 201)
    action = _field(row, 672, 673)
    knowledge_type = _field(row, 673, 674)
    continuation = _field(row, 674, 675)
    tax_substitutions = _STRICT_TAX_SUBSTITUTIONS if profile == "proceda_31" else _ACBR_TAX_SUBSTITUTIONS
    for value, allowed, field in (
        (freight_condition, {"C", "F"}, "freight_condition"),
        (tax_substitution, tax_substitutions, "tax_substitution"),
        (action, {"I", "C", "E"}, "action"),
        (knowledge_type, _KNOWLEDGE_TYPES, "knowledge_type"),
        (continuation, {"U", "C", " "}, "continuation"),
    ):
        if value not in allowed:
            raise _parse_error("INVALID_CODE", "O código informado não é aceito pelo leiaute.", line=line, record="322", field=field)
    values = Conemb31Values(
        transported_weight=_parse_decimal(row, 39, 46, 2, line=line, record="322", field="transported_weight"),
        total_freight=_parse_decimal(row, 46, 61, 2, line=line, record="322", field="total_freight"),
        icms_base=_parse_decimal(row, 61, 76, 2, line=line, record="322", field="icms_base"),
        icms_rate=_parse_decimal(row, 76, 80, 2, line=line, record="322", field="icms_rate"),
        icms_amount=_parse_decimal(row, 80, 95, 2, line=line, record="322", field="icms_amount"),
        freight_weight_volume=_parse_decimal(row, 95, 110, 2, line=line, record="322", field="freight_weight_volume"),
        freight_value=_parse_decimal(row, 110, 125, 2, line=line, record="322", field="freight_value"),
        sec_cat_value=_parse_decimal(row, 125, 140, 2, line=line, record="322", field="sec_cat_value"),
        itr_value=_parse_decimal(row, 140, 155, 2, line=line, record="322", field="itr_value"),
        dispatch_value=_parse_decimal(row, 155, 170, 2, line=line, record="322", field="dispatch_value"),
        toll_value=_parse_decimal(row, 170, 185, 2, line=line, record="322", field="toll_value"),
        ademe_gris_value=_parse_decimal(row, 185, 200, 2, line=line, record="322", field="ademe_gris_value"),
    )
    invoices = _parse_invoices(row, line)
    if not invoices:
        raise _parse_error("MISSING_FIELD", "O conhecimento deve informar ao menos uma nota embarcada.", line=line, record="322", field="invoices")
    cfop = _parse_text(row, 675, 680, line=line, record="322", field="cfop")
    if not cfop:
        raise _parse_error("MISSING_FIELD", "O conhecimento deve informar CFOP.", line=line, record="322", field="cfop")
    return Conemb31Knowledge(
        branch=_parse_text(row, 3, 13, line=line, record="322", field="branch"),
        series=_parse_text(row, 13, 18, line=line, record="322", field="series"),
        number=_parse_text(row, 18, 30, line=line, record="322", field="number"),
        issued_on=_parse_date(row, 30, 38, "%d%m%Y", line=line, record="322", field="issued_on").date(),
        freight_condition=freight_condition,
        values=values,
        tax_substitution=tax_substitution,
        issuer_tax_id=_parse_digits(row, 204, 218, line=line, record="322", field="issuer_tax_id"),
        shipper_tax_id=_parse_digits(row, 218, 232, line=line, record="322", field="shipper_tax_id"),
        invoices=invoices,
        action=action,
        knowledge_type=knowledge_type,
        continuation=continuation,
        cfop=cfop,
    )


def _parse_complement(row: str, line: int, profile: str) -> Conemb31Complement:
    access_key = ""
    document_type = ""
    if profile == "proceda_31":
        _require_blank(row, 120, 680, line=line, record="329", field="filler")
    else:
        if row[166] != " ":
            raise _parse_error(
                "INVALID_329_EXTENSION",
                "O perfil ACBr exige um terceiro caractere em branco após o tipo documental.",
                line=line,
                record="329",
                field="document_type",
            )
        _require_blank(row, 167, 680, line=line, record="329", field="filler")
        access_key = _parse_text(row, 120, 164, line=line, record="329", field="access_key")
        document_type = _parse_text(row, 164, 166, line=line, record="329", field="document_type")
        if document_type and document_type not in _DOCUMENT_TYPES:
            raise _parse_error("INVALID_CODE", "O tipo documental não é aceito pelo ACBr.", line=line, record="329", field="document_type")
    transport_mode = _parse_text(row, 3, 8, line=line, record="329", field="transport_mode")
    if transport_mode not in _TRANSPORT_MODES | {""}:
        raise _parse_error("INVALID_CODE", "O meio de transporte não é aceito pelo ACBr.", line=line, record="329", field="transport_mode")
    return Conemb31Complement(
        transport_mode=transport_mode,
        extra_expenses=_parse_decimal(row, 8, 23, 2, line=line, record="329", field="extra_expenses"),
        iss_amount=_parse_decimal(row, 23, 38, 2, line=line, record="329", field="iss_amount"),
        contractor_branch=_parse_text(row, 38, 48, line=line, record="329", field="contractor_branch"),
        contractor_series=_parse_text(row, 48, 53, line=line, record="329", field="contractor_series"),
        contractor_number=_parse_text(row, 53, 65, line=line, record="329", field="contractor_number"),
        collection_request=_parse_text(row, 65, 80, line=line, record="329", field="collection_request"),
        trip_document=_parse_text(row, 80, 100, line=line, record="329", field="trip_document"),
        authorization_document=_parse_text(row, 100, 120, line=line, record="329", field="authorization_document"),
        access_key=access_key,
        document_type=document_type,
    )


def _parse_trailer(row: str, line: int, knowledge_count: int) -> Decimal:
    _require_blank(row, 22, 680, line=line, record="323", field="filler")
    declared_count = int(_parse_digits(row, 3, 7, line=line, record="323", field="knowledge_count"))
    if declared_count != knowledge_count:
        raise _parse_error(
            "INVALID_TOTAL_COUNT",
            "A quantidade do totalizador não corresponde aos conhecimentos lidos.",
            line=line,
            record="323",
            field="knowledge_count",
        )
    return _parse_decimal(row, 7, 22, 2, line=line, record="323", field="total_amount")


def parse_conemb31(content: bytes, *, profile: str = "proceda_31") -> Conemb31:
    """Leia um arquivo CONEMB 3.1 e devolva seu modelo tipado."""
    if profile not in {"proceda_31", "acbr_ve31_329"}:
        raise _parse_error("UNSUPPORTED_PROFILE", "O perfil CONEMB informado não é suportado.", field="profile")
    rows = _rows(content)
    _require_code(rows, 0, "000")
    header = _parse_header(rows[0], 1)
    documents: list[Conemb31Document] = []
    index = 1
    while index < len(rows):
        identifier = _require_code(rows, index, "320")
        _require_blank(identifier, 17, 680, line=index + 1, record="320", field="filler")
        document_id = _parse_text(identifier, 3, 17, line=index + 1, record="320", field="document_id")
        if not document_id:
            raise _parse_error("MISSING_FIELD", "O identificador do documento é obrigatório.", line=index + 1, record="320", field="document_id")
        index += 1
        carrier_row = _require_code(rows, index, "321")
        carrier = _parse_carrier(carrier_row, index + 1)
        index += 1
        knowledges: list[Conemb31Knowledge] = []
        while index < len(rows) and rows[index][:3] == "322":
            knowledge = _parse_knowledge(rows[index], index + 1, profile)
            index += 1
            if index < len(rows) and rows[index][:3] == "329":
                knowledge = Conemb31Knowledge(
                    branch=knowledge.branch,
                    series=knowledge.series,
                    number=knowledge.number,
                    issued_on=knowledge.issued_on,
                    freight_condition=knowledge.freight_condition,
                    values=knowledge.values,
                    tax_substitution=knowledge.tax_substitution,
                    issuer_tax_id=knowledge.issuer_tax_id,
                    shipper_tax_id=knowledge.shipper_tax_id,
                    invoices=knowledge.invoices,
                    action=knowledge.action,
                    knowledge_type=knowledge.knowledge_type,
                    continuation=knowledge.continuation,
                    cfop=knowledge.cfop,
                    complement=_parse_complement(rows[index], index + 1, profile),
                )
                index += 1
            knowledges.append(knowledge)
        if not knowledges:
            raise _parse_error("MISSING_RECORD", "O documento deve possuir ao menos um registro 322.", line=index + 1, record="320")
        trailer = _require_code(rows, index, "323")
        total_amount = _parse_trailer(trailer, index + 1, len(knowledges))
        documents.append(
            Conemb31Document(
                document_id=document_id,
                carrier=carrier,
                knowledges=tuple(knowledges),
                total_amount=total_amount,
            )
        )
        index += 1
    if not documents:
        raise _parse_error("MISSING_RECORD", "O registro 320 é obrigatório.", line=2, record="320")
    return Conemb31(header=header, documents=tuple(documents), profile=profile)
