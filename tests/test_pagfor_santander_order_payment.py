from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pagfor
import pytest


CPF = "52998224725"
DAY = date(2026, 12, 15)


@pytest.fixture
def remittance():
    company = pagfor.Company(
        "Comércio CE", "01234567000189",
        pagfor.BankAccount("033", "1234", "5", "318", "9"),
        "00331234000000003984",
    )
    return pagfor.PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), ())


@pytest.fixture
def order_payment():
    return pagfor.SantanderOrderPayment(
        beneficiary=pagfor.IdentifiedParty("Maria Souza", CPF),
        withdrawal_branch="00000",
        payment_date=DAY,
        amount=D("25.13"),
        reference="OP-SANT-01",
        receipt_message="RETIRE COM DOCUMENTO",
        address=pagfor.PostalAddress(
            "Rua São José", "42", "Fortaleza", "60000000", "CE",
            complement="Sala 7", neighborhood="Centro",
        ),
        due_date=date(2026, 12, 20),
        document_amount=D("30.00"),
        abatement=D("1.20"),
        discount=D("0.34"),
        interest=D("0.56"),
        penalty=D("0.78"),
    )


def generate(remittance):
    return pagfor.SantanderPagForGenerator().generate(remittance)


def test_santander_order_payment_writes_its_own_c2010031_a_b_and_receipt(remittance, order_payment):
    result = generate(replace(remittance, payments=(order_payment,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == "03300011C2010031 "
    assert a[:23] == "0330001300001A000000033"
    assert a[23:43] == "00000 " + "0" * 12 + "  "
    assert a[43:134] == (
        "MARIA SOUZA".ljust(30) + "OP-SANT-01".ljust(20) + "15122026BRL"
        + "0" * 15 + "000000000002513"
    )
    assert a[177:217] == "RETIRE COM DOCUMENTO".ljust(40)
    assert a[217:230] == " " * 12 + "0"
    assert a[230:] == " " * 10
    assert b[8:32] == "00002B   1" + CPF.zfill(14)
    assert b[32:127] == (
        "RUA SAO JOSE".ljust(30) + "00042" + "SALA 7".ljust(15) + "CENTRO".ljust(15)
        + "FORTALEZA".ljust(20) + "60000000CE"
    )
    assert b[127:210] == (
        "20122026" + "000000000003000" + "000000000000120" + "000000000000034"
        + "000000000000056" + "000000000000078"
    )
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_santander_order_payment_keeps_physical_sequence_and_totals(remittance, order_payment):
    second = replace(
        order_payment, withdrawal_branch="01234", amount=D("0.01"), reference="OP-SANT-02", receipt_message="",
    )

    result = generate(replace(remittance, payments=(order_payment, second)))

    assert result.errors == ()
    _, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2010031 "
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert a2[23:43] == "01234 " + "0" * 12 + "  "
    assert a2[177:217] == " " * 40
    assert subtotal[17:41] == "000006000000000000002514"
    assert trailer[17:29] == "000001000008"


def test_santander_order_payment_uses_a_neutral_mandatory_b_when_optional_data_is_omitted(remittance, order_payment):
    payment = replace(
        order_payment, address=None, due_date=None, document_amount=D("0"), abatement=D("0"),
        discount=D("0"), interest=D("0"), penalty=D("0"),
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    b = result.content.decode("ascii").split("\r\n")[3]
    assert b[17:32] == "1" + CPF.zfill(14)
    assert b[32:127] == " " * 30 + "00000" + " " * 50 + "0" * 8 + "  "
    assert b[127:210] == "0" * 83


@pytest.mark.parametrize(("changes", "field"), [
    ({"beneficiary": pagfor.IdentifiedParty("", CPF)}, "beneficiary.name"),
    ({"beneficiary": pagfor.IdentifiedParty("Maria", "0" * 11)}, "tax_id"),
    ({"withdrawal_branch": "1234"}, "withdrawal_branch"),
    ({"withdrawal_branch": "0000A"}, "withdrawal_branch"),
    ({"address": object()}, "address"),
    ({"address": pagfor.PostalAddress("Rua Um", "42A", "Fortaleza", "60000000", "CE")}, "address.number"),
    ({"receipt_message": "X" * 41}, "receipt_message"),
    ({"document_amount": D("1.001")}, "document_amount"),
])
def test_santander_order_payment_rejects_invalid_second_entry_atomically(remittance, order_payment, changes, field):
    invalid = replace(order_payment, reference="OP-SANT-INVALID", **changes)

    result = generate(replace(remittance, payments=(order_payment, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "OP-SANT-INVALID")]


def test_santander_order_payment_requires_an_exclusive_batch(remittance, order_payment):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("João", CPF, pagfor.BankAccount("033", "123", "4", "4567", "8")),
        DAY, D("1"), "CONTA-01", "000",
    )

    for payments, reference in (
        ((order_payment, account), account.reference),
        ((account, order_payment), order_payment.reference),
    ):
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_plain_santander_account_does_not_gain_order_payment_semantics(remittance):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("João", CPF, pagfor.BankAccount("033", "123", "4", "4567", "8")),
        DAY, D("1"), "CONTA-OP", "000", transfer_method="OP",
    )

    result = generate(replace(remittance, payments=(account,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("transfer_method", "CONTA-OP")]


@pytest.mark.parametrize(("action", "movement"), [("block", "510"), ("unblock", "511"), ("cancel", "999")])
def test_santander_order_payment_maintenance_preserves_original_data(remittance, order_payment, action, movement):
    instruction = pagfor.SantanderScheduleInstruction(order_payment, "BANK-OP-42", action)
    original = generate(replace(remittance, payments=(order_payment,)))
    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    before = original.content.decode("ascii").splitlines()
    after = result.content.decode("ascii").splitlines()
    assert after[1] == before[1]
    assert after[2][14:17] == movement
    assert after[2][134:154] == "BANK-OP-42".ljust(20)
    assert after[2][:14] == before[2][:14]
    assert after[2][17:134] == before[2][17:134]
    assert after[2][154:] == before[2][154:]
    assert after[3:] == before[3:]


def test_santander_order_payment_maintenance_rejects_duplicate_or_missing_numbers(remittance, order_payment):
    generator = pagfor.SantanderPagForGenerator()
    first = pagfor.SantanderScheduleInstruction(order_payment, "BANK-OP-42", "block")
    duplicate = pagfor.SantanderScheduleInstruction(replace(order_payment, reference="OP-02"), "BANK-OP-42", "block")
    missing = pagfor.SantanderScheduleInstruction(order_payment, "", "block")

    for instructions in ((first, duplicate), (missing,)):
        result = generator.generate(replace(remittance, payments=instructions))
        assert result.content is None
        assert result.errors


def test_santander_order_payment_does_not_mix_maintenance_and_inclusion(remittance, order_payment):
    instruction = pagfor.SantanderScheduleInstruction(order_payment, "BANK-OP-42", "block")
    for entries in ((order_payment, instruction), (instruction, order_payment)):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert result.errors[0].field == "payments"
