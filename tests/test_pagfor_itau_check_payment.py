from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_itau_account_return import a, change, file, lot


@pytest.fixture
def remittance():
    company = pagfor.Company(
        "Servicos do Ceara", "01234567000189",
        pagfor.BankAccount("341", "1234", " ", "78901", "5"), "",
    )
    check = pagfor.ItauCheckPayment(
        pagfor.IdentifiedParty("Fornecedor", "52998224725"), "1234",
        date(2026, 12, 15), Decimal("25.13"), "CHEQUE-01",
    )
    return pagfor.PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), (check,))


def test_check_remittance_and_mixed_batches(remittance):
    check = remittance.payments[0]
    second = replace(check, reference="CHEQUE-02", amount=Decimal("0.01"))
    op = pagfor.ItauOrderPayment(check.beneficiary, check.pickup_branch, check.payment_date, check.amount, "OP-01")
    generator = pagfor.ItauPagForGenerator()
    result = generator.generate(replace(remittance, payments=(check, second)))
    assert result.errors == ()
    header, batch, a1, a2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a1, a2, subtotal, trailer))
    assert batch[:17] == "34100011C2002040 "
    assert a1[:43] == "3410001300001A00000034101234 " + "0" * 12 + " 0"
    assert a1[43:134] == ("FORNECEDOR".ljust(30) + "CHEQUE-01".ljust(20)
                           + "15122026REA" + "0" * 15 + "000000000002513")
    assert a1[203:217] == "52998224725".zfill(14)
    assert a2[8:14] == "00002A"
    assert subtotal[17:41] == "000004000000000000002514"
    assert trailer[17:29] == "000001000006"
    mixed = generator.generate_batches((remittance, replace(remittance, payments=(op,))))
    assert mixed.errors == ()
    rows = mixed.content.decode("ascii").splitlines()
    assert [rows[1][11:13], rows[4][11:13]] == ["02", "10"]
    assert "ItauCheckPayment" in pagfor.__all__


@pytest.mark.parametrize(("changes", "field"), [
    ({"pickup_branch": "0000"}, "pickup_branch"),
    ({"pickup_branch": "12A4"}, "pickup_branch"),
    ({"beneficiary": pagfor.IdentifiedParty("", "52998224725")}, "beneficiary.name"),
    ({"amount": Decimal("0")}, "amount"),
])
def test_check_rejects_invalid_payment_atomically(remittance, changes, field):
    invalid = replace(remittance.payments[0], **changes)
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(remittance.payments[0], invalid)))
    assert result.content is None
    assert result.errors[0].field == field


@pytest.mark.parametrize("action", ["cancel", "reschedule", "change_amount"])
def test_check_maintenance_uses_segment_a(remittance, action):
    fields = {"reschedule": {"new_payment_date": date(2026, 12, 20)},
              "change_amount": {"new_payment_amount": Decimal("30")}}
    instruction = pagfor.ItauScheduleInstruction("02", "BancoNumero1", action, **fields.get(action, {}))
    result = pagfor.ItauPagForGenerator().generate(replace(remittance, payments=(instruction,)))
    assert result.errors == ()
    _, batch, detail, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2002040 "
    assert detail[13:17] == {"cancel": "A999", "reschedule": "A519", "change_amount": "A517"}[action]
    assert detail[134:149].strip() == "BancoNumero1"
    assert subtotal[23:59] == "0" * 36


def test_check_return_stays_manual_in_both_readers():
    line = change(a(), 30, "0" * 12)
    content = file(lot(line, form="02"))
    payment = pagfor.parse_itau_account_return(content, production=True).batches[0].payments[0]
    combined = pagfor.parse_itau_return(content, production=True)
    assert payment.destination_account == "01234 " + "0" * 12 + " 0"
    assert not payment.is_settled
    assert combined.batch_types == ("account",)
    assert not combined.batches[0].payments[0].is_settled
