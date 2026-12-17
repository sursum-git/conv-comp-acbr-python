"""Serialização reutilizável do segmento C genérico de fornecedores CNAB 240."""

from ._cnab240 import _InvalidField, _account, _cents, _digits, _record
from .models import BankAccount, Cnab240Retention


def _optional_identifier(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or len(value) > width or not value.isascii() or not value.isprintable():
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return value.ljust(width)


def _substitute_account(value: BankAccount | None) -> str:
    if value is None:
        return "00000 " + "0" * 12 + "  "
    if not isinstance(value, BankAccount):
        raise _InvalidField("retention.substitute_account", "Informe uma conta substituta válida.")
    try:
        return _account(value, value.branch_account_digit)
    except _InvalidField as error:
        error.field = f"retention.substitute_account.{error.field}"
        raise


def _segment_c(bank_code: str, batch_number: int, sequence: int, retention: Cnab240Retention,
               *, allow_payment_account: bool = True) -> str:
    """Monta um C genérico com valores de duas casas e campos opcionais do ACBr."""
    if not isinstance(retention, Cnab240Retention):
        raise _InvalidField("retention", "Informe uma retenção CNAB 240 válida.")
    if type(batch_number) is not int or not 1 <= batch_number <= 9999:
        raise _InvalidField("batch_number", "Informe um lote de 1 a 9999.")
    if type(sequence) is not int or not 1 <= sequence <= 99999:
        raise _InvalidField("sequence", "Informe um sequencial de detalhe de 1 a 99999.")
    amounts = (
        _cents(retention.income_tax, "retention.income_tax", allow_zero=True, integer_digits=13),
        _cents(retention.service_tax, "retention.service_tax", allow_zero=True, integer_digits=13),
        _cents(retention.financial_operations_tax, "retention.financial_operations_tax", allow_zero=True,
               integer_digits=13),
        _cents(retention.other_deductions, "retention.other_deductions", allow_zero=True, integer_digits=13),
        _cents(retention.other_additions, "retention.other_additions", allow_zero=True, integer_digits=13),
    )
    social_security = _cents(retention.social_security, "retention.social_security", allow_zero=True,
                             integer_digits=13)
    if type(allow_payment_account) is not bool:
        raise _InvalidField("allow_payment_account", "Informe uma opção booleana para a conta de pagamento.")
    if not allow_payment_account and retention.payment_account != "":
        raise _InvalidField("retention.payment_account", "O segmento C do Banco do Brasil não aceita conta creditada.")
    payment_account = (
        _optional_identifier(retention.payment_account, 20, "retention.payment_account")
        if allow_payment_account else " " * 20
    )
    return _record(
        _digits(bank_code, 3, "bank_code", exact=True), f"{batch_number:04d}", "3", f"{sequence:05d}", "C",
        " " * 3, *(f"{amount:015d}" for amount in amounts), _substitute_account(retention.substitute_account),
        f"{social_security:015d}", payment_account,
        " " * 93,
    )
