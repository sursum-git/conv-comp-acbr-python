"""Geração em memória de uma escrituração mensal EFD ICMS/IPI."""

from collections import Counter
from collections.abc import Iterator
from hashlib import sha256

from .blocks.assessment import AssessmentError, build_block_e
from .blocks.base import RegistrationError, build_block_0, build_envelopes
from .blocks.documents import build_block_c
from .blocks.inventory import InventoryError, build_block_h
from .diagnostics import Diagnostic, GenerationResult
from .formatting import FormattingError
from .layout import UnsupportedPeriodError, select_layout
from .models import EfdInput
from .records import Record, serialize_bytes
from .validation import input_errors, type_errors


def _validate_references(records: list[Record]) -> Iterator[Diagnostic]:
    catalog = {code: {r.fields[0] for r in records if r.code == code} for code in ("0150", "0200")}
    for record in records:
        if record.code in {"E113", "E531"}:
            links = [("0150", "COD_PART", record.fields[0]), ("0200", "COD_ITEM", record.fields[6])]
        elif record.code == "C197":
            links = [("0200", "COD_ITEM", record.fields[2])]
        else:
            continue
        for target, field, value in links:
            if value and value not in catalog[target]:
                yield Diagnostic("UNKNOWN_REFERENCE", f"A referência deve constar no registro {target}.",
                                 field, record.code, str(value))


class EfdFiscalGenerator:
    def generate(self, data: EfdInput) -> GenerationResult:
        """Entregue os bytes finais e seu hash, ou os diagnósticos da entrada."""
        errors = tuple(type_errors(data))
        if errors:
            return GenerationResult(errors=errors)
        try:
            layout = select_layout(data.period_end)
        except UnsupportedPeriodError as exc:
            return GenerationResult(errors=(Diagnostic("UNSUPPORTED_PERIOD", str(exc), "DT_FIN", "0000"),))

        problems = list(input_errors(data))
        records: list[Record] = []
        try:
            records.extend(build_block_0(data, layout.code))
        except RegistrationError as exc:
            problems.append(exc.diagnostic)
        records.extend(build_block_c(data))
        for builder in (build_block_e, build_block_h):
            try:
                records.extend(builder(data))
            except (AssessmentError, InventoryError) as exc:
                problems.append(exc.diagnostic)
        problems.extend(_validate_references(records))
        if problems:
            return GenerationResult(errors=tuple(problems))

        # O contrato cobre períodos sem obrigações complementares declaradas.
        records.extend(Record(f"{block}001", (1,)) for block in "BDGK")
        records.append(Record("1010", ("N",) * 13))
        final = build_envelopes(records)
        try:
            content = serialize_bytes(final)
        except FormattingError as exc:
            return GenerationResult(errors=(exc.diagnostic,))
        return GenerationResult(content, sha256(content).hexdigest(), Counter(row.code for row in final))
