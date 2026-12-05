from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class LayoutDefinition:
    code: str
    effective_from: date


class UnsupportedPeriodError(ValueError):
    """O período informado termina antes do primeiro leiaute implementado."""


_LAYOUT_021 = LayoutDefinition(code="021", effective_from=date(2027, 1, 1))


def select_layout(period_end: date) -> LayoutDefinition:
    if period_end < _LAYOUT_021.effective_from:
        raise UnsupportedPeriodError(
            f"Nenhum leiaute EFD ICMS/IPI implementado para o período "
            f"encerrado em {period_end.isoformat()}."
        )
    return _LAYOUT_021
