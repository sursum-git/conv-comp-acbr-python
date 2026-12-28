from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest


@pytest.fixture
def remittance():
    company = pagfor.Company("Comercio", "01234567000189", pagfor.BankAccount("033", "1234", "5", "318", "9"),
                             "00331234000000003984")
    oct = pagfor.SantanderOctPayment("123", "Remetente", "Pagamento", Decimal("25.13"), date(2027, 1, 15),
                                     "OCT-01", "7654321")
    return pagfor.PaymentRemittance(company, 12, datetime(2027, 1, 10, 9, 3, 2), (oct,))


def test_oct_remessa_and_structural_return(remittance):
    result = pagfor.SantanderPagForGenerator().generate(remittance)
    assert not result.errors
    header, lot, detail, subtotal, trailer = result.content.decode().splitlines()
    assert all(len(row) == 240 for row in (header, lot, detail, subtotal, trailer))
    assert lot[:17] == "03300011C2035030 "
    assert lot[57] == " "
    assert detail[:32] == "0330001300001I000000000000000123"
    assert detail[32:112] == "REMETENTE".ljust(40) + "PAGAMENTO".ljust(40)
    assert detail[112:135] == "00000000000251315012027"
    assert detail[135:184] == "OCT-01".ljust(20) + " " * 20 + "007654321"
    assert subtotal[17:41] == "000003000000000000002513"
    assert trailer[17:29] == "000001000005"
    ret = (header[:142] + "2" + header[143:], lot, detail, subtotal, trailer)
    content = ("\r\n".join(ret) + "\r\n").encode("ascii")
    parsed = pagfor.parse_santander_oct_return(content, production=True)
    payment, = parsed.batches[0].payments
    assert payment.payment_amount == Decimal("25.13")
    assert payment.collection_agreement == "007654321"
    assert not payment.is_settled
    mixed = pagfor.parse_santander_return(content, production=True)
    assert not mixed.batches[0].payments[0].is_settled


def test_oct_mixed_lots_and_validation(remittance):
    payment = remittance.payments[0]
    second = replace(remittance, payments=(replace(payment, oct_code="99", reference="OCT-02"),))
    result = pagfor.SantanderPagForGenerator().generate_batches((remittance, second))
    assert not result.errors
    rows = result.content.decode().splitlines()
    assert rows[1][3:7] == "0001" and rows[4][3:7] == "0002"
    invalid = replace(remittance, payments=(replace(payment, collection_agreement="0"),))
    assert pagfor.SantanderPagForGenerator().generate(invalid).errors
    assert pagfor.SantanderPagForGenerator().generate_batches((remittance, invalid)).content is None


def test_oct_return_preserves_optional_authentication(remittance):
    content = pagfor.SantanderPagForGenerator().generate(remittance).content.decode().splitlines()
    content[0] = content[0][:142] + "2" + content[0][143:]
    z = "0330001300002Z" + "AUTENTICACAO".ljust(64) + "PROTOCOLO".ljust(25) + " " * 137
    content.insert(3, z)
    content[4] = content[4][:17] + "000004" + content[4][23:]
    content[5] = content[5][:23] + "000006" + content[5][29:]
    parsed = pagfor.parse_santander_oct_return(("\r\n".join(content) + "\r\n").encode(), production=True)
    payment, = parsed.batches[0].payments
    assert payment.authentication.code == "AUTENTICACAO"
    assert payment.authentication.protocol == "PROTOCOLO"
    assert not payment.is_settled


def test_oct_optional_code_is_zero_filled(remittance):
    payment = replace(remittance.payments[0], oct_code="")
    result = pagfor.SantanderPagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[2][17:32] == "0" * 15
