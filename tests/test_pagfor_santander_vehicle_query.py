"""Consultas Santander de tributos veiculares, serviço 14."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from pagfor import BankAccount, Company, PaymentRemittance
from test_pagfor_santander_tax_return import batch, content, n


@pytest.fixture
def query():
    return pagfor.SantanderVehicleTaxQuery(
        tax_kind="IPVA", taxpayer_tax_id="11222333000181", taxpayer_name="Empresa Exemplo",
        exercise="2026", renavam="123456789", new_renavam="", state="SP", municipality="00001",
        plate="ABC1234", payment_option="1", withdrawal_option="", query_date=date(2026, 12, 15),
        payer_reference="CONSULTA-1",
    )


@pytest.fixture
def remittance():
    company = Company("Empresa Exemplo", "11222333000181", BankAccount("033", "1234", "5", "318", "9"),
                      "00331234000000003984")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (), False)


def generate(remittance, *queries):
    return pagfor.SantanderPagForGenerator().generate_vehicle_tax_query(replace(remittance, payments=queries))


@pytest.mark.parametrize("kind,form,option,withdrawal", [
    ("IPVA", "25", "1", ""), ("DPVAT", "27", "5", ""), ("LICENSING", "26", "5", "2"),
])
def test_vehicle_query_uses_service_14_and_zero_amounts(remittance, query, kind, form, option, withdrawal):
    """Detecta consulta confundida com pagamento ou campos N deslocados."""
    query = replace(query, tax_kind=kind, payment_option=option, withdrawal_option=withdrawal)
    result = generate(remittance, query)
    assert result.errors == ()
    header, lot, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, lot, detail, subtotal, trailer))
    assert header[:8] == "03300000" and header[163:166] == "060"
    assert lot[:17] == f"03300011C14{form}010 "
    assert detail[:17] == "0330001300001N000"
    assert detail[17:37] == "CONSULTA-1".ljust(20) and detail[37:57] == " " * 20
    assert detail[57:87] == "EMPRESA EXEMPLO".ljust(30)
    assert detail[87:110] == "15122026" + "0" * 15
    assert detail[110:134] == "0" * 6 + "02" + "11222333000181" + form
    assert detail[134:162] == "2026123456789SP00001ABC1234" + option
    if form == "26":
        assert detail[162:175] == withdrawal + "0" * 12
    else:
        assert detail[162:174] == "0" * 12
    assert subtotal[17:41] == "000003" + "0" * 18
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("old,new", [("123456789", ""), ("", "12345678901"), ("", "012345678901")])
def test_vehicle_query_accepts_old_and_new_renavam(remittance, query, old, new):
    result = generate(remittance, replace(query, renavam=old, new_renavam=new))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[138:147] == (old or "0" * 9)
    assert detail[162:174] == (new.zfill(12) if new else "0" * 12)


@pytest.mark.parametrize("kind,state,option,withdrawal", [
    ("IPVA", "SP", "1", ""), ("IPVA", "PR", "8", ""), ("IPVA", "MG", "5", ""),
    ("DPVAT", "SP", "5", ""), ("DPVAT", "MG", "5", ""),
    ("DPVAT", "PR", "3", ""), ("DPVAT", "PR", "4", ""),
    ("LICENSING", "SP", "5", "1"), ("LICENSING", "SP", "5", "2"),
    ("LICENSING", "MG", "5", "0"), ("LICENSING", "PR", "1", "0"),
    ("LICENSING", "PR", "2", "0"),
])
def test_vehicle_query_accepts_manual_options(remittance, query, kind, state, option, withdrawal):
    result = generate(remittance, replace(query, tax_kind=kind, state=state,
                                          payment_option=option, withdrawal_option=withdrawal))
    assert result.errors == ()


@pytest.mark.parametrize("changes,field", [
    ({"tax_kind": "OTHER"}, "tax_kind"), ({"state": "RJ"}, "state"),
    ({"renavam": "", "new_renavam": ""}, "renavam"), ({"renavam": "12A"}, "renavam"),
    ({"plate": "ABC12D4"}, "plate"), ({"taxpayer_tax_id": "11222333000182"}, "taxpayer_tax_id"),
    ({"query_date": None}, "query_date"),
    ({"tax_kind": "DPVAT", "state": "PR", "payment_option": "5"}, "payment_option"),
    ({"tax_kind": "LICENSING", "state": "PR", "payment_option": "5", "withdrawal_option": "0"}, "payment_option"),
    ({"tax_kind": "LICENSING", "state": "SP", "payment_option": "5", "withdrawal_option": "0"}, "withdrawal_option"),
])
def test_vehicle_query_rejects_invalid_second_query_atomically(remittance, query, changes, field):
    invalid = replace(query, payer_reference="CONSULTA-2", **changes)
    result = generate(remittance, query, invalid)
    assert result.content is None
    assert result.errors and result.errors[0].field == field
    assert result.errors[0].reference == "CONSULTA-2"


def test_vehicle_query_rejects_mixed_modalities_and_payments(remittance, query):
    other = replace(query, tax_kind="DPVAT", payment_option="5")
    payment = pagfor.AccountPayment(
        pagfor.Beneficiary("Joao", "52998224725", BankAccount("033", "123", "4", "4567", "8")),
        date(2026, 12, 15), Decimal("10"), "PAY-1", "000",
    )
    for second in (other, payment):
        result = generate(remittance, query, second)
        assert result.content is None and result.errors[0].field == "payments"


def test_vehicle_query_multiple_details_use_physical_sequences_and_zero_total(remittance, query):
    second = replace(query, renavam="123456780", payer_reference="CONSULTA-2")
    result = generate(remittance, query, second)
    assert result.errors == ()
    _, _, first, second_line, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert (first[8:14], second_line[8:14]) == ("00001N", "00002N")
    assert subtotal[17:41] == "000004" + "0" * 18 and trailer[17:29] == "000001000006"


def test_vehicle_query_rejects_more_than_99999_details_before_serialization(remittance, query):
    result = pagfor.SantanderPagForGenerator().generate_vehicle_tax_query(
        replace(remittance, payments=(query,) * 100000),
    )
    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize("form", ["25", "26", "27"])
@pytest.mark.parametrize("amount", [0, 12345])
def test_vehicle_query_return_remains_for_manual_review(form, amount):
    """Retorno de consulta não pode ser tratado como pagamento liquidado."""
    returned = n((96, f"{amount:015d}"), form=form)
    result = pagfor.parse_santander_tax_return(
        content(batch(returned, form=form, service="14", total=amount)), production=True,
    )
    item = result.batches[0].payments[0]
    assert result.batches[0].service == "14" and item.tax_type == form and item.is_settled is False
    assert item.payment_amount == Decimal(amount) / 100
    assert item.occurrences == ("00",)
