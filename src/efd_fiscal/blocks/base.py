from collections import Counter
from collections.abc import Iterable

from ..records import Record
from ..models import Accountant, EfdInput, Participant, Product, Unit


_BLOCK_ORDER = "0BCDEGHK1"
_CONTROL_CODES = ("9001", "9900", "9990", "9999")


def build_block_0(data: EfdInput) -> list[Record]:
    """Construa os registros cadastrais mínimos do Bloco 0."""
    establishment = data.establishment
    participants = _participants(data)
    products = _products(data)
    units = _units(data, products)
    records = [
        Record(
            "0000",
            (
                "021",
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
                "0",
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
    records.extend(_participant_record(participant) for participant in participants)
    records.extend(Record("0190", (unit.code, unit.description)) for unit in units)
    records.extend(_product_record(product) for product in products)
    records.extend(
        Record("0500", (
            account.effective_date, account.nature_code, account.account_type,
            account.level, account.code, account.name,
        ))
        for account in data.accounts
    )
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
        if document.participant is not None:
            unique.setdefault(document.participant.code, document.participant)
    return list(unique.values())


def _products(data: EfdInput) -> list[Product]:
    unique = {product.code: product for product in data.products}
    for document in data.documents:
        for item in document.items:
            unique.setdefault(item.product.code, item.product)
    return list(unique.values())


def _units(data: EfdInput, products: list[Product]) -> list[Unit]:
    unique: dict[str, Unit] = {}
    for product in products:
        unique.setdefault(product.unit.code, product.unit)
    for document in data.documents:
        for item in document.items:
            if item.unit is not None:
                unique.setdefault(item.unit.code, item.unit)
    return list(unique.values())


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
        ),
    )


def _product_record(product: Product) -> Record:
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
