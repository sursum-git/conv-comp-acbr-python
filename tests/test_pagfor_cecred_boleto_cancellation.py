"""Exclusão de boletos Ailos: J999 e J52, com valores e identificador do agendamento."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import BankAccount, BoletoPayment, CecredPagForGenerator, Company, IdentifiedParty, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Empresa", "12345678000195", BankAccount("085", "1234", "0", "547", "6"), "A-42")
    boleto = BoletoPayment(
        "0859" + "0" * 40, "Fornecedor", date(2026, 12, 20), Decimal("25.50"), Decimal("1.25"),
        Decimal("0.05"), date(2026, 12, 15), Decimal("24.30"), "REF-1", "Agendamento1",
        IdentifiedParty("José", "01234567890"), IdentifiedParty("Fornecedor", "12345678000194"),
    )
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5), (boleto,))


@pytest.mark.parametrize(("bank", "form"), [("085", "30"), ("237", "31")])
def test_cancellation_preserves_boleto_and_j52_and_counts_each_amount_once(remittance, bank, form):
    boleto = replace(remittance.payments[0], barcode=bank + remittance.payments[0].barcode[3:])
    second = replace(boleto, payer_reference="REF-2", our_number="Agendamento2")
    remit = replace(remittance, payments=(boleto, second))
    generator = CecredPagForGenerator()
    original = generator.generate(remit)
    result = generator.generate_boleto_cancellation(remit)
    assert not original.errors and not result.errors
    before, after = (r.content.decode("ascii").splitlines() for r in (original, result))
    assert after[1][:16] == "08500011C20" + form + "045"
    assert [row[8:19] for row in after[2:-2]] == ["00001J999" + boleto.barcode[:2],
                                                    "00002J 0052", "00003J999" + boleto.barcode[:2],
                                                    "00004J 0052"]
    for index in (2, 4):
        assert after[index][:14] == before[index][:14]
        assert after[index][14:17] == "999"
        assert after[index][17:] == before[index][17:]
    assert after[3] == before[3] and after[5] == before[5]
    assert after[-2][17:41] == "000006000000000000004860"
    assert after[-1][17:29] == "000001000008"
    assert all(len(row) == 240 for row in after)


def test_cancellation_rejects_invalid_keys_and_later_errors_atomically(remittance):
    generator = CecredPagForGenerator()
    first, = remittance.payments
    for bad in (replace(first, our_number=""), replace(first, our_number="000000"),
                replace(first, our_number=" leading"), replace(first, dda_linked=True),
                replace(first, pix_key="pix@example.com", pix_txid="TXID")):
        result = generator.generate_boleto_cancellation(replace(remittance, payments=(bad,)))
        assert result.errors and result.content is None
    duplicate = replace(first, payer_reference="REF-2")
    result = generator.generate_boleto_cancellation(replace(remittance, payments=(first, duplicate)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", "REF-2")
