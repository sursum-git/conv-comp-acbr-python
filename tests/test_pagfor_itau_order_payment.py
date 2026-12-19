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
        "Servicos do Ceara", "01234567000189",
        pagfor.BankAccount("341", "1234", " ", "78901", "5"), "",
    )
    return pagfor.PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), ())


@pytest.fixture
def order_payment():
    return pagfor.ItauOrderPayment(
        beneficiary=pagfor.IdentifiedParty("Jose da Silva", CPF),
        withdrawal_branch="1234",
        payment_date=DAY,
        amount=D("25.13"),
        reference="OP-ITAU-01",
    )


def generate(remittance):
    return pagfor.ItauPagForGenerator().generate(remittance)


def test_itau_order_payment_is_public():
    assert "ItauOrderPayment" in pagfor.__all__
    assert hasattr(pagfor, "ItauOrderPayment")


def test_itau_order_payment_writes_exclusive_c2010040_with_a_only(remittance, order_payment):
    result = generate(replace(remittance, payments=(order_payment,)))

    assert result.errors == ()
    header, batch, a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, subtotal, trailer))
    assert header[14:17] == "081"
    assert batch[:17] == "34100011C2010040 "
    assert a[:43] == "3410001300001A00000034101234 " + "0" * 12 + " 0"
    assert a[43:134] == (
        "JOSE DA SILVA".ljust(30) + "OP-ITAU-01".ljust(20) + "15122026REA"
        + "0" * 15 + "000000000002513"
    )
    assert a[134:197] == " " * 20 + "0" * 23 + " " * 20
    assert a[197:230] == "000000" + CPF.zfill(14) + " " * 12 + "0"
    assert a[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000002513"
    assert trailer[17:29] == "000001000005"


def test_itau_order_payment_counts_a_records_and_can_be_multilot(remittance, order_payment):
    second = replace(order_payment, withdrawal_branch="4321", reference="OP-ITAU-02", amount=D("0.01"))
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("Ana", CPF, pagfor.BankAccount("341", "4321", " ", "112233", "7")),
        DAY, D("1.00"), "CONTA-01", "000",
    )
    generator = pagfor.ItauPagForGenerator()

    one_batch = generator.generate(replace(remittance, payments=(order_payment, second)))
    multilot = generator.generate_batches((
        replace(remittance, payments=(order_payment,)), replace(remittance, payments=(account,)),
    ))

    assert one_batch.errors == multilot.errors == ()
    _, _, a1, a2, subtotal, trailer = one_batch.content.decode("ascii").splitlines()
    assert [row[8:14] for row in (a1, a2)] == ["00001A", "00002A"]
    assert a2[23:43] == "04321 " + "0" * 12 + " 0"
    assert subtotal[17:41] == "000004000000000000002514"
    assert trailer[17:29] == "000001000006"
    rows = multilot.content.decode("ascii").splitlines()
    assert [row[11:13] for row in (rows[1], rows[4])] == ["10", "01"]
    assert rows[-1][17:29] == "000002000009"


def test_itau_order_payment_preserves_a_cnpj(remittance, order_payment):
    cnpj = "01234567000189"
    payment = replace(order_payment, beneficiary=pagfor.IdentifiedParty("Fornecedor CNPJ", cnpj))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    a = result.content.decode("ascii").splitlines()[2]
    assert a[203:217] == cnpj


@pytest.mark.parametrize(("changes", "field"), [
    ({"beneficiary": pagfor.IdentifiedParty("", CPF)}, "beneficiary.name"),
    ({"beneficiary": pagfor.IdentifiedParty("Jose", "0" * 10)}, "tax_id"),
    ({"withdrawal_branch": "123"}, "withdrawal_branch"),
    ({"withdrawal_branch": "12A4"}, "withdrawal_branch"),
    ({"withdrawal_branch": "0000"}, "withdrawal_branch"),
    ({"reference": ""}, "reference"),
    ({"payment_date": None}, "payment_date"),
    ({"amount": D("0")}, "amount"),
])
def test_itau_order_payment_rejects_invalid_second_entry_atomically(remittance, order_payment, changes, field):
    invalid = replace(order_payment, **({"reference": "OP-ITAU-INVALID"} | changes))
    result = generate(replace(remittance, payments=(order_payment, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


def test_itau_order_payment_requires_an_exclusive_batch_and_plain_op_stays_invalid(remittance, order_payment):
    account = pagfor.AccountPayment(
        pagfor.Beneficiary("Ana", CPF, pagfor.BankAccount("341", "4321", " ", "112233", "7")),
        DAY, D("1.00"), "CONTA-01", "000",
    )
    plain_op = replace(account, reference="CONTA-OP", transfer_method="OP")

    for payments, reference, field in (
        ((order_payment, account), account.reference, "payments"),
        ((account, order_payment), order_payment.reference, "payments"),
        ((plain_op,), plain_op.reference, "transfer_method"),
    ):
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]
