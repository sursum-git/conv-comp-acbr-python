from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class EdiDiagnostic:
    code: str
    message: str
    field: str | None = None
    record: str | None = None
    reference: str | None = None


@dataclass(frozen=True, slots=True)
class EdiGenerationResult:
    content: bytes | None = None
    sha256: str | None = None
    record_counts: Mapping[str, int] = field(default_factory=dict)
    warnings: tuple[EdiDiagnostic, ...] = ()
    errors: tuple[EdiDiagnostic, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "record_counts", MappingProxyType(dict(self.record_counts)))
        if self.errors and (self.content is not None or self.sha256 is not None):
            raise ValueError("Uma geração com erros não pode conter arquivo nem hash.")


class EdiParseError(ValueError):
    def __init__(self, diagnostic: EdiDiagnostic, *, line: int | None = None) -> None:
        self.diagnostic = diagnostic
        self.line = line
        location = f"Linha {line}: " if line is not None else ""
        super().__init__(f"{location}{diagnostic.message}")


class EdiValidationError(ValueError):
    def __init__(self, diagnostic: EdiDiagnostic) -> None:
        self.diagnostic = diagnostic
        super().__init__(diagnostic.message)
