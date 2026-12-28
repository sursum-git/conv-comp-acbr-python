"""Informações opcionais W da remessa BB, com uso conforme FEBRABAN."""

from ._cnab240 import _InvalidField, _record, _text
from .models import BBComplementaryInformation


def _bb_information_records(entries: object, sequence: int) -> tuple[str, ...]:
    if (not isinstance(entries, tuple) or not 1 <= len(entries) <= 9
            or not all(isinstance(entry, BBComplementaryInformation) for entry in entries)):
        raise _InvalidField("information", "Informe de uma a nove informações W para o pagamento.")
    result = []
    for offset, entry in enumerate(entries):
        if entry.usage not in ("1", "2"):
            raise _InvalidField("usage", "Informe 1 para uso da empresa ou 2 para impressão.")
        def message(value: str, field: str) -> str:
            return " " * 80 if value == "" else _text(value, 80, field)
        result.append(_record(
            "00100013", f"{sequence + offset:05d}", "W", str(offset + 1), entry.usage,
            message(entry.information_1, "information_1"), message(entry.information_2, "information_2"),
            " " * 2, " " * 50, " " * 2, "0" * 10,
        ))
    return tuple(result)
