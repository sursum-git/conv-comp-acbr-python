from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str
    message: str
    field: str | None = None
    record: str | None = None
    reference: str | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    content: bytes | None = None
    sha256: str | None = None
    record_counts: Mapping[str, int] = field(default_factory=dict)
    warnings: tuple[Diagnostic, ...] = ()
    errors: tuple[Diagnostic, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "record_counts", MappingProxyType(dict(self.record_counts)))
        if self.errors and (self.content is not None or self.sha256 is not None):
            raise ValueError("Uma geração com erros não pode ter conteúdo nem hash.")
