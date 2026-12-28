"""GARE-SP N4 nos envelopes de compatibilidade herdados do ACBr."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    BankAccount, CecredPagForGenerator, Company, CresolPagForGenerator, GareSpPayment,
    HsbcPagForGenerator, PaymentRemittance, SafraPagForGenerator, UnicredCooperativaPagForGenerator,
    parse_cecred_tax_return, parse_cresol_tax_return, parse_hsbc_tax_return, parse_safra_tax_return,
    parse_unicred_tax_return,
)
from pagfor_bb_return_fixtures import record


PROFILES = (
    (CecredPagForGenerator, parse_cecred_tax_return, "085", "088", "045", "ICMS", "22"),
    (CresolPagForGenerator, parse_cresol_tax_return, "133", "087", "012", "DR", "23"),
    (SafraPagForGenerator, parse_safra_tax_return, "422", "103", "000", "ITCMD", "24"),
    (UnicredCooperativaPagForGenerator, parse_unicred_tax_return, "136", "103", "042", "ICMS", "22"),
    (HsbcPagForGenerator, parse_hsbc_tax_return, "269", "020", "020", "DR", "23"),
)


def gare(kind="ICMS"):
    return GareSpPayment(
        kind, "1234", "12345678000195", "COMERCIO SUL", date(2026, 12, 12),
        "123456789012", "1234567890123", "112026", "123", Decimal("100.00"),
        Decimal("2.30"), Decimal("1.20"), date(2026, 12, 15), "GARE-1", "BANCO-1",
    )


def remittance(bank, payments):
    account = BankAccount(bank, "1234", "0", "547", "6", account_type="000001" if bank == "422" else None)
    return PaymentRemittance(
        Company("Comercio Exemplo", "12345678000195", account, "Conv-42"),
        1, datetime(2026, 12, 10, 9, 5, 3), payments,
    )


def return_file(bank, file_version, batch_version, form):
    # Um retorno independente da remessa, com W e Z para conferência.
    n4 = ("1234  " + "01" + "12345678000195" + form + "12122026" + "123456789012"
          + "1234567890123" + "112026" + "0000000000123" + "000000000010000"
          + "00000000000230" + "00000000000120" + " ")
    rows = (
        record((1, f"{bank}00000"), (143, f"211122026090000000001{file_version}01600")),
        record((1, f"{bank}00011C22{form}{batch_version}")),
        record((1, f"{bank}0001300001N000"), (18, "GARE-1"), (58, "CONTRIBUINTE"),
               (88, "15122026"), (96, "000000000010350"), (111, n4), (231, "00")),
        record((1, f"{bank}0001300002W"), (15, "INFO W")),
        record((1, f"{bank}0001300003Z"), (15, "PROTOCOLO")),
        record((1, f"{bank}00015"), (18, "000005000000000000010350")),
        record((1, f"{bank}99999"), (18, "000001000007000000")),
    )
    return b"\r\n".join(rows) + b"\r\n"


@pytest.mark.parametrize(("generator", "parser", "bank", "file_version", "batch_version", "kind", "form"), PROFILES)
def test_gare_n4_remittance_and_return(generator, parser, bank, file_version, batch_version, kind, form):
    result = generator().generate(remittance(bank, (gare(kind),)), tax_profile="acbr_compatibility")
    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == file_version
    assert batch[:16] == f"{bank}00011C22{form}{batch_version}"
    assert detail[110:230] == (
        "1234  " + "01" + "12345678000195" + form + "12122026" + "123456789012"
        + "1234567890123" + "112026" + "0000000000123" + "000000000010000"
        + "00000000000230" + "00000000000120" + " "
    )
    assert detail[95:110] == "000000000010350"
    assert subtotal[17:23] == "000003" and trailer[17:29] == "000001000005"

    payment, = parser(return_file(bank, file_version, batch_version, form)).batches[0].payments
    assert not payment.is_settled
    assert payment.gare_sp.tax_code == form
    assert (payment.gare_sp.reference, payment.gare_sp.due_date) == ("112026", date(2026, 12, 12))
    assert (payment.gare_sp.revenue_amount, payment.gare_sp.penalty_amount, payment.gare_sp.interest_amount) == (
        Decimal("100.00"), Decimal("2.30"), Decimal("1.20"),
    )
    assert [item.segment for item in payment.complements] == ["W", "Z"]


def test_gare_rejects_mixed_forms_messages_and_late_invalid_without_partial_content():
    generator = CresolPagForGenerator()
    cases = (
        ((gare(), replace(gare("DR"), payer_reference="GARE-2")), "payments"),
        ((gare(), replace(gare(), receipt_messages=("mensagem",), payer_reference="GARE-2")), "receipt_messages"),
        ((gare(), replace(gare(), reference="132026", payer_reference="GARE-2")), "reference"),
    )
    for payments, field in cases:
        result = generator.generate(remittance("133", payments), tax_profile="acbr_compatibility")
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == (field, "GARE-2")


def test_gare_requires_the_explicit_compatibility_profile():
    result = CresolPagForGenerator().generate(remittance("133", (gare(),)))
    assert result.content is None and result.errors
