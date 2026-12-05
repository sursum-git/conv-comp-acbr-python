from collections import Counter
from collections.abc import Iterable

from ..records import Record


_BLOCK_ORDER = "0BCDEGHK1"
_CONTROL_CODES = ("9001", "9900", "9990", "9999")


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
