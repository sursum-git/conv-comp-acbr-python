from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, PostalAddress


def cecred_remittance(*payments):
    origin = BankAccount("085", "1234", "0", "547", "6")
    return PaymentRemittance(
        Company("Comércio Exemplo", "12345678000195", origin, "A-42"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def cecred_payment(**changes):
    account = BankAccount("085", "4321", "1", "123", "8")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "Ref-1234567890123456",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def cresol_remittance(*payments):
    origin = BankAccount("133", "1234", " ", "547", "6", "X")
    return PaymentRemittance(
        Company("Comércio Exemplo", "12345678000195", origin, "A-42"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def cresol_payment(**changes):
    account = BankAccount("133", "4321", "1", "123", "8")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "Ref-1234567890123456",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def safra_remittance(*payments):
    origin = BankAccount("422", "112", " ", "45", "3", "X", account_type="27")
    return PaymentRemittance(
        Company("Indústria", "12345678000195", origin, "Saf-123"),
        8,
        datetime(2026, 12, 10, 9, 8, 7),
        payments,
    )


def safra_payment(**changes):
    account = BankAccount("422", "4567", "9", "987654321012", "8", "Y")
    values = {
        "beneficiary": Beneficiary("João", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "NF-1",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def inter_remittance(*payments):
    origin = BankAccount("077", "1", "9", "3245", "8", "X")
    return PaymentRemittance(
        Company("Indústria Exemplo", "12345678000195", origin, ""),
        42,
        datetime(2026, 12, 10, 9, 8, 7),
        payments,
    )


def inter_payment(**changes):
    account = BankAccount("077", "1", "9", "987", "8", "Y")
    values = {
        "beneficiary": Beneficiary("João", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("10.19"),
        "reference": "NF-INTER",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def banrisul_remittance(*payments):
    origin = BankAccount("041", "1234", "0", "547", "6")
    return PaymentRemittance(
        Company("Comércio Sul", "12345678000195", origin, "0042"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def banrisul_payment(**changes):
    account = BankAccount("041", "4321", "0", "123", "8", "0")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "Ref-1234567890123456",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def sicoob_remittance(*payments):
    origin = BankAccount("756", "1234", "5", "318", "9")
    return PaymentRemittance(
        Company("Comércio CE", "01234567000189", origin, "3984"),
        12,
        datetime(2026, 12, 10, 9, 3, 2),
        payments,
    )


def sicoob_payment(**changes):
    account = BankAccount("756", "123", "4", "4567", "8", "X")
    values = {
        "beneficiary": Beneficiary("João", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("25.13"),
        "reference": "NF-a",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def hsbc_remittance(*payments):
    origin = BankAccount("269", "12", "9", "100", "X", "Y")
    return PaymentRemittance(
        Company("Comércio", "12345678000195", origin, "conv-01"),
        57,
        datetime(2026, 12, 10, 8, 9, 2),
        payments,
    )


def hsbc_payment(**changes):
    account = BankAccount("269", "12", "9", "9876", "X", "Y")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("10.19"),
        "reference": "fAt-01",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def sicredi_remittance(*payments):
    origin = BankAccount("748", "1234", " ", "547", "6")
    return PaymentRemittance(
        Company("Comércio Sul", "12345678000195", origin, "0a42"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def sicredi_payment(**changes):
    account = BankAccount("748", "4321", "5", "123", "8", "X")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "ref-123456789012",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def unicred_remittance(*payments):
    origin = BankAccount("136", "2143", " ", "8912", "3")
    return PaymentRemittance(
        Company("Comércio Exemplo", "12345678000195", origin, "Conv-94"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def unicred_payment(**changes):
    account = BankAccount("136", "4321", "1", "123", "8", "X")
    values = {
        "beneficiary": Beneficiary("José", "01234567890", account),
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "Ref-123456789012",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


PROFILES = (
    (pagfor.CecredPagForGenerator, cecred_remittance, cecred_payment, "085", "088", "045", "000000000000001995"),
    (pagfor.CresolPagForGenerator, cresol_remittance, cresol_payment, "133", "087", "045", "000000000000001995"),
    (pagfor.SafraPagForGenerator, safra_remittance, safra_payment, "422", "103", "000", "000000000000001995"),
    (pagfor.InterPagForGenerator, inter_remittance, inter_payment, "077", "103", "000", "000000000000001019"),
    (pagfor.BanrisulPagForGenerator, banrisul_remittance, banrisul_payment, "041", "107", "107", "000000000000001995"),
    (pagfor.SicoobPagForGenerator, sicoob_remittance, sicoob_payment, "756", "087", "045", "000000000000002513"),
    (pagfor.HsbcPagForGenerator, hsbc_remittance, hsbc_payment, "269", "020", "020", "   000000000001019"),
    (pagfor.SicrediPagForGenerator, sicredi_remittance, sicredi_payment, "748", "082", "042", "000000000000001995"),
    (pagfor.UnicredCooperativaPagForGenerator, unicred_remittance, unicred_payment, "136", "103", "042", "000000000000001995"),
)


def retention(**changes):
    values = {
        "income_tax": Decimal("1.00"),
        "service_tax": Decimal("2.00"),
        "financial_operations_tax": Decimal("3.00"),
        "other_deductions": Decimal("4.00"),
        "other_additions": Decimal("5.00"),
        "social_security": Decimal("6.00"),
        "payment_account": "CONTA-PAGA",
    }
    values.update(changes)
    return pagfor.Cnab240Retention(**values)


@pytest.mark.parametrize(
    ("generator_type", "remittance", "payment", "bank", "file_version", "version", "total"), PROFILES,
)
def test_acbr_supplier_segment_c_writes_after_ab_without_changing_the_financial_total(
    generator_type, remittance, payment, bank, file_version, version, total,
):
    wrapped = pagfor.AcbrSupplierSegmentCPayment(payment(), (retention(),))

    result = generator_type().generate(remittance(wrapped))

    assert result.errors == ()
    header, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [len(row) for row in (header, batch, a, b, c, subtotal, trailer)] == [240] * 7
    assert header[163:166] == file_version
    assert batch[:17] == f"{bank}00011C2001{version} "
    assert [row[8:14] for row in (a, b, c)] == ["00001A", "00002B", "00003C"]
    assert c[17:147] == (
        "000000000000100" + "000000000000200" + "000000000000300"
        + "000000000000400" + "000000000000500" + "00000 " + "0" * 12 + "  "
        + "000000000000600" + "CONTA-PAGA".ljust(20)
    )
    assert c[147:] == " " * 93
    assert subtotal[17:41] == "000005" + total
    assert trailer[17:29] == "000001000007"


def test_acbr_supplier_segment_c_uses_physical_sequences_for_multiple_retentions():
    first = pagfor.AcbrSupplierSegmentCPayment(safra_payment(), (retention(), retention(income_tax=Decimal("7.00"))))
    second = safra_payment(reference="NF-2", amount=Decimal("0.05"))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(first, second))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003C", "00004C", "00005A", "00006B"]
    assert rows[-2][17:41] == "000008000000000000002000"
    assert rows[-1][17:29] == "000001000010"


def test_hsbc_acbr_supplier_segment_c_uses_physical_sequences_for_multiple_retentions():
    first = pagfor.AcbrSupplierSegmentCPayment(
        hsbc_payment(), (retention(), retention(income_tax=Decimal("7.00"))),
    )
    second = hsbc_payment(reference="fAt-02", amount=Decimal("0.05"))

    result = pagfor.HsbcPagForGenerator().generate(hsbc_remittance(first, second))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003C", "00004C", "00005A", "00006B"]
    assert rows[-2][17:41] == "000008   000000000001024"
    assert rows[-1][17:29] == "000001000010"


@pytest.mark.parametrize(
    ("generator_type", "remittance", "payment"),
    (
        (pagfor.SicrediPagForGenerator, sicredi_remittance, sicredi_payment),
        (pagfor.UnicredCooperativaPagForGenerator, unicred_remittance, unicred_payment),
    ),
)
def test_transfer_042_acbr_supplier_segment_c_uses_physical_sequences_for_multiple_retentions(
    generator_type, remittance, payment,
):
    first = pagfor.AcbrSupplierSegmentCPayment(
        payment(), (retention(), retention(income_tax=Decimal("7.00"))),
    )
    second = payment(reference="NF-2", amount=Decimal("0.05"))

    result = generator_type().generate(remittance(first, second))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003C", "00004C", "00005A", "00006B"]
    assert rows[-2][17:41] == "000008000000000000002000"
    assert rows[-1][17:29] == "000001000010"


def test_acbr_supplier_segment_c_follows_each_rich_b_before_its_retentions():
    rich_b = pagfor.AcbrSupplierSegmentB(
        "01234567890", PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP"),
    )
    account_with_b = pagfor.AcbrSupplierSegmentBPayment(safra_payment(), (rich_b, rich_b))
    wrapped = pagfor.AcbrSupplierSegmentCPayment(account_with_b, (retention(),))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C"]
    assert rows[-2][17:41] == "000006000000000000001995"
    assert rows[-1][17:29] == "000001000008"


def test_acbr_supplier_segment_c_rejects_empty_retentions_atomically():
    wrapped = pagfor.AcbrSupplierSegmentCPayment(cresol_payment(), ())

    result = pagfor.CresolPagForGenerator().generate(cresol_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("retentions", "Ref-1234567890123456")


def test_cecred_acbr_supplier_segment_c_rejects_rich_b_wrapper():
    rich_b = pagfor.AcbrSupplierSegmentB(
        "01234567890", PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP"),
    )
    wrapped = pagfor.AcbrSupplierSegmentCPayment(
        pagfor.AcbrSupplierSegmentBPayment(cecred_payment(), (rich_b,)), (retention(),),
    )

    result = pagfor.CecredPagForGenerator().generate(cecred_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payment", "Ref-1234567890123456")


@pytest.mark.parametrize(
    ("generator_type", "remittance", "payment"),
    (
        (pagfor.BanrisulPagForGenerator, banrisul_remittance, banrisul_payment),
        (pagfor.HsbcPagForGenerator, hsbc_remittance, hsbc_payment),
        (pagfor.UnicredCooperativaPagForGenerator, unicred_remittance, unicred_payment),
    ),
)
def test_acbr_supplier_segment_c_requires_a_direct_account_in_bank_specific_adapters(
    generator_type, remittance, payment,
):
    rich_b = pagfor.AcbrSupplierSegmentB(
        "01234567890", PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP"),
    )
    wrapped = pagfor.AcbrSupplierSegmentCPayment(
        pagfor.AcbrSupplierSegmentBPayment(payment(), (rich_b,)), (retention(),),
    )

    result = generator_type().generate(remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payment", payment().reference)


def test_sicredi_legacy_accepts_rich_b_and_retention_c():
    rich_b = pagfor.AcbrSupplierSegmentB(
        "01234567890", PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP"),
    )
    wrapped = pagfor.AcbrSupplierSegmentCPayment(
        pagfor.AcbrSupplierSegmentBPayment(sicredi_payment(), (rich_b,)), (retention(),),
    )
    result = pagfor.SicrediPagForGenerator().generate(sicredi_remittance(wrapped))
    assert not result.errors
    details = result.content.splitlines()[2:-2]
    assert [row[13:14] for row in details] == [b"A", b"B", b"C"]
    assert details[1][17:32] == b"1" + b"01234567890".zfill(14)


@pytest.mark.parametrize(
    ("generator_type", "remittance", "payment", "options"),
    (
        (
            pagfor.SicrediPagForGenerator, sicredi_remittance, sicredi_payment,
            {"account_layout": "current_089_045"},
        ),
        (
            pagfor.UnicredCooperativaPagForGenerator, unicred_remittance, unicred_payment,
            {"pix_profile": "acbr_compatibility"},
        ),
        (
            pagfor.UnicredCooperativaPagForGenerator, unicred_remittance, unicred_payment,
            {"tax_profile": "acbr_compatibility"},
        ),
    ),
)
def test_acbr_supplier_segment_c_is_limited_to_normal_legacy_transfer_profiles(
    generator_type, remittance, payment, options,
):
    wrapped = pagfor.AcbrSupplierSegmentCPayment(payment(), (retention(),))

    result = generator_type().generate(remittance(wrapped), **options)

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


def test_acbr_supplier_segment_c_checks_the_physical_limit_before_serialization(monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_supplier._record", unexpected_record)
    wrapped = pagfor.AcbrSupplierSegmentCPayment(safra_payment(), (retention(),) * 99998)

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


def test_acbr_supplier_segment_c_reports_invalid_retention_against_the_payment_reference():
    wrapped = pagfor.AcbrSupplierSegmentCPayment(
        safra_payment(), (retention(income_tax=Decimal("0.001")),),
    )

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("retention.income_tax", "NF-1")


def test_acbr_supplier_segment_c_rejects_non_account_payment():
    pix = pagfor.PixTransferPayment(
        pagfor.IdentifiedParty("José", "01234567890"), date(2026, 12, 15),
        Decimal("19.95"), "PIX-C", "chave@example.com",
    )
    wrapped = pagfor.AcbrSupplierSegmentCPayment(pix, (retention(),))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payment", "PIX-C")
