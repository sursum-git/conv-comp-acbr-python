from collections import Counter
from collections.abc import Iterable
from datetime import date

from ..diagnostics import Diagnostic
from ..models import Accountant, DocumentStatus, EfdInput, FiscalItem, Participant, Product, Unit
from ..records import Record


_BLOCK_ORDER = "0BCDEGHK1"
_CONTROL_CODES = ("9001", "9900", "9990", "9999")
_ACCOUNT_NATURES = {"01", "02", "03", "04", "05", "09"}


class RegistrationError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def build_block_0(data: EfdInput, layout_code: str = "021") -> list[Record]:
    """Construa os registros cadastrais mínimos do Bloco 0."""
    establishment = data.establishment
    participants = _participants(data)
    products = _products(data)
    units = _units(data, products)
    records = [
        Record(
            "0000",
            (
                layout_code,
                "0",
                data.period_start,
                data.period_end,
                establishment.name,
                establishment.cnpj,
                None,
                establishment.state,
                establishment.state_registration,
                establishment.municipality_code,
                None,
                None,
                establishment.profile,
                "0" if establishment.is_industrial else "1",
            ),
        ),
        Record(
            "0005",
            (
                establishment.trade_name or establishment.name,
                establishment.postal_code,
                establishment.address,
                establishment.address_number,
                establishment.address_complement,
                establishment.district,
                establishment.phone,
                establishment.fax,
                establishment.email,
            ),
        ),
        _accountant_record(data.accountant),
    ]
    if establishment.is_industrial and establishment.industrial_class is not None:
        records.insert(1, Record("0002", (establishment.industrial_class,)))
    records.extend(_participant_record(participant) for participant in participants)
    records.extend(Record("0190", (unit.code, unit.description)) for unit in units)
    records.extend(_product_record(product) for product in products)
    observations = {
        adj.observation_code: adj.observation_text
        for doc in data.documents if doc.status != DocumentStatus.CANCELLED
        for adj in doc.adjustments if adj.observation_code
    }
    records.extend(Record("0460", pair) for pair in observations.items())
    records.extend(_account_records(data))
    return [*records, Record("0990", (len(records) + 1,))]


def _accountant_record(accountant: Accountant | None) -> Record:
    if accountant is None:
        return Record("0100", (None,) * 13)
    return Record(
        "0100",
        (
            accountant.name,
            accountant.cpf,
            accountant.crc,
            accountant.cnpj,
            accountant.postal_code,
            accountant.address,
            accountant.address_number,
            accountant.address_complement,
            accountant.district,
            accountant.phone,
            accountant.fax,
            accountant.email,
            accountant.municipality_code,
        ),
    )


def _participants(data: EfdInput) -> list[Participant]:
    unique: dict[str, Participant] = {}
    for document in data.documents:
        if document.status != DocumentStatus.CANCELLED and document.participant is not None:
            unique.setdefault(document.participant.code, document.participant)
    return list(unique.values())


def _products(data: EfdInput) -> list[Product]:
    items = tuple(_document_items(data))
    codes = {
        item.product.code for doc in data.documents
        if doc.status != DocumentStatus.CANCELLED and doc.access_key[6:20] != data.establishment.cnpj
        for item in doc.items
    }
    codes.update(
        adjustment.item_code
        for document in data.documents
        if document.status is not DocumentStatus.CANCELLED
        for adjustment in document.adjustments
        if adjustment.item_code
    )
    if data.inventory is not None:
        codes.update(item.product_code for item in data.inventory.items)
    if data.assessment is not None:
        ipi = data.assessment.ipi
        ipi_adjustments = ipi.adjustments if ipi is not None else ()
        codes.update(
            reference.item_code
            for adjustment in (*data.assessment.icms_adjustments, *ipi_adjustments)
            for reference in adjustment.documents
            if reference.item_code
        )

    unique = {product.code: product for product in data.products}
    for item in items:
        unique.setdefault(item.product.code, item.product)
    for document in data.documents:
        if document.status is DocumentStatus.CANCELLED:
            for item in document.items:
                unique.setdefault(item.product.code, item.product)
    return [product for code, product in unique.items() if code in codes]


