from dataclasses import replace
from decimal import Decimal

import pytest

from pagfor import BankAccount, Cnab240Retention
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_segment_c import _segment_c


def retention() -> Cnab240Retention:
    return Cnab240Retention(
        income_tax=Decimal("1.23"),
        service_tax=Decimal("4.56"),
        financial_operations_tax=Decimal("7.89"),
        other_deductions=Decimal("10.11"),
        other_additions=Decimal("12.13"),
        substitute_account=BankAccount("237", "123", "X", "456", "Y", "Z"),
        social_security=Decimal("14.15"),
        payment_account="PAGAMENTO-42",
    )


def test_segment_c_writes_the_generic_cnab240_retention_layout():
    """Catches field drift in the generic C record, including the account offsets."""
    result = _segment_c("237", 1, 3, retention())

    assert result == (
        "2370001300003C" + " " * 3
        + "000000000000123"
        + "000000000000456"
        + "000000000000789"
        + "000000000001011"
        + "000000000001213"
        + "00123X000000000456YZ"
        + "000000000001415"
        + "PAGAMENTO-42".ljust(20)
        + " " * 93
    )


def test_segment_c_defaults_the_substitute_account_like_the_acbr_record():
    """Catches accidentally blank numeric fields when no replacement account exists."""
    result = _segment_c("237", 1, 3, Cnab240Retention())

    assert result[92:112] == "00000 " + "0" * 12 + "  "
    assert result[17:92] == "0" * 75
    assert result[112:147] == "0" * 15 + " " * 20


@pytest.mark.parametrize(("changes", "field"), [
    ({"income_tax": Decimal("0.001")}, "retention.income_tax"),
    ({"substitute_account": "sem conta"}, "retention.substitute_account"),
    ({"payment_account": "conta-á"}, "retention.payment_account"),
])
def test_segment_c_rejects_values_that_cannot_be_serialized(changes, field):
    """Catches accepting fractional cents, invalid account data, or non-ASCII output."""
    with pytest.raises(_InvalidField) as error:
        _segment_c("237", 1, 3, replace(retention(), **changes))

    assert error.value.field == field


def test_segment_c_rejects_an_invalid_retention_object():
    """Catches callers bypassing the public retention value object."""
    with pytest.raises(_InvalidField) as error:
        _segment_c("237", 1, 3, object())

    assert error.value.field == "retention"
