"""Diagnósticos e resultado de geração de uma remessa."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str
    message: str
    field: str | None = None
    reference: str | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    content: bytes | None = None
    warnings: tuple[Diagnostic, ...] = ()
    errors: tuple[Diagnostic, ...] = ()

    def __post_init__(self) -> None:
        if self.errors and self.content is not None:
            raise ValueError("Uma geração com erros não pode ter conteúdo.")
