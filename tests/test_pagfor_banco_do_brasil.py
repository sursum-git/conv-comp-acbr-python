from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, localcontext

import pytest

from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PagForGenerator, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company(
        "Serviços São José", "01234567000189",
        BankAccount("001", "123", "x", "45678", "9"), "23456",
    )
    beneficiary = Beneficiary(
        "Comércio Ceará", "01234567890",
        BankAccount("237", "12", "3", "456", "x", "7"),
    )
    payment = AccountPayment(
        beneficiary, date(2026, 12, 8), Decimal("123.45"), "fatura-01",
        "018", "TED", "00010",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 5, 9, 3, 2), (payment,))


@pytest.mark.parametrize(
    "method, chamber, code, purposes, test_mode",
    [("TED", "018", "00010", "  00010", True), ("DOC", "700", "07", "07     ", False)],
)
def test_external_payment_layout(remittance, method, chamber, code, purposes, test_mode):
    payment = replace(
        remittance.payments[0], transfer_method=method, clearing_house_code=chamber, transfer_code=code,
    )
    remittance = replace(remittance, payments=(payment,), test_mode=test_mode)
    generator = PagForGenerator()
    result = generator.generate(remittance)
    assert result.errors == ()
    assert result.content == generator.generate(remittance).content
    header, batch, detail, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[:17] == "00100000" + " " * 9
    assert batch[:17] == "00100011C2003003 "
    for line in (header, batch):
        assert line[17:50] == "2012345670001890000234560126     "
        assert line[50:52] == ("TS" if test_mode else "  ")
        assert line[52:72] == "00123X00000004567890"
        assert line[72:102] == "SERVICOS SAO JOSE".ljust(30)
    assert header[102:132] == "BANCO DO BRASIL".ljust(30)
    assert header[142:166] == "105122026090302000007003"
    assert detail[:17] == "0010001300001A000"
    assert detail[17:20] == chamber
    assert detail[20:23] == "237"
    assert detail[23:42] == "000123000000000456X"
    assert detail[42] == "7"
    assert detail[43:73] == "COMERCIO CEARA".ljust(30)
    assert detail[73:93] == "FATURA-01".ljust(20)
    assert detail[93:119] == "08122026BRL" + "0" * 15
    assert detail[119:134] == "000000000012345"
    assert detail[217:224] == purposes
    assert subtotal[:41] == "00100015" + " " * 9 + "000003000000000000012345"
    assert trailer[:35] == "00199999" + " " * 9 + "000001000005000000"


def internal_payment(payment):
    account = replace(payment.beneficiary.bank_account, bank_code="001", branch_account_digit=None)
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        clearing_house_code="000", transfer_method=None, transfer_code=None,
    )


def test_two_internal_payments_use_account_credit_and_exact_totals(remittance):
    first = internal_payment(remittance.payments[0])
    second = replace(first, reference="fatura-02", amount=Decimal("1.010"))
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    _, batch, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert batch[11:13] == b"01"
    assert first_line[8:23] == b"00001A000000001"
    assert second_line[8:23] == b"00002A000000001"
    assert first_line[42:43] == b" "
    assert first_line[217:224] == b"       "
    assert second_line[73:93] == b"FATURA-02".ljust(20)
    assert subtotal[17:41] == b"000004000000000000012446"
    assert trailer[17:29] == b"000001000006"


def assert_error(remittance, field, reference=None):
    result = PagForGenerator().generate(remittance)
    assert result.content is None
    assert any(error.field == field and error.reference == reference for error in result.errors)


@pytest.mark.parametrize("field, value", [
    ("amount", Decimal("0")), ("amount", Decimal("-0.20")), ("amount", 2.5),
    ("amount", Decimal("0.001")), ("amount", Decimal("42.005")), ("amount", Decimal("NaN")),
    ("amount", Decimal("1E+40")), ("amount", Decimal("Infinity")),
    ("clearing_house_code", "01X"), ("clearing_house_code", ""),
    ("transfer_method", None), ("transfer_method", "PIX"), ("transfer_code", None),
    ("transfer_code", "123456"), ("transfer_code", "AAAAA"),
    ("beneficiary", None), ("payment_date", None), ("reference", ""),
    ("reference", "linha\nextra"), ("reference", "A" * 21),
])
def test_invalid_payment_returns_no_content(remittance, field, value):
    payment = replace(remittance.payments[0], **{field: value})
    assert_error(replace(remittance, payments=(payment,)), field, payment.reference)


