from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

from pagfor import (AcbrSupplierSegmentCPayment, AccountPayment, BankAccount, Beneficiary,
                    CecredPagForGenerator, CecredSupplierSegmentB, CecredSupplierSegmentBPayment,
                    Cnab240Retention, Company, PaymentRemittance, parse_cecred_account_return)


def _remittance(payment):
    origin = BankAccount("085", "1234", "0", "547", "6")
    return PaymentRemittance(Company("Empresa", "12345678000195", origin, "ABC"), 1,
                             datetime(2026, 12, 10, 9), (payment,))


def _payment():
    account = BankAccount("085", "4321", "1", "123", "8")
    return AccountPayment(Beneficiary("Fornecedor", "01234567890", account),
                          date(2026, 12, 15), Decimal("19.95"), "NF-1", "000")


def test_credito_interno_com_varios_b_e_c_mantem_posicoes_ordem_e_totais():
    b = CecredSupplierSegmentB("01234567890", "inf10", "inf11", "inf12", 123, "12345678")
    wrapped = CecredSupplierSegmentBPayment(_payment(), (b, replace(b, information_10="outro")))
    payment = AcbrSupplierSegmentCPayment(wrapped, (Cnab240Retention(income_tax=Decimal("1.20")),))
    result = CecredPagForGenerator().generate(_remittance(payment))
    assert not result.errors
    header, batch, a, first, second, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, first, second, c, subtotal, trailer))
    assert [r[8:14] for r in (a, first, second, c)] == ["00001A", "00002B", "00003B", "00004C"]
    assert first[17:32] == "100001234567890"
    assert first[32:67] == "inf10".ljust(35)
    assert first[67:127] == "inf11".ljust(60)
    assert first[127:226] == "inf12".ljust(99)
    assert first[226:] == "00012312345678"
    assert second[32:67] == "outro".ljust(35)
    assert subtotal[17:41] == "000006000000000000001995"
    assert trailer[17:29] == "000001000008"


def test_b_vazio_campos_invalidos_e_ted():
    generator = CecredPagForGenerator()
    original = _payment()
    result = generator.generate(_remittance(CecredSupplierSegmentBPayment(original, ())))
    assert not result.errors
    assert [row[13] for row in result.content.decode("ascii").splitlines()[2:-2]] == ["A"]
    for segment in (CecredSupplierSegmentB("01234567890", information_10="a" * 36),
                    CecredSupplierSegmentB("01234567890", ispb="123X")):
        assert generator.generate(_remittance(CecredSupplierSegmentBPayment(original, (segment,)))).errors
    external = replace(original.beneficiary.bank_account, bank_code="237")
    ted = replace(original, beneficiary=replace(original.beneficiary, bank_account=external),
                  transfer_method="TED", transfer_code="00010", clearing_house_code="018")
    ted_result = generator.generate(_remittance(CecredSupplierSegmentBPayment(ted, (CecredSupplierSegmentB("01234567890"),))))
    assert not ted_result.errors
    assert ted_result.content.decode("ascii").splitlines()[1][11:13] == "41"


def test_limite_quando_ultimo_a_nao_tem_b():
    payment = _payment()
    b = CecredSupplierSegmentB("01234567890")
    many = CecredSupplierSegmentBPayment(payment, (b,) * 99997)
    last = CecredSupplierSegmentBPayment(payment, ())
    result = CecredPagForGenerator().generate(replace(_remittance(payment), payments=(many, last)))
    assert not result.errors
    rows = result.content.splitlines()
    assert rows[-3][8:14] == b"99999A"
    assert rows[-2][17:23] == b"100001"
    assert rows[-1][17:29] == b"000001100003"


def test_retorno_hipotetico_expõe_que_b_e_interpretado_como_endereco():
    b = CecredSupplierSegmentB("01234567890", information_10="LIVRE10", information_12="DADOS12",
                               government_unit_code=123456, ispb="12345678")
    result = CecredPagForGenerator().generate(_remittance(CecredSupplierSegmentBPayment(_payment(), (b,))))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    returned = parse_cecred_account_return(("\r\n".join(rows) + "\r\n").encode("ascii"))
    parsed = returned.batches[0].payments[0]
    assert parsed.beneficiaries[0].street == "LIVRE10"
    assert parsed.beneficiaries[0].occurrences == ("56", "12", "34", "56", "78")
    assert not parsed.is_settled
