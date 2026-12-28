from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    BankAccount, BanrisulPagForGenerator, Company, DarfPayment, DarfSimplesPayment, DpvatPayment, GareSpPayment, GpsPayment,
    InterPagForGenerator, IpvaPayment, LicensingPayment, PaymentRemittance, SicoobPagForGenerator,
    parse_banrisul_acbr_tax_return, parse_inter_tax_return, parse_sicoob_acbr_tax_return,
)


PROFILES = (
    (SicoobPagForGenerator, parse_sicoob_acbr_tax_return, "756", ("1234", "5", "318", "9"), "3984", "087", "012"),
    (BanrisulPagForGenerator, parse_banrisul_acbr_tax_return, "041", ("1234", "0", "547", "6"), "0042", "107", "107"),
    (InterPagForGenerator, parse_inter_tax_return, "077", ("1", "9", "12345", "6"), "", "103", "000"),
)


def payments():
    day = date(2026, 12, 15)
    return (
        (GareSpPayment("ICMS", "1234", "12345678000195", "COMERCIO SUL", date(2026, 12, 12),
          "123456789012", "1234567890123", "112026", "123", Decimal("100.00"),
          Decimal("2.30"), Decimal("1.20"), day, "GARE-1", "BANCO-1"), "22"),
        (IpvaPayment("123456", "12345678000195", "COMERCIO SUL", "2026", "123456789", "CE", "12345",
          "ABC1234", "3", "012345678901", Decimal("102.50"), day, "IPVA-100", "BANCO-110"), "25"),
        (DpvatPayment("654321", "52998224725", "COMERCIO SUL", "2026", "987654321", "SP", "54321",
          "XYZ9876", "001234567890", Decimal("59.75"), day, "DPVAT-100", "BANCO-111"), "27"),
        (LicensingPayment("123456", "12345678000195", "COMERCIO SUL", "2026", "123456789", "CE", "12345",
          "ABC1234", "2", "012345678901", Decimal("60.25"), day, "LIC-100", "BANCO-112"), "26"),
    )


@pytest.mark.parametrize("generator,parser,bank,account,agreement,file_version,batch_version", PROFILES)
@pytest.mark.parametrize("payment,form", payments())
def test_extra_acbr_tax_remittance_and_return(generator, parser, bank, account, agreement, file_version,
                                             batch_version, payment, form):
    company = Company("Empresa Exemplo", "12345678000195", BankAccount(bank, *account), agreement)
    remit = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10), (payment,))
    assert generator().generate(remit).errors
    result = generator().generate(remit, tax_profile="acbr_compatibility")
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in rows)
    assert rows[0][163:166] == file_version
    assert rows[1][:16] == f"{bank}00011C22{form}{batch_version}"
    assert rows[2][13:17] == "N000" and rows[2][132:134] == form
    assert rows[-2][17:23] == "000003" and rows[-1][17:29] == "000001000005"
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    parsed = parser(("\r\n".join(rows) + "\r\n").encode("ascii"))
    returned, = parsed.batches[0].payments
    assert returned.is_settled is False
    assert returned.gare_sp.tax_code == form if form == "22" else returned.guide.vehicle is not None


@pytest.mark.parametrize("generator,parser,bank,account,agreement,file_version,batch_version", PROFILES)
def test_extra_acbr_tax_rejects_mixed_forms_and_accepts_multilot(generator, parser, bank, account, agreement,
                                                                 file_version, batch_version):
    company = Company("Empresa Exemplo", "12345678000195", BankAccount(bank, *account), agreement)
    gare, ipva = payments()[0][0], payments()[1][0]
    remit = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10), (gare,))
    mixed = replace(remit, payments=(gare, ipva))
    result = generator().generate(mixed, tax_profile="acbr_compatibility")
    assert result.errors and result.content is None
    result = generator().generate_batches((remit, replace(remit, payments=(ipva,))), tax_profile="acbr_compatibility")
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[11:13] for row in rows if row[7] == "1"] == ["22", "25"]
    assert rows[-1][17:29] == "000002000008"


@pytest.mark.parametrize("generator,parser,bank,account,agreement,file_version,batch_version", PROFILES[:2])
def test_multilot_profile_keeps_existing_federal_validation(generator, parser, bank, account, agreement,
                                                         file_version, batch_version):
    company = Company("Empresa Exemplo", "12345678000195", BankAccount(bank, *account), agreement)
    day = date(2026, 12, 15)
    gps = GpsPayment("2100", "CNPJ", "11222333000181", "COMERCIO SUL", "112026", Decimal("100.00"),
                     Decimal("1.00"), Decimal("0.50"), day, "GPS-1", "")
    remit = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10), (gps,))
    darf = DarfPayment("0561", "11222333000181", "COMERCIO SUL", date(2026, 11, 30), "12345",
                       Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), day,
                       "DARF-1", "")
    simples = DarfSimplesPayment("11222333000181", "COMERCIO SUL", date(2026, 11, 30),
                                 Decimal("10000.00"), Decimal("6.00"), Decimal("600.00"),
                                 Decimal("1.20"), Decimal("0.80"), day, "DAS-1", "")
    for federal in (gps, darf, simples):
        federal_lot = replace(remit, payments=(federal,))
        native = generator().generate(federal_lot)
        assert not native.errors, native.errors
        mixed = generator().generate_batches((replace(remit, payments=(payments()[0][0],)), federal_lot),
                                             tax_profile="acbr_compatibility")
        assert not mixed.errors, mixed.errors
        old_detail = native.content.decode("ascii").splitlines()[2]
        new_detail = next(row for row in mixed.content.decode("ascii").splitlines() if row[3:8] == "00023")
        assert new_detail[:3] + new_detail[7:] == old_detail[:3] + old_detail[7:]

    invalid = replace(gps, contributor_type="CPF", contributor_id="11111111111") if bank == "756" else replace(gps, competence="142026")
    native_invalid = generator().generate(replace(remit, payments=(invalid,)))
    mixed_invalid = generator().generate_batches((replace(remit, payments=(payments()[0][0],)),
                                                   replace(remit, payments=(invalid,))),
                                                  tax_profile="acbr_compatibility")
    assert native_invalid.errors and mixed_invalid.errors
    assert native_invalid.errors[0].field == mixed_invalid.errors[0].field
    assert mixed_invalid.content is None
