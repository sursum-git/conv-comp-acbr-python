"""Leitura de retorno Inter 107/046 com modalidades financeiras em lotes separados."""

from dataclasses import dataclass, field
from datetime import date

from ._inter_return import read_inter_return
from ._cnab240_return import _raw_file_header
from .inter_account_return import InterAccountReturnBatch, _batch as _account_batch
from .inter_boleto_return import InterBoletoReturnBatch, _batch as _boleto_batch
from .inter_concession_return import InterConcessionReturnBatch, _batch as _concession_batch
from .inter_payroll_return import InterPayrollReturnBatch, _batch as _payroll_batch


@dataclass(frozen=True, slots=True)
class InterReturn:
    """Retorno misto Inter; todos os pagamentos permanecem para conferência."""

    file_version: str
    file_sequence: int
    generated_on: date | None
    batches: tuple[InterAccountReturnBatch | InterBoletoReturnBatch | InterConcessionReturnBatch | InterPayrollReturnBatch, ...]
    batch_types: tuple[str, ...]
    raw_header: str = field(default="", kw_only=True, repr=False, compare=False)


def _batch(number, rows, confirmed, *, origin, generated):
    header = rows[0]
    if header[7:11] == "1C30" and header[11:16] == "01046":
        return "payroll", _payroll_batch(number, rows, False, origin=origin, generated=generated)
    if header[7:11] != "1C20" or header[13:16] != "046":
        raise ValueError(f"Lote {number}: retorno financeiro Inter não suportado.")
    form = header[11:13]
    if form in ("01", "03", "45"):
        family, parser = "account", _account_batch
    elif form in ("30", "31", "47"):
        family, parser = "boleto", _boleto_batch
    elif form == "11":
        family, parser = "concession", _concession_batch
    else:
        raise ValueError(f"Lote {number}: forma de retorno Inter não suportada.")
    # O retorno periódico não garante correspondência com uma única remessa.
    return family, parser(number, rows, False, origin=origin, generated=generated)


def parse_inter_return(content: bytes, *, production: bool = False) -> InterReturn:
    """Lê lotes 107/046 de conta, boleto e arrecadação, para conferência manual."""
    sequence, generated, tagged = read_inter_return(
        content, production=production, parse_batch=_batch,
        empty_message="Esperado ao menos um lote financeiro Inter.",
    )
    return InterReturn("107", sequence, generated, tuple(batch for _, batch in tagged),
                       tuple(family for family, _ in tagged), raw_header=_raw_file_header(content))
