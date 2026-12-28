from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor


@pytest.mark.parametrize("generator,bank,account,agreement", [
    (pagfor.SantanderPagForGenerator, "033", ("1234", "5", "318", "9"), "00331234000000003984"),
    (pagfor.SicoobPagForGenerator, "756", ("1234", "5", "318", "9"), "3984"),
    (pagfor.BanrisulPagForGenerator, "041", ("1234", "0", "547", "6"), "0042"),
    (pagfor.InterPagForGenerator, "077", ("1", "9", "12345", "6"), ""),
])
def test_acbr_w_multiple_payments_and_lots(generator, bank, account, agreement):
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount(bank, *account), agreement)
    payment = pagfor.ConcessionPayment("82640000000112500000000000000000000000000001", "Agua Exemplo",
        date(2026, 12, 20), date(2026, 12, 15), Decimal("11.25"), "GUIA-1")
    first = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment, replace(payment, payer_reference="GUIA-2")))
    second = replace(first, payments=(payment,))
    w = pagfor.AcbrInformativeW(3, "2", "primeira", "segunda", "AB", "Terceira")
    original = generator().generate_batches((first, second))
    result = pagfor.AcbrInformativeWGenerator(generator()).generate_batches(
        (first, second), information=(((w,), (w, w)), ((w,),)))
    assert not original.errors, original.errors
    assert not result.errors, result.errors
    before = original.content.decode("ascii").splitlines()
    after = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in after)
    assert [line[13] for line in after if line[7] == "3"] == ["O", "W", "O", "W", "W", "O", "W"]
    for w_line in (line for line in after if line[7] == "3" and line[13] == "W"):
        assert w_line[14:] == "32" + "PRIMEIRA".ljust(80) + "SEGUNDA".ljust(80) + "AB" + "Terceira".ljust(50) + " " * 12
    for lot in ("0001", "0002"):
        details = [line for line in after if line[3:7] == lot and line[7] == "3"]
        assert [line[8:13] for line in details] == [f"{n:05d}" for n in range(1, len(details) + 1)]
        old_o = [line for line in before if line[3:7] == lot and line[7:8] == "3"]
        new_o = [line for line in details if line[13] == "O"]
        assert [line[:8] + line[13:] for line in old_o] == [line[:8] + line[13:] for line in new_o]
        old_tail = next(line for line in before if line[3:8] == lot + "5")
        new_tail = next(line for line in after if line[3:8] == lot + "5")
        assert new_tail[:17] == old_tail[:17] and new_tail[23:] == old_tail[23:]
        assert int(new_tail[17:23]) == len(details) + 2
    assert int(after[-1][23:29]) == len(after)
    assert after[-1][:23] == before[-1][:23] and after[-1][29:] == before[-1][29:]


def test_sicredi_single_batch_legacy_and_reject_current():
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount("748", "1234", " ", "547", "6"), "0a42")
    payment = pagfor.ConcessionPayment("82640000000112500000000000000000000000000001", "Agua Exemplo",
        date(2026, 12, 20), date(2026, 12, 15), Decimal("11.25"), "GUIA-1")
    remit = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    generator = pagfor.AcbrInformativeWGenerator(pagfor.SicrediPagForGenerator())
    info = ((pagfor.AcbrInformativeW(1, "1", "Detalhe"),),)
    result = generator.generate(remit, information=info, concession_layout="legacy_082_042")
    assert not result.errors, result.errors
    assert [row[13] for row in result.content.decode("ascii").splitlines() if row[7] == "3"] == ["O", "W"]
    current = generator.generate(remit, information=info, concession_layout="current_089_012")
    assert current.errors and current.content is None


def test_sicoob_n1_and_atomic_rejection_and_untouched_lot():
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount("756", "1234", "5", "318", "9"), "3984")
    gps = pagfor.GpsPayment("2100", "CNPJ", "11222333000181", "Empresa Exemplo", "122026",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 15), "GUIA-1", "")
    remit = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (gps,))
    generator = pagfor.SicoobPagForGenerator()
    wrapper = pagfor.AcbrInformativeWGenerator(generator)
    info = pagfor.AcbrInformativeW(1, "1", "A")
    original = generator.generate_batches((remit, remit))
    result = wrapper.generate_batches((remit, remit), information=(((info,),), None))
    assert not result.errors, result.errors
    old = original.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    assert [row[13] for row in rows if row[3:8] == "00013"] == ["N", "W"]
    assert [row for row in rows if row[3:7] == "0002"] == [row for row in old if row[3:7] == "0002"]
    for invalid in (((replace(info, usage="3"),),), ((replace(info, information_1="A" * 81),),), ((),), ()):
        result = wrapper.generate(remit, information=invalid)
        assert result.errors and result.content is None
    result = wrapper.generate_batches((remit, remit), information=(((info,),),))
    assert result.errors and result.content is None


def test_rejects_non_on_payment_atomically():
    company = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("041", "1234", "0", "547", "6"), "0042")
    beneficiary = pagfor.Beneficiary("Jose", "01234567890", pagfor.BankAccount("041", "4321", "0", "123", "8", "0"))
    payment = pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "REF", "000")
    remit = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    result = pagfor.AcbrInformativeWGenerator(pagfor.BanrisulPagForGenerator()).generate(
        remit, information=((pagfor.AcbrInformativeW(1, "1", "A"),),))
    assert result.errors and result.content is None
