"""Complementos D/E/F do holerite SISPAG Itaú."""

from datetime import date, datetime
from itertools import groupby

from ._cnab240 import _InvalidField, _MAX_DETAIL_RECORDS, _cents, _date_field, _record, _text
from .models import ItauPayrollStatement, ItauPayrollStatementItem


_PAYROLL_PURPOSES = frozenset(("01", "02", "03", "04", "05", "07", "08", "09", "10"))
_KINDS = {"credit": "1", "debit": "2", "accumulated": "3"}


def _optional_text(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _small_number(value: int, maximum: int, field: str) -> str:
    if type(value) is not int or not 0 <= value <= maximum:
        raise _InvalidField(field, f"Informe um número inteiro entre 0 e {maximum}.")
    return f"{value:02d}"


def _optional_date(value: date | None, field: str) -> str:
    return "0" * 8 if value is None else _date_field(value, field)


def _money(value, field: str) -> str:
    return f"{_cents(value, field, allow_zero=True):015d}"


def payroll_statement_records(statement: ItauPayrollStatement, index: int) -> tuple[str, ...]:
    """Serializa D, rubricas E e mensagem F sem fazer conciliação financeira."""
    if not isinstance(statement, ItauPayrollStatement):
        raise _InvalidField("statement", "Informe dados válidos do holerite Itaú.")
    if not isinstance(statement.purpose, str) or statement.purpose not in _PAYROLL_PURPOSES:
        raise _InvalidField("purpose", "Informe uma finalidade de holerite válida: 01 a 05 ou 07 a 10.")
    period = statement.competence
    if (not isinstance(period, str) or len(period) != 6 or not period.isascii() or not period.isdigit()
            or not 1 <= int(period[:2]) <= 12 or int(period[2:]) == 0):
        raise _InvalidField("competence", "Informe a competência no formato MMAAAA.")
    start, end = statement.vacation_start, statement.vacation_end
    if (start is None) != (end is None):
        raise _InvalidField("vacation_start", "Informe as duas datas de férias ou omita ambas.")
    if start is not None:
        if not isinstance(start, date) or isinstance(start, datetime) or not isinstance(end, date) or isinstance(end, datetime):
            raise _InvalidField("vacation_start", "Informe datas de férias válidas.")
        if start > end:
            raise _InvalidField("vacation_end", "O fim das férias deve ser igual ou posterior ao início.")
    items = statement.items
    if not isinstance(items, tuple) or not items or not all(isinstance(item, ItauPayrollStatementItem) for item in items):
        raise _InvalidField("items", "Informe uma tupla não vazia de rubricas do holerite.")
    if len(items) > _MAX_DETAIL_RECORDS * 4:
        raise _InvalidField("items", "O número de rubricas excede o limite do lote.")
    for item in items:
        if not isinstance(item.kind, str) or item.kind not in _KINDS:
            raise _InvalidField("kind", "Informe credit, debit ou accumulated para a rubrica.")
    if not any(item.kind in ("credit", "debit") for item in items):
        raise _InvalidField("items", "Informe ao menos uma rubrica de crédito ou débito.")
    if not isinstance(statement.messages, tuple) or len(statement.messages) > 3:
        raise _InvalidField("messages", "Informe até três mensagens do holerite.")

    prefix = "34100013" + f"{index:05d}"
    d = _record(
        prefix, "D", " " * 3, period,
        _optional_text(statement.cost_center, 15, "cost_center"),
        _optional_text(statement.employee_code, 15, "employee_code"),
        _optional_text(statement.job_title, 30, "job_title"),
        _optional_date(start, "vacation_start"), _optional_date(end, "vacation_end"),
        _small_number(statement.income_tax_dependents, 99, "income_tax_dependents"),
        _small_number(statement.family_allowance_dependents, 99, "family_allowance_dependents"),
        _small_number(statement.weekly_hours, 99, "weekly_hours"),
        _money(statement.contribution_salary, "contribution_salary"), _money(statement.fgts, "fgts"),
        _money(statement.total_credits, "total_credits"), _money(statement.total_debits, "total_debits"),
        _money(statement.net_amount, "net_amount"), _money(statement.base_salary, "base_salary"),
        _money(statement.income_tax_base, "income_tax_base"), _money(statement.fgts_base, "fgts_base"),
        _small_number(statement.availability_days, 10, "availability_days"), " " * 13,
    )
    records = [d]
    for kind, group in groupby(items, key=lambda item: item.kind):
        grouped = tuple(group)
        for offset in range(0, len(grouped), 4):
            fields = []
            for item in grouped[offset:offset + 4]:
                fields.append(_text(item.description, 30, "description") + " " * 5 + _money(item.amount, "item.amount"))
            fields.extend([" " * 35 + "0" * 15] * (4 - len(fields)))
            records.append(_record(prefix, "E", " " * 3, _KINDS[kind], *fields, " " * 22))
    if statement.messages:
        messages = tuple(_text(message, 48, "messages") for message in statement.messages)
        records.append(_record(prefix, "F", " " * 3, *messages, " " * (48 * (3 - len(messages)) + 79)))
    return tuple(records)
