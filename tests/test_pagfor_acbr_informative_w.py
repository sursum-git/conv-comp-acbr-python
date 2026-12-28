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


@pytest.mark.parametrize("bank,generator,account,agreement,options", [
    ("085", pagfor.CecredPagForGenerator(), ("1234", "0", "547", "6"), "A-42",
     {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
    ("104", pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T")),
     ("123", "4", "000300000133", "5"), "001234010098", {}),
    ("133", pagfor.CresolPagForGenerator(), ("1234", "0", "547", "6"), "A-42",
     {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
    ("136", pagfor.UnicredCooperativaPagForGenerator(), ("1234", "0", "547", "6"), "A-42",
     {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
    ("237", pagfor.BradescoPagForGenerator(), ("123", "X", "45678", "9", "2"), "Cv-123", {}),
    ("269", pagfor.HsbcPagForGenerator(), ("12", "9", "100", "X", "Y"), "conv-01", {}),
    ("422", pagfor.SafraPagForGenerator(), ("1234", "0", "547", "6", None, "000001"), "A-42",
     {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
])
def test_w_inherited_by_other_bank_writers(bank, generator, account, agreement, options):
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount(bank, *account), agreement)
    payment = pagfor.ConcessionPayment("82680000000180700010000000000000000000000001", "Agua Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "123", "")
    remittance = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0),
        (payment, replace(payment, payer_reference="124")), bank == "104")
    original = generator.generate(remittance, **options)
    info = pagfor.AcbrInformativeW(1, "1", "Complemento")
    result = pagfor.AcbrInformativeWGenerator(generator).generate(
        remittance, information=((info,), (info, info)), **options)
    assert not original.errors, original.errors
    assert not result.errors, result.errors
    old = original.content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()
    assert [row[13] for row in rows if row[7] == "3"] == ["O", "W", "O", "W", "W"]
    assert [row[8:13] for row in rows if row[7] == "3"] == [f"{i:05d}" for i in range(1, 6)]
    assert all(len(row) == 240 for row in rows)
    assert rows[-2][23:] == old[-2][23:]
    assert rows[-2][17:23] == "000007"
    assert rows[-1][17:29] == "000001000009"
    assert all(row[16:96] == "COMPLEMENTO".ljust(80) for row in rows if row[13:14] == "W")


def test_unicred_w_rejects_unimed_profile_and_unsupported_multilot():
    company = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("136", "1234", "0", "547", "6"), "A-42")
    payment = pagfor.ConcessionPayment("82680000000180700010000000000000000000000001", "Agua Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "GUIA-1", "")
    remittance = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    generator = pagfor.AcbrInformativeWGenerator(pagfor.UnicredCooperativaPagForGenerator())
    info = ((pagfor.AcbrInformativeW(1, "1", "Detalhe"),),)
    result = generator.generate(remittance, information=info, concession_profile="unimed_lavras_2023",
                                concession_service="22")
    assert result.errors and result.content is None
    result = generator.generate_batches((remittance,), information=(info,))
    assert result.errors and result.content is None


@pytest.mark.parametrize("bank,generator,account,agreement,options", [
    ("104", pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T")),
     ("123", "4", "000300000133", "5"), "001234010098", {}),
    ("133", pagfor.CresolPagForGenerator(), ("1234", "0", "547", "6"), "A-42",
     {"tax_profile": "acbr_compatibility"}),
])
def test_w_after_gps_n_preserves_amount(bank, generator, account, agreement, options):
    company = pagfor.Company("Empresa Exemplo", "12345678000195", pagfor.BankAccount(bank, *account), agreement)
    gps = pagfor.GpsPayment("2100", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("120.00"),
        Decimal("2.00"), Decimal("1.45"), date(2026, 12, 18), "000028", "")
    remittance = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (gps,), bank == "104")
    original = generator.generate(remittance, **options)
    info = pagfor.AcbrInformativeW(1, "1", "Guia")
    result = pagfor.AcbrInformativeWGenerator(generator).generate(remittance, information=((info,),), **options)
    assert not original.errors, original.errors
    assert not result.errors, result.errors
    old, rows = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows if row[7] == "3"] == ["00001N", "00002W"]
    assert rows[-2][23:] == old[-2][23:]
    assert rows[-2][17:23] == "000004" and rows[-1][17:29] == "000001000006"
