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
        "Serviços do Ceará", "01234567000189",
        pagfor.BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    return pagfor.PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), ())


@pytest.fixture
def order_payment():
    return pagfor.BradescoOrderPayment(
        beneficiary=pagfor.IdentifiedParty("José da Silva", CPF),
        destination_account=pagfor.BankAccount("237", "1234", "5", "45678", "9", "2"),
        clearing_house_code="000",
        payment_date=DAY,
        amount=D("25.13"),
        reference="OP-BRAD-01",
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
        beneficiary_document="DOC-FAV-01",
        notice=5,
    )


def generate(remittance):
    return pagfor.BradescoPagForGenerator().generate(remittance)


def test_bradesco_order_payment_writes_its_own_c2010045_a_b_and_withdrawal_message(remittance, order_payment):
    result = generate(replace(remittance, payments=(order_payment,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[163:171] == "08901600"
    assert batch[:17] == "23700011C2010045 "
    assert a[:23] == "2370001300001A000000237"
    assert a[23:43] == "01234500000004567892"
    assert a[43:134] == (
        "JOSE DA SILVA".ljust(30) + "OP-BRAD-01".ljust(20) + "15122026BRL"
        + "0" * 15 + "000000000002513"
    )
    assert a[134:177] == " " * 20 + "0" * 23
    assert a[177:217] == "RETIRE COM DOCUMENTO".ljust(40)
    assert a[217:230] == " " * 12 + "5"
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
    assert b[210:] == "DOC-FAV-01".ljust(15) + "5" + "000000" + " " * 8
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_bradesco_order_payment_keeps_physical_sequence_and_totals(remittance, order_payment):
    second = replace(
        order_payment,
        destination_account=pagfor.BankAccount("237", "0", " ", "0", " "),
        amount=D("0.01"), reference="OP-BRAD-02", receipt_message="", address=None, due_date=None,
        document_amount=D("0"), abatement=D("0"), discount=D("0"), interest=D("0"), penalty=D("0"),
        beneficiary_document="", notice=0,
    )

    result = generate(replace(remittance, payments=(order_payment, second)))

    assert result.errors == ()
    _, batch, a1, b1, a2, b2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2010045 "
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert a2[:23] == "2370001300003A000000237"
    assert a2[23:43] == "00000 " + "0" * 12 + "  "
    assert a2[177:217] == " " * 40
    assert b2[32:127] == " " * 30 + "00000" + " " * 50 + "0" * 8 + "  "
    assert b2[127:210] == "0" * 83
    assert subtotal[17:41] == "000006000000000000002514"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize(("changes", "field"), [
    ({"beneficiary": pagfor.IdentifiedParty("", CPF)}, "beneficiary.name"),
    ({"beneficiary": pagfor.IdentifiedParty("José", "0" * 11)}, "tax_id"),
    ({"destination_account": object()}, "destination_account"),
    ({"destination_account": pagfor.BankAccount("23", "1234", "5", "45678", "9")}, "bank_code"),
    ({"clearing_house_code": "00"}, "clearing_house_code"),
    ({"address": object()}, "address"),
    ({"receipt_message": "X" * 41}, "receipt_message"),
    ({"document_amount": D("1.001")}, "document_amount"),
    ({"beneficiary_document": "X" * 16}, "beneficiary_document"),
    ({"notice": 1}, "notice"),
])
def test_bradesco_order_payment_rejects_invalid_second_entry_atomically(remittance, order_payment, changes, field):
    invalid = replace(order_payment, reference="OP-BRAD-INVALID", **changes)

    result = generate(replace(remittance, payments=(order_payment, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "OP-BRAD-INVALID")]


def test_bradesco_order_payment_requires_an_exclusive_batch(remittance, order_payment):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("João", CPF, pagfor.BankAccount("237", "123", "4", "4567", "8")),
        DAY, D("1"), "CONTA-01", "000",
    )

    for payments, reference in (
        ((order_payment, account), account.reference),
        ((account, order_payment), order_payment.reference),
    ):
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


@pytest.mark.parametrize(("dda", "field"), [(True, "payments"), (1, "dda")])
def test_bradesco_order_payment_rejects_dda_flags_instead_of_ignoring_them(remittance, order_payment, dda, field):
    result = pagfor.BradescoPagForGenerator().generate(
        replace(remittance, payments=(order_payment,)), dda=dda,
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, None)]


def test_bradesco_order_payment_composes_as_a_non_pix_multilot(remittance, order_payment):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("João", CPF, pagfor.BankAccount("237", "123", "4", "4567", "8")),
        DAY, D("1"), "CONTA-01", "000",
    )
    generator = pagfor.BradescoPagForGenerator()

    result = generator.generate_batches((
        replace(remittance, payments=(order_payment,)),
        replace(remittance, payments=(account,)),
    ))
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[1][11:13] == "10" and rows[5][11:13] == "01"
    assert [row[3:7] for row in rows[1:5]] == ["0001"] * 4
    assert [row[3:7] for row in rows[5:9]] == ["0002"] * 4
    assert rows[-1][17:29] == "000002000010"


def test_plain_bradesco_account_does_not_gain_order_payment_semantics(remittance):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("João", CPF, pagfor.BankAccount("237", "123", "4", "4567", "8")),
        DAY, D("1"), "CONTA-OP", "000", transfer_method="OP",
    )

    result = generate(replace(remittance, payments=(account,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("transfer_method", "CONTA-OP")]
