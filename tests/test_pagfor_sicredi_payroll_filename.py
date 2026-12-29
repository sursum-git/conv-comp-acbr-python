from datetime import date, datetime

import pytest

from pagfor import sicredi_payroll_filename


@pytest.mark.parametrize(
    ("day", "sequence", "expected"),
    [
        (date(2026, 1, 2), 0, "00102100.REM"),
        (date(2026, 9, 30), 1, "00130901.REM"),
        (date(2026, 10, 3), 2, "00103O02.REM"),
        (date(2026, 11, 4), 9, "00104N09.REM"),
        (date(2026, 12, 5), 99, "00105D99.REM"),
    ],
)
def test_sicredi_payroll_filename_uses_month_code_and_daily_sequence(day, sequence, expected):
    assert sicredi_payroll_filename("001", day, sequence) == expected


def test_sicredi_payroll_filename_preserves_seven_digit_agreement():
    assert sicredi_payroll_filename("0012345", date(2026, 1, 2), 0) == "001234502100.REM"
    assert sicredi_payroll_filename("Ab9", date(2026, 1, 2), 0) == "Ab902100.REM"


@pytest.mark.parametrize("agreement", ["", "12", "12345678", "12/", "１２３", 123])
def test_sicredi_payroll_filename_rejects_invalid_agreement(agreement):
    with pytest.raises(ValueError, match="convênio"):
        sicredi_payroll_filename(agreement, date(2026, 1, 2), 0)


@pytest.mark.parametrize("sequence", [-1, 100, True, "1"])
def test_sicredi_payroll_filename_rejects_invalid_sequence(sequence):
    with pytest.raises(ValueError, match="sequência"):
        sicredi_payroll_filename("123", date(2026, 1, 2), sequence)


@pytest.mark.parametrize("day", ["2026-01-02", datetime(2026, 1, 2), None])
def test_sicredi_payroll_filename_requires_date(day):
    with pytest.raises(TypeError, match="data"):
        sicredi_payroll_filename("123", day, 0)
