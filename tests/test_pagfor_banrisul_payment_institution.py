"""Contas de instituições de pagamento devem chegar ao segmento C, sem perda silenciosa."""

from dataclasses import replace

import pytest

from pagfor import BanrisulPagForGenerator
from test_pagfor_banrisul import external, generate, pix, pix_by_account, remittance


ACCOUNT_NUMBER = "12345678901234567890"  # Conta fictícia de 20 posições.


def make_payment(remittance, pix_by_account, kind, account_number=ACCOUNT_NUMBER, account_type="02"):
    base = (pix_by_account if kind == "pix" else external(remittance.payments[0], "TED", "018", "00010"))
    account = replace(base.beneficiary.bank_account, account_type=account_type, payment_account_number=account_number)
    return replace(base, beneficiary=replace(base.beneficiary, bank_account=account))


@pytest.mark.parametrize("kind,form", [("ted", "03"), ("pix", "45")])
def test_payment_institution_uses_service23_and_sends_full_account(remittance, pix_by_account, kind, form):
    payment = make_payment(remittance, pix_by_account, kind)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == f"04100011C23{form}107 "
    assert [a[8:14], b[8:14], c[8:14]] == ["00001A", "00002B", "00003C"]
    assert c[14:17] == " " * 3 and c[17:92] == "0" * 75
    account = payment.beneficiary.bank_account
    assert c[92:112] == account.branch_number.zfill(5) + " " + "000" + account.account_number.zfill(10) + " "
    assert c[112:127] == " " * 15 and c[127:147] == ACCOUNT_NUMBER and c[147:] == " " * 93
    assert subtotal[17:23] == "000005" and subtotal[23:41] == f"{int(payment.amount * 100):018d}"
    assert trailer[17:29] == "000001000007"


def test_pix_account_type02_without_institution_number_preserves_service20(remittance, pix_by_account):
    payment = make_payment(remittance, pix_by_account, "pix", account_number=None)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, b, _, _ = result.content.decode("ascii").splitlines()
    assert batch[9:11] == "20" and (a[13], b[13]) == ("A", "B")


def test_ted_account_type02_without_institution_number_is_not_lost(remittance, pix_by_account):
    payment = make_payment(remittance, pix_by_account, "ted", account_number=None)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "account_type"


@pytest.mark.parametrize("account_number,account_type", [
    ("", "02"), ("0" * 20, "02"), ("123", "02"), ("1" * 21, "02"),
    ("X" * 20, "02"), (ACCOUNT_NUMBER, "01"), (ACCOUNT_NUMBER, "03"),
])
@pytest.mark.parametrize("kind", ["ted", "pix"])
def test_invalid_institution_account_never_disappears_silently(remittance, pix_by_account, kind, account_number, account_type):
    payment = make_payment(remittance, pix_by_account, kind, account_number, account_type)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors
    assert result.errors[0].reference == payment.reference


@pytest.mark.parametrize("reverse", [False, True])
def test_institution_and_regular_payments_cannot_share_service_lot(remittance, pix_by_account, reverse):
    first = make_payment(remittance, pix_by_account, "pix")
    second = replace(make_payment(remittance, pix_by_account, "pix", account_number=None), reference="regular")
    payments = (second, first) if reverse else (first, second)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None and result.errors


@pytest.mark.parametrize("kind", ["ted", "pix"])
@pytest.mark.parametrize("use_ispb", [False, True])
def test_cancellation_preserves_institution_account(remittance, pix_by_account, kind, use_ispb):
    payment = make_payment(remittance, pix_by_account, kind)
    if use_ispb:
        account = replace(payment.beneficiary.bank_account, bank_code="000")
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account), ispb="12345678")
        if kind == "ted":
            payment = replace(payment, clearing_house_code="888")
    batch_data = replace(remittance, payments=(payment,))
    original = generate(batch_data)
    result = BanrisulPagForGenerator().generate_transfer_cancellation(
        batch_data, original_agreement_code="0042", last_file_sequence=77,
    )
    assert result.errors == ()
    _, batch, a, b, c, subtotal, _ = result.content.decode("ascii").splitlines()
    _, _, orig_a, orig_b, orig_c, orig_subtotal, _ = original.content.decode("ascii").splitlines()
    assert batch[9:11] == "23" and a[14:17] == "999" and c[13] == "C"
    assert a[:14] == orig_a[:14] and a[17:] == orig_a[17:]
    assert b == orig_b and c == orig_c and subtotal == orig_subtotal


