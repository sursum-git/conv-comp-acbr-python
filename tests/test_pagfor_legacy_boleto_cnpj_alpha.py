"""CNPJ alfanumérico nos J52/J53 convencionais de compatibilidade ACBr."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor


CNPJ = "12ABC34501DE35"
PROFILES = (
    (pagfor.CecredPagForGenerator, "085", ("1234", "0", "547", "6"), "Conv-42"),
    (pagfor.CresolPagForGenerator, "133", ("1234", " ", "547", "6", "X"), "A-42"),
    (pagfor.SafraPagForGenerator, "422", ("112", " ", "45", "3", "X"), "Saf-123"),
    (pagfor.InterPagForGenerator, "077", ("1", "9", "12345", "6"), ""),
    (pagfor.UnicredCooperativaPagForGenerator, "136", ("2143", " ", "8912", "3"), "Conv-94"),
    (pagfor.SicrediPagForGenerator, "748", ("1234", " ", "547", "6"), "0a42"),
)


def remittance(bank, account, agreement):
    company = pagfor.Company("Empresa", "12345678000195",
                             pagfor.BankAccount(bank, *account, account_type="27" if bank == "422" else None),
                             agreement)
    payer = pagfor.IdentifiedParty("Agregador", CNPJ)
    beneficiary = pagfor.IdentifiedParty("Beneficiario", CNPJ)
    guarantor = pagfor.IdentifiedParty("Sacador", CNPJ)
    boleto = pagfor.BoletoPayment("3419" + "1" * 40, "Beneficiario", date(2026, 12, 20),
                                  Decimal("25.00"), Decimal("0"), Decimal("0"), date(2026, 12, 15),
                                  Decimal("25.00"), "REF", "" if bank == "748" else "BANCO-1", payer, beneficiary,
                                  sacador_avalista=guarantor, dda_linked=True)
    return pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 10, 9), (boleto,))


@pytest.mark.parametrize("generator,bank,account,agreement", PROFILES)
def test_j52_and_j53_accept_alpha_contributor(generator, bank, account, agreement):
    result = generator().generate(remittance(bank, account, agreement))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    j52 = next(row for row in rows if row[13] == "J" and row[17:19] == "52")
    j53 = next(row for row in rows if row[13] == "J" and row[17:19] == "53")
    assert j52[19:35] == "20" + CNPJ
    assert j52[75:91] == "20" + CNPJ
    assert j52[131:147] == "20" + CNPJ
    assert j53[19:35] == "20" + "12345678000195"
    assert j53[75:91] == "20" + CNPJ
    assert int(rows[-2][17:23]) == 5


@pytest.mark.parametrize("generator,bank,account,agreement", PROFILES)
def test_invalid_alpha_cnpj_is_rejected_without_partial_output(generator, bank, account, agreement):
    remit = remittance(bank, account, agreement)
    boleto = remit.payments[0]
    invalid = replace(boleto, payer=replace(boleto.payer, tax_id="12abc34501DE35"))
    result = generator().generate(replace(remit, payments=(invalid,)))
    assert result.errors and result.content is None


@pytest.mark.parametrize("generator,bank,account,agreement", (PROFILES[2], PROFILES[3], PROFILES[5]))
def test_pix_j52_keeps_previous_numeric_validation(generator, bank, account, agreement):
    remit = remittance(bank, account, agreement)
    boleto = replace(remit.payments[0], dda_linked=False, sacador_avalista=None,
                     barcode="" if bank in ("422", "748") else "3419" + "1" * 40,
                     pix_key="https://pix.example.com/abc", pix_txid="A" * 26)
    result = generator().generate(replace(remit, payments=(boleto,)))
    assert result.content is None
    assert result.errors and result.errors[0].field == "payer.tax_id"