@pytest.mark.parametrize("field, value", [
    ("sequence", 0), ("sequence", 1_000_000), ("generated_at", None),
    ("company", None), ("payments", ()), ("test_mode", "false"),
])
def test_invalid_remittance_returns_no_content(remittance, field, value):
    assert_error(replace(remittance, **{field: value}), field)


def test_missing_remittance_returns_diagnostic():
    assert_error(None, "remittance")


def test_invalid_record_width_returns_diagnostic(remittance):
    class ShortTime(datetime):
        def strftime(self, fmt):
            return "09"

    result = PagForGenerator().generate(replace(remittance, generated_at=ShortTime(2026, 12, 5)))
    assert result.content is None
    assert [error.code for error in result.errors] == ["invalid_record_width"]


@pytest.mark.parametrize("field, value", [
    ("name", " "), ("name", "Empresa\x00"), ("name", "Empresa 🧾"),
    ("tax_id", "001A4567000189"), ("tax_id", "1234"),
    ("agreement_code", ""), ("agreement_code", "0123456789"), ("bank_account", None),
])
def test_invalid_company_returns_no_content(remittance, field, value):
    company = replace(remittance.company, **{field: value})
    assert_error(replace(remittance, company=company), field)


def test_company_account_must_belong_to_bb(remittance):
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, bank_code="237"))
    assert_error(replace(remittance, company=company), "bank_code")


@pytest.mark.parametrize("field, value", [
    ("bank_code", "24A"), ("bank_code", "２３７"), ("bank_code", ""),
    ("branch_number", "12.3"), ("account_number", "1" * 13), ("branch_digit", "XY"),
    ("account_digit", "\t"), ("branch_account_digit", "#"),
])
def test_invalid_destination_account_returns_context(remittance, field, value):
    payment = remittance.payments[0]
    account = replace(payment.beneficiary.bank_account, **{field: value})
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    assert_error(replace(remittance, payments=(payment,)), field, payment.reference)


def test_beneficiary_tax_id_requires_digits(remittance):
    payment = remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="INVALIDO"))
    assert_error(replace(remittance, payments=(payment,)), "tax_id", payment.reference)


def test_mixed_batch_returns_diagnostic(remittance):
    external = remittance.payments[0]
    local = replace(internal_payment(external), reference="local")
    assert_error(replace(remittance, payments=(external, local)), "transfer_method", "local")


def test_internal_credit_does_not_silently_discard_transfer_code(remittance):
    payment = replace(internal_payment(remittance.payments[0]), transfer_code="10")
    assert_error(replace(remittance, payments=(payment,)), "transfer_code", payment.reference)


def test_internal_credit_requires_no_external_method(remittance):
    payment = replace(internal_payment(remittance.payments[0]), transfer_method="TED", transfer_code="00010")
    assert_error(replace(remittance, payments=(payment,)), "transfer_method", payment.reference)


@pytest.mark.parametrize("method, chamber, code", [("TED", "700", "00010"), ("DOC", "018", "07")])
def test_transfer_rejects_wrong_chamber(remittance, method, chamber, code):
    payment = replace(
        remittance.payments[0], transfer_method=method, clearing_house_code=chamber, transfer_code=code,
    )
    assert_error(replace(remittance, payments=(payment,)), "clearing_house_code", payment.reference)


def test_internal_credit_rejects_combined_digit(remittance):
    payment = internal_payment(remittance.payments[0])
    account = replace(payment.beneficiary.bank_account, branch_account_digit="7")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    assert_error(replace(remittance, payments=(payment,)), "branch_account_digit", payment.reference)


def test_batch_total_overflow_returns_no_content(remittance):
    payment = replace(remittance.payments[0], amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,) * 1001), "total")
