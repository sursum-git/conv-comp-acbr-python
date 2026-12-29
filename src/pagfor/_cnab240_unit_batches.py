"""Composição de lotes independentes gerados pelos adaptadores CNAB 240."""

from ._cnab240 import _InvalidField, _InvalidRecordWidth, _assemble_batches, _require_batch_remittances
from .diagnostics import Diagnostic, GenerationResult


def _generate_unit_batches(remittances, batch_options, *, generate, bank: str, name: str,
                           allowed: frozenset[str]) -> GenerationResult:
    try:
        remittances = _require_batch_remittances(remittances)
        if batch_options is None:
            batch_options = ({},) * len(remittances)
        if not isinstance(batch_options, tuple) or len(batch_options) != len(remittances):
            raise _InvalidField("batch_options", "Informe uma opção para cada lote.")
        files = []
        warnings = []
        for remittance, options in zip(remittances, batch_options):
            if not isinstance(options, dict) or any(key not in allowed for key in options):
                raise _InvalidField("batch_options", f"Informe apenas opções de lote {name} reconhecidas.")
            result = generate(remittance, **options)
            if result.errors:
                return result
            warnings.extend(result.warnings)
            files.append(result.content.decode("ascii").splitlines())
        header, reserved = files[0][0], files[0][-1][29:]
        if any(rows[0] != header or rows[-1][29:] != reserved for rows in files[1:]):
            raise _InvalidField("remittances", f"Os lotes {name} devem usar o mesmo cabeçalho e perfil de arquivo.")
        if sum(len(rows) - 2 for rows in files) + 2 > 999999:
            raise _InvalidField("remittances", "O arquivo admite até 999999 registros físicos.")
        return GenerationResult(content=_assemble_batches(bank, header, [rows[1:-1] for rows in files], reserved),
                                warnings=tuple(warnings))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
    except _InvalidRecordWidth as error:
        return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
