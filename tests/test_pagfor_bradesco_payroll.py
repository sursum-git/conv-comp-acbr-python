from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BradescoRetentionPayment, BradescoScheduleInstruction, Company, IdentifiedParty,
    PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company(
        "Serviços do Ceará", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    employee = AccountPayment(
        Beneficiary("João", "52998224725", BankAccount("237", "12", "3", "456", "X")),
        date(2026, 12, 15), Decimal("25.13"), "FOLHA-01", "000",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (employee,))


def generate_payroll(remittance):
    return pagfor.BradescoPagForGenerator().generate_payroll(remittance)


def test_bradesco_payroll_writes_089_c30_a_b_and_acbr_conventional_b_tail(remittance):
    """Catches supplier C/20 bytes, missing B, or Pix data leaking into salary B."""
    result = generate_payroll(remittance)

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[163:171] == "08901600"
    assert batch[:17] == "23700011C3001045 "
    assert batch[17:102] == header[17:102]
    assert batch[222:224] == "01"
    assert a[:43] == "2370001300001A000000237000123000000000456X "
    assert a[43:134] == "JOAO".ljust(30) + "FOLHA-01".ljust(20) + "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 40 + "  " + " " * 5 + " " * 5 + "0" + " " * 10
    assert b[:32] == "2370001300002B   100052998224725"
    assert b[32:127] == " " * 30 + "00000" + " " * 50 + "0" * 8 + " " * 2
    assert b[127:232] == "0" * 8 + "0" * 75 + " " * 15 + "0" + "0" * 6
    assert b[232:] == " " * 8
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_bradesco_payroll_counts_a_b_pairs_and_total(remittance):
    first, = remittance.payments
    second = replace(first, amount=Decimal("0.01"), reference="FOLHA-02")

    result = generate_payroll(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and (header, batch)
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert subtotal[17:41] == "000006000000000000002514"
    assert trailer[17:29] == "000001000008"


def test_bradesco_payroll_isolated_from_existing_supplier_route(remittance):
    """Catches redirecting the established supplier API into the salary service."""
    generator = pagfor.BradescoPagForGenerator()

    supplier_before = generator.generate(remittance)
    payroll = generator.generate_payroll(remittance)
    supplier_after = generator.generate(remittance)

    assert supplier_before.errors == payroll.errors == supplier_after.errors == ()
    assert supplier_before.content == supplier_after.content
    assert supplier_before.content.decode("ascii").splitlines()[1][:17] == "23700011C2001045 "
    assert payroll.content.decode("ascii").splitlines()[1][:17] == "23700011C3001045 "


@pytest.mark.parametrize(("kind", "field"), [
    ("employee_cnpj", "tax_id"), ("employee_invalid_cpf", "tax_id"), ("external", "bank_code"),
    ("zero_branch", "branch_number"), ("zero_account", "account_number"), ("savings", "account_type"),
    ("payment_account", "account_type"), ("raw_payment_account", "payment_account_number"),
    ("chamber", "clearing_house_code"), ("ted", "transfer_method"), ("doc", "transfer_method"),
    ("purpose", "transfer_code"), ("ispb", "ispb"), ("bb_b", "bb_conventional_b"),
])
def test_bradesco_payroll_rejects_routes_outside_salary_profile_atomically(remittance, kind, field):
    valid, = remittance.payments
    invalid = replace(valid, reference="FOLHA-INVALIDA")
    account = invalid.beneficiary.bank_account
    if kind == "employee_cnpj":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, tax_id="12345678000195"))
    elif kind == "employee_invalid_cpf":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, tax_id="52998224724"))
    elif kind == "external":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, bank_code="001")))
    elif kind == "zero_branch":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, branch_number="0")))
    elif kind == "zero_account":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, account_number="0")))
    elif kind == "savings":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, account_type="03")))
    elif kind == "payment_account":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, account_type="02")))
    elif kind == "raw_payment_account":
        invalid = replace(
            invalid,
            beneficiary=replace(invalid.beneficiary, bank_account=replace(account, payment_account_number="0" * 20)),
        )
    elif kind == "chamber":
        invalid = replace(invalid, clearing_house_code="018")
    elif kind == "ted":
        invalid = replace(invalid, transfer_method="TED", clearing_house_code="018", transfer_code="00010")
    elif kind == "doc":
        invalid = replace(invalid, transfer_method="DOC", clearing_house_code="700", transfer_code="07")
    elif kind == "purpose":
        invalid = replace(invalid, transfer_code="00010")
    elif kind == "ispb":
        invalid = replace(invalid, ispb="12345678")
    else:
        invalid = replace(invalid, bb_conventional_b=True)

    result = generate_payroll(replace(remittance, payments=(valid, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


def test_bradesco_payroll_rejects_non_account_entries_without_partial_content(remittance):
    employee, = remittance.payments
    invalid_beneficiary = replace(employee, beneficiary=IdentifiedParty("Empregado", "52998224725"))
    pix = PixTransferPayment(employee.beneficiary, employee.payment_date, employee.amount, "FOLHA-PIX", "chave@example.com")
    retention = BradescoRetentionPayment(employee, ())

    for entries, field, reference in (
        ((invalid_beneficiary,), "beneficiary", employee.reference),
        ((employee, pix), "payments", pix.reference),
        ((retention,), "payments", None),
    ):
        result = generate_payroll(replace(remittance, payments=entries))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


@pytest.mark.parametrize(("changes", "field"), [
    ({"test_mode": True}, "test_mode"), ({"sequence": 0}, "sequence"),
    ({"generated_at": date(2026, 12, 10)}, "generated_at"), ({"payments": ()}, "payments"),
])
def test_bradesco_payroll_rejects_invalid_remittance_context(remittance, changes, field):
    result = generate_payroll(replace(remittance, **changes))

    assert result.content is None
    assert [error.field for error in result.errors] == [field]


def test_bradesco_payroll_rejects_more_than_49999_employees(remittance):
    employee, = remittance.payments

    result = generate_payroll(replace(remittance, payments=(employee,) * 50_000))

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


@pytest.mark.parametrize(("action", "movement", "new_date"), [
    ("cancel", "999", None), ("block", "510", None), ("unblock", "511", None),
    ("reschedule", "519", date(2026, 12, 18)),
])
def test_payroll_maintenance_emits_only_a_with_original_value(remittance, action, movement, new_date):
    employee, = remittance.payments
    instruction = BradescoScheduleInstruction(employee, "BANCO-01", action, new_date)
    generator = pagfor.BradescoPagForGenerator()
    result = generator.generate_payroll_maintenance(replace(remittance, payments=(instruction,)))
    assert not result.errors
    header, batch, a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[163:166] == "089" and batch[:17] == "23700011C3001045 "
    assert a[8:17] == "00001A" + movement and a[134:154] == "BANCO-01".ljust(20)
    assert a[93:101] == ("18122026" if new_date else "15122026")
    assert a[119:134] == "000000000002513"
    assert subtotal[17:41] == "000003000000000000002513" and trailer[17:29] == "000001000005"


def test_payroll_maintenance_is_explicit_atomic_and_multilot(remittance):
    employee, = remittance.payments
    first = BradescoScheduleInstruction(employee, "BANK-01", "cancel")
    second = BradescoScheduleInstruction(replace(employee, reference="FOLHA-02"), "BANK-02", "block")
    generator = pagfor.BradescoPagForGenerator()
    a = replace(remittance, payments=(first,))
    b = replace(remittance, payments=(second,))
    result = generator.generate_batches((a, b), payroll_maintenance_batches=(1, 2))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[14:17] for row in rows if row[7] == "3"] == ["999", "510"]
    assert rows[-1][17:29] == "000002000008"
    duplicate = replace(b, payments=(replace(second, our_number="BANK-01"),))
    assert generator.generate_batches((a, duplicate), payroll_maintenance_batches=(1, 2)).errors
    assert generator.generate_payroll(a).errors
    assert generator.generate_payroll_maintenance(remittance).errors
    assert generator.generate_batches((a,), payroll_batches=(1,), payroll_maintenance_batches=(1,)).errors
