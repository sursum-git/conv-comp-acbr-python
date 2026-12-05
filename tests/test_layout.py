from datetime import date

import pytest

from efd_fiscal.diagnostics import Diagnostic, GenerationResult
from efd_fiscal.layout import UnsupportedPeriodError, select_layout


def test_select_layout_accepts_2027_and_rejects_2026():
    assert select_layout(date(2027, 1, 31)).code == "021"
    with pytest.raises(UnsupportedPeriodError):
        select_layout(date(2026, 12, 31))


def test_select_layout_accepts_first_supported_day():
    assert select_layout(date(2027, 1, 1)).code == "021"


def test_generation_result_with_errors_cannot_expose_content():
    error = Diagnostic(
        code="MISSING_ASSESSMENT",
        message="Apuração ausente.",
        field="assessment",
    )

    result = GenerationResult(errors=(error,))

    assert result.content is None
    assert result.errors == (error,)
    with pytest.raises(ValueError):
        GenerationResult(content=b"|0000|", errors=(error,))