def test_institution_cancellation_requires_next_file_sequence(remittance, pix_by_account):
    payment = make_payment(remittance, pix_by_account, "pix")
    result = BanrisulPagForGenerator().generate_transfer_cancellation(
        replace(remittance, payments=(payment,)), original_agreement_code="0042", last_file_sequence=76,
    )
    assert result.content is None and result.errors[0].field == "sequence"


def test_pix_key_cannot_silently_ignore_institution_account(remittance, pix_by_account):
    payment = replace(make_payment(remittance, pix_by_account, "pix"), pix_key="financeiro@example.com")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "pix_key"
    assert result.errors[0].reference == payment.reference


def test_company_account_cannot_silently_ignore_institution_number(remittance):
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account,
                                                               payment_account_number=ACCOUNT_NUMBER))
    result = generate(replace(remittance, company=company))
    assert result.content is None and result.errors[0].field == "payment_account_number"


def test_account_number_too_long_for_institution_segment_is_not_truncated(remittance, pix_by_account):
    payment = make_payment(remittance, pix_by_account, "pix")
    account = replace(payment.beneficiary.bank_account, account_number="12345678901")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "account_number"


def test_two_institution_payments_advance_physical_sequence(remittance, pix_by_account):
    first = make_payment(remittance, pix_by_account, "pix")
    second = replace(first, reference="second")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in details] == ["00001A", "00002B", "00003C", "00004A", "00005B", "00006C"]
    assert subtotal[17:23] == "000008" and trailer[17:29] == "000001000010"


def test_institution_lot_limits_three_records_per_payment(remittance, pix_by_account):
    payment = make_payment(remittance, pix_by_account, "pix")
    result = generate(replace(remittance, payments=(payment,) * 33334))
    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize("kind", ["ted", "pix"])
def test_institution_without_compe_uses_ispb_and_chamber888(remittance, pix_by_account, kind):
    payment = make_payment(remittance, pix_by_account, kind)
    account = replace(payment.beneficiary.bank_account, bank_code="000")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account), ispb="12345678")
    if kind == "ted":
        payment = replace(payment, clearing_house_code="888")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, b, c, _, _ = result.content.decode("ascii").splitlines()
    assert batch[9:11] == "23" and a[17:23] == "888000"
    assert b[232:240] == "12345678" and c[127:147] == ACCOUNT_NUMBER


@pytest.mark.parametrize("kind", ["ted", "pix"])
def test_institution_preserves_compe_and_ispb_with_chamber888(remittance, pix_by_account, kind):
    payment = replace(make_payment(remittance, pix_by_account, kind), ispb="12345678")
    if kind == "ted":
        payment = replace(payment, clearing_house_code="888")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, b, c, _, _ = result.content.decode("ascii").splitlines()
    assert batch[9:11] == "23" and a[17:20] == "888"
    assert a[20:23] == payment.beneficiary.bank_account.bank_code
    assert b[232:240] == "12345678" and c[127:147] == ACCOUNT_NUMBER


@pytest.mark.parametrize("ispb", [None, "00000000", "123", "ABCDEFGHI"])
def test_institution_ted_chamber888_requires_valid_ispb(remittance, pix_by_account, ispb):
    payment = replace(make_payment(remittance, pix_by_account, "ted"), clearing_house_code="888", ispb=ispb)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "ispb"


def test_institution_ted_does_not_ignore_ispb_in_chamber018(remittance, pix_by_account):
    payment = replace(make_payment(remittance, pix_by_account, "ted"), ispb="12345678")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "ispb"


@pytest.mark.parametrize("kind", ["ted", "pix"])
def test_institution_requires_compe_or_ispb(remittance, pix_by_account, kind):
    payment = make_payment(remittance, pix_by_account, kind)
    account = replace(payment.beneficiary.bank_account, bank_code="000")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "bank_code"


@pytest.mark.parametrize("field", ["branch_number", "account_number"])
def test_institution_rejects_empty_intermediary_account_details(remittance, pix_by_account, field):
    payment = make_payment(remittance, pix_by_account, "ted")
    account = replace(payment.beneficiary.bank_account, **{field: "0"})
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == field
