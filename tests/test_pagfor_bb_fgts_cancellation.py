from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

from pagfor import BankAccount, Company, FGTSPayment, PagForGenerator, PaymentRemittance


def _remittance():
    company = Company("Empresa", "01234567000189", BankAccount("001", "123", "1", "45678", "9"), "23456")
    guide = FGTSPayment(
        revenue_code="327", contributor_type="CNPJ", contributor_id="12345678000195",
        contributor_name="Empresa", barcode="8560" + "0" * 11 + "0182" + "0" * 25,
        fgts_identifier="FGTS-001", seal_number="LACRE-1", seal_digit="D1",
        due_date=date(2026, 12, 20), payment_date=date(2026, 12, 18), payment_amount=Decimal("12.01"),
        payer_reference="FGTS-1",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 5, 9, 3, 2), (guide,))


def test_fgts_cancellation_changes_only_o_movement():
    remittance = _remittance()
    generator = PagForGenerator()
    inclusion = generator.generate(remittance)
    cancellation = generator.generate_fgts_cancellation(remittance)
    assert not inclusion.errors and not cancellation.errors
    original, excluded = inclusion.content.splitlines(), cancellation.content.splitlines()
    assert len(original) == len(excluded) == 6
    assert excluded[2][:14] == original[2][:14]
    assert excluded[2][14:17] == b"999"
    assert excluded[2][17:] == original[2][17:]
    assert excluded[3:] == original[3:]


def test_fgts_cancellation_rejects_repeated_guides_atomically():
    remittance = _remittance()
    guide = remittance.payments[0]
    result = PagForGenerator().generate_fgts_cancellation(replace(remittance, payments=(guide, guide)))
    assert result.content is None
    assert result.errors[0].field == "payer_reference"


def test_fgts_cancellation_validates_unique_barcode_and_bank_number():
    remittance = _remittance()
    guide = replace(remittance.payments[0], our_number="BANK-1")
    duplicate_barcode = replace(guide, payer_reference="FGTS-2", our_number="BANK-2")
    generator = PagForGenerator()
    result = generator.generate_fgts_cancellation(replace(remittance, payments=(guide, duplicate_barcode)))
    assert result.content is None
    assert result.errors[0].field == "barcode"
    assert result.errors[0].reference == "FGTS-2"

    duplicate_bank = replace(duplicate_barcode, barcode=guide.barcode[:-1] + "1", our_number="BANK-1")
    result = generator.generate_fgts_cancellation(replace(remittance, payments=(guide, duplicate_bank)))
    assert result.content is None
    assert result.errors[0].field == "our_number"


def test_fgts_cancellation_multiple_guides_have_separate_o_w_pairs():
    remittance = _remittance()
    guide = remittance.payments[0]
    another = replace(guide, payer_reference="FGTS-2", barcode=guide.barcode[:-1] + "1")
    result = PagForGenerator().generate_fgts_cancellation(replace(remittance, payments=(guide, another)))
    assert not result.errors
    records = result.content.splitlines()
    assert len(records) == 8
    assert [records[i][13:17] for i in (2, 4)] == [b"O999", b"O999"]
    assert [records[i][13:14] for i in (3, 5)] == [b"W", b"W"]


def test_fgts_cancellation_rejects_blank_reference_and_preserves_general_api():
    remittance = _remittance()
    guide = replace(remittance.payments[0], payer_reference="")
    generator = PagForGenerator()
    assert generator.generate_fgts_cancellation(replace(remittance, payments=(guide,))).errors
    assert generator.generate(remittance, cancel_scheduled=True).errors