def _document_items(data: EfdInput) -> Iterable[FiscalItem]:
    for document in data.documents:
        if document.status is not DocumentStatus.CANCELLED:
            yield from document.items


def _units(data: EfdInput, products: list[Product]) -> list[Unit]:
    unique: dict[str, Unit] = {}
    for product in products:
        unique.setdefault(product.unit.code, product.unit)
    for item in _document_items(data):
        if item.unit is not None:
            unique.setdefault(item.unit.code, item.unit)
    return list(unique.values())


def _account_error(code: str, field: str, message: str, account_code: str) -> RegistrationError:
    return RegistrationError(Diagnostic(code, message, record="0500", field=field, reference=account_code))


def _account_records(data: EfdInput) -> Iterable[Record]:
    seen: set[tuple[date, str]] = set()
    for account in data.accounts:
        if account.effective_date > data.period_end:
            raise _account_error("INVALID_ACCOUNT_DATE", "DT_ALT", "A data da conta deve ser até o fim do período.", account.code)
        if account.nature_code not in _ACCOUNT_NATURES:
            raise _account_error("INVALID_ACCOUNT_NATURE", "COD_NAT_CC", "Informe uma natureza de conta válida.", account.code)
        if account.account_type not in {"A", "S"}:
            raise _account_error("INVALID_ACCOUNT_TYPE", "IND_CTA", "Informe o tipo de conta A ou S.", account.code)
        key = (account.effective_date, account.code)
        if key in seen:
            raise _account_error("DUPLICATE_ACCOUNT", "COD_CTA", "A conta já consta nesta data.", account.code)
        seen.add(key)
        yield Record("0500", (
            account.effective_date, account.nature_code, account.account_type,
            account.level, account.code, account.name,
        ))


def _participant_record(participant: Participant) -> Record:
    return Record(
        "0150",
        (
            participant.code,
            participant.name,
            participant.country_code,
            participant.cnpj,
            participant.cpf,
            participant.state_registration,
            participant.municipality_code,
            None,
            participant.address,
            participant.address_number,
            participant.address_complement,
            participant.district,
        ),
    )


def _product_record(product: Product) -> Record:
    if product.item_type not in {"00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "99"}:
        raise RegistrationError(Diagnostic("INVALID_ITEM_TYPE", "Informe um tipo de item válido.",
                                           "TIPO_ITEM", "0200", product.code))
    return Record(
        "0200",
        (
            product.code,
            product.description,
            None,
            None,
            product.unit.code,
            product.item_type,
            product.ncm,
            None,
            None,
            None,
            None,
            None,
        ),
    )


def build_block(block: str, records: Iterable[Record]) -> list[Record]:
    """Monte a abertura e o encerramento de um bloco de dados."""
    opening = f"{block}001"
    closing = f"{block}990"
    header = []
    body = []
    for record in records:
        if record.code in (opening, closing):
            continue
        if record.code == "0000":
            header.append(record)
        else:
            body.append(record)

    has_data = block == "0" or bool(body)
    return [
        *header,
        Record(opening, (0 if has_data else 1,)),
        *body,
        Record(closing, (len(header) + len(body) + 2,)),
    ]


def build_envelopes(records: Iterable[Record]) -> list[Record]:
    """Recalcule os envelopes dos blocos informados e finalize o arquivo."""
    blocks: dict[str, list[Record]] = {}
    for record in records:
        if record.code in _CONTROL_CODES:
            continue
        block = record.code[:1]
        if not block or block not in _BLOCK_ORDER:
            raise ValueError(f"Bloco EFD inválido para o registro {record.code}.")
        blocks.setdefault(block, []).append(record)

    final_records = [
        record
        for block in _BLOCK_ORDER
        if block in blocks
        for record in build_block(block, blocks[block])
    ]
    counts = Counter(record.code for record in final_records)
    counts.update(_CONTROL_CODES)
    counts["9900"] = len(counts)
    summaries = [Record("9900", (code, counts[code])) for code in sorted(counts)]

    # O 9999 entra nas contagens do bloco 9 e do arquivo.
    control_line_count = len(summaries) + 3
    return [
        *final_records,
        Record("9001", (0,)),
        *summaries,
        Record("9990", (control_line_count,)),
        Record("9999", (len(final_records) + control_line_count,)),
    ]
