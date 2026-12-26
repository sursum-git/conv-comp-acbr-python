from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, Company, ConcessionPayment, GpsPayment, IdentifiedParty,
    PaymentRemittance, PixTransferPayment, SicrediPagForGenerator,
)


@pytest.fixture
def remittances():
    company = Company("Comercio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42")
    employee = Beneficiary("Jose", "01234567890", BankAccount("748", "4321", "5", "123", "8", "X"))
    payment = AccountPayment(employee, date(2026, 12, 15), Decimal("19.95"), "REF-1", "000")
    gps = GpsPayment("2100", "CNPJ", "12345678000195", "Empresa", "112026", Decimal("12.34"),
                     Decimal("0"), Decimal("0"), date(2026, 12, 15), "GPS-1", "")
    first = PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))
    return first, replace(first, payments=(gps,))


def test_current_multilot_preserves_validated_batches_and_totals(remittances):
    generator = SicrediPagForGenerator()
    account, gps = remittances
    account_rows = generator.generate(account, account_layout="current_089_045").content.decode("ascii").splitlines()
    gps_rows = generator.generate(gps, concession_layout="current_089_012").content.decode("ascii").splitlines()
    result = generator.generate_batches(remittances, layout="current_089", channel="internet")
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[0] == account_rows[0] == gps_rows[0]
    assert rows[1:-1] == account_rows[1:-1] + [row[:3] + "0002" + row[7:] for row in gps_rows[1:-1]]
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)
    assert result.content.endswith(b"\r\n")


def test_current_multilot_one_batch_matches_single_file(remittances):
    generator = SicrediPagForGenerator()
    result = generator.generate_batches((remittances[0],), layout="current_089", channel="internet")
    assert result.content == generator.generate(remittances[0], account_layout="current_089_045").content


def test_current_multilot_mixes_pix_and_concession(remittances):
    base = remittances[0]
    pix = PixTransferPayment(IdentifiedParty("Jose", "01234567890"), date(2026, 12, 15), Decimal("19.95"),
                             "PIX-1", "contato@example.com")
    concession = ConcessionPayment("82680000000180700010000000000000000000000001", "Aguas do Sul",
                                   date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "GUIA-1")
    parts = (replace(base, payments=(pix,)), replace(base, payments=(concession,)))
    generator = SicrediPagForGenerator()
    result = generator.generate_batches(parts, layout="current_089", channel="internet")
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][9:16] == "2045045"
    assert [row[13] for row in rows[2:4]] == ["A", "B"]
    assert rows[5][9:16] == "2211012" and rows[6][13] == "O"
    assert rows[4][23:41] == f"{1995:018d}"
    assert rows[7][23:41] == f"{1807:018d}"


@pytest.mark.parametrize(("channel", "allowed"), [("internet", 30), ("van", 70)])
def test_current_multilot_channel_limits(remittances, channel, allowed):
    generator = SicrediPagForGenerator()
    batch = remittances[0]
    assert generator.generate_batches((batch,) * allowed, layout="current_089", channel=channel).errors == ()
    rejected = generator.generate_batches((batch,) * (allowed + 1), layout="current_089", channel=channel)
    assert rejected.content is None
    assert rejected.errors[0].field == "remittances"


def test_current_multilot_rejects_invalid_later_batch_atomically(remittances):
    account, gps = remittances
    invalid = replace(gps, payments=(replace(gps.payments[0], revenue_code="ABCD"),))
    result = SicrediPagForGenerator().generate_batches((account, invalid), layout="current_089", channel="van")
    assert result.content is None
    assert result.errors[0].field == "revenue_code"


@pytest.mark.parametrize(("layout", "channel", "field"), [
    ("legacy_082", "internet", "layout"), ("current_089", "VAN", "channel"),
])
def test_current_multilot_rejects_unsupported_profile(remittances, layout, channel, field):
    result = SicrediPagForGenerator().generate_batches(remittances, layout=layout, channel=channel)
    assert result.content is None
    assert result.errors[0].field == field


def test_current_multilot_rejects_different_file_context(remittances):
    account, gps = remittances
    result = SicrediPagForGenerator().generate_batches((account, replace(gps, sequence=79)), layout="current_089", channel="van")
    assert result.content is None
    assert result.errors[0].field == "sequence"


def test_current_multilot_rejects_unsupported_payment_after_valid_batch(remittances):
    account, _ = remittances
    invalid = replace(account, payments=(object(),))
    result = SicrediPagForGenerator().generate_batches((account, invalid), layout="current_089", channel="internet")
    assert result.content is None
    assert result.errors[0].field == "payments"
