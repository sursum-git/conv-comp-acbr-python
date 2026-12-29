from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest
import pagfor
import pagfor.itau as itau

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    IdentifiedParty, ItauInvoice, ItauInvoicePayment, ItauPagForGenerator, ItauPayrollPayment, ItauSalaryCardPayment,
    MunicipalTaxPayment,
    PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company("Comércio Ceará", "01234567000189", BankAccount("341", "1234", " ", "78901", "5"), "")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("341", "4321", " ", "112233", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 18), Decimal("150.09"), "nf-32", "000")
    return PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance):
    return ItauPagForGenerator().generate(remittance)


def test_itau_salary_card_payment_is_public():
    assert hasattr(pagfor, "ItauSalaryCardPayment")


def test_itau_payroll_payment_is_public():
    assert hasattr(pagfor, "ItauPayrollPayment")


@pytest.fixture
def salary_card_payment(remittance):
    payment, = remittance.payments
    return ItauSalaryCardPayment(payment)


@pytest.fixture
def payroll_payment(remittance):
    payment, = remittance.payments
    return ItauPayrollPayment(payment)


def test_itau_payroll_writes_a_only_conventional_salary_batch(remittance, payroll_payment):
    result = generate(replace(remittance, payments=(payroll_payment,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(record) == 240 for record in (header, batch, detail, subtotal, trailer))
    assert batch[:17] == "34100011C3001040 "
    assert batch[32:52] == " " * 20
    assert detail[:43] == "3410001300001A000" + "000341" + "04321 000000112233 7"
    assert detail[43:104] == "JOSE".ljust(30) + "nf-32".ljust(20) + "18122026REA"
    assert detail[104:119] == "0" * 15
    assert detail[119:134] == f"{15009:015d}"
    assert detail[134:154] == " " * 20
    assert detail[154:177] == "0" * 23
    assert detail[177:197] == " " * 20
    assert detail[197:230] == "000000" + "01234567890".zfill(14) + " " * 12 + "0"
    assert detail[230:] == " " * 10
    assert subtotal == "34100015" + " " * 9 + "000003" + f"{15009:014d}" + "0" * 42 + " " * 161
    assert trailer[17:29] == "000001000005"


def test_itau_payroll_accepts_current_account_type_and_keeps_form_01(remittance, payroll_payment):
    account = replace(payroll_payment.payment.beneficiary.bank_account, account_type="01")
    employee = replace(payroll_payment.payment.beneficiary, bank_account=account, tax_id=remittance.company.tax_id)
    payroll = ItauPayrollPayment(replace(payroll_payment.payment, beneficiary=employee))

    result = generate(replace(remittance, payments=(payroll,)))

    assert result.errors == ()
    _, batch, detail, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "3001040"
    assert detail[203:217] == remittance.company.tax_id


def test_itau_payroll_counts_a_details_and_sums_the_salary_trailer(remittance, payroll_payment):
    first = payroll_payment
    second = ItauPayrollPayment(replace(first.payment, reference="folha-33", amount=Decimal("0.01")))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, batch, first_detail, second_detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C3001040 "
    assert (first_detail[8:14], second_detail[8:14]) == ("00001A", "00002A")
    assert second_detail[73:93] == "folha-33".ljust(20)
    assert subtotal[17:23] == "000004"
    assert subtotal[23:37] == f"{15010:014d}"
    assert subtotal[37:79] == "0" * 42
    assert trailer[17:29] == "000001000006"


def test_itau_payroll_can_be_the_only_batch_in_a_multilot_file(remittance, payroll_payment):
    payroll_remittance = replace(remittance, payments=(payroll_payment,))
    generator = ItauPagForGenerator()

    single = generator.generate(payroll_remittance)
    multilot = generator.generate_batches((payroll_remittance,))

    assert single.errors == multilot.errors == ()
    assert multilot.content == single.content


@pytest.mark.parametrize(("change", "field"), [
    (lambda payment: replace(payment, clearing_house_code="018"), "clearing_house_code"),
    (lambda payment: replace(payment, transfer_method="TED", transfer_code="00001"), "transfer_method"),
    (lambda payment: replace(payment, ispb="12345678"), "ispb"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(payment.beneficiary, bank_account=BankAccount("001", "4321", " ", "112233", "7")),
    ), "bank_code"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type="03")),
    ), "account_type"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(
            payment.beneficiary,
            bank_account=replace(payment.beneficiary.bank_account, account_type="02", payment_account_number="0" * 20),
        ),
    ), "account_type"),
])
def test_itau_payroll_rejects_non_tef_or_non_current_account_atomically(remittance, payroll_payment, change, field):
    changed = change(payroll_payment.payment)
    result = generate(replace(remittance, payments=(ItauPayrollPayment(changed),)))

    assert result.content is None
    assert result.errors[0].field == field
    assert result.errors[0].reference == changed.reference


def test_itau_payroll_rejects_mixed_payment_types_atomically(remittance, payroll_payment, salary_card_payment):
    account, = remittance.payments
    for first, second, reference in (
        (payroll_payment, account, account.reference),
        (account, payroll_payment, payroll_payment.payment.reference),
        (payroll_payment, salary_card_payment, salary_card_payment.payment.reference),
    ):
        result = generate(replace(remittance, payments=(first, second)))

        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)


def test_itau_salary_card_writes_a_only_salary_batch(remittance, salary_card_payment):
    result = generate(replace(remittance, payments=(salary_card_payment,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(record) == 240 for record in (header, batch, detail, subtotal, trailer))
    assert batch[:17] == "34100011C3060040 "
    assert batch[32:52] == " " * 20
    assert detail[:43] == "3410001300001A000" + "000341" + "04321 000000112233 7"
    assert detail[43:104] == "JOSE".ljust(30) + "nf-32".ljust(20) + "18122026REA"
    assert detail[104:119] == "0" * 15
    assert detail[119:134] == f"{15009:015d}"
    assert detail[134:154] == " " * 20
    assert detail[154:177] == "0" * 23
    assert detail[177:197] == " " * 20
    assert detail[197:230] == "000000" + "01234567890".zfill(14) + " " * 12 + "0"
    assert detail[230:] == " " * 10
    assert subtotal == "34100015" + " " * 9 + "000003" + f"{15009:014d}" + "0" * 42 + " " * 161
    assert trailer[17:29] == "000001000005"


def test_itau_salary_card_counts_a_details_and_sums_the_salary_trailer(remittance, salary_card_payment):
    first = salary_card_payment
    second = ItauSalaryCardPayment(replace(first.payment, reference="salario-33", amount=Decimal("0.01")))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, batch, first_detail, second_detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C3060040 "
    assert (first_detail[8:14], second_detail[8:14]) == ("00001A", "00002A")
    assert second_detail[73:93] == "salario-33".ljust(20)
    assert subtotal[17:23] == "000004"
    assert subtotal[23:37] == f"{15010:014d}"
    assert subtotal[37:79] == "0" * 42
    assert trailer[17:29] == "000001000006"


def test_itau_salary_card_can_be_the_only_batch_in_a_multilot_file(remittance, salary_card_payment):
    salary_remittance = replace(remittance, payments=(salary_card_payment,))
    generator = ItauPagForGenerator()

    single = generator.generate(salary_remittance)
    multilot = generator.generate_batches((salary_remittance,))

    assert single.errors == multilot.errors == ()
    assert multilot.content == single.content


@pytest.mark.parametrize(("change", "field"), [
    (lambda payment: None, "payment"),
    (lambda payment: replace(payment, beneficiary=None), "beneficiary"),
    (lambda payment: replace(payment, reference=""), "reference"),
    (lambda payment: replace(payment, payment_date=None), "payment_date"),
    (lambda payment: replace(payment, amount=Decimal("0")), "amount"),
    (lambda payment: replace(payment, clearing_house_code="018"), "clearing_house_code"),
    (lambda payment: replace(payment, transfer_method="TED", transfer_code="00001"), "transfer_method"),
    (lambda payment: replace(payment, ispb="12345678"), "ispb"),
    (lambda payment: replace(payment, bb_conventional_b=True), "bb_conventional_b"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(payment.beneficiary, bank_account=BankAccount("001", "4321", " ", "112233", "7")),
    ), "bank_code"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(payment.beneficiary, bank_account=BankAccount("341", "4321", " ", "ABCDE", "7")),
    ), "account_number"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(
            payment.beneficiary,
            bank_account=replace(
                payment.beneficiary.bank_account,
                account_type="02",
                payment_account_number="00000000000000112233",
            ),
        ),
    ), "account_type"),
    (lambda payment: replace(
        payment,
        beneficiary=replace(
            payment.beneficiary,
            bank_account=replace(payment.beneficiary.bank_account, payment_account_number="00000000000000112233"),
        ),
    ), "payment_account_number"),
])
def test_itau_salary_card_rejects_invalid_account_payment_atomically(remittance, salary_card_payment, change, field):
    original = salary_card_payment.payment
    changed = change(original)
    result = generate(replace(remittance, payments=(ItauSalaryCardPayment(changed),)))

    assert result.content is None
    assert result.errors[0].field == field
    assert result.errors[0].reference == (changed.reference if isinstance(changed, AccountPayment) else None)


def test_itau_salary_card_rejects_a_total_that_does_not_fit_its_trailer(remittance, salary_card_payment):
    excessive = ItauSalaryCardPayment(replace(salary_card_payment.payment, amount=Decimal("1000000000000.00")))

    result = generate(replace(remittance, payments=(excessive,)))

    assert result.content is None
    assert result.errors[0].field == "total"


def test_itau_salary_card_rejects_mixed_payment_types_atomically(remittance, salary_card_payment):
    account, = remittance.payments
    salary = salary_card_payment
    for first, second, reference in ((salary, account, account.reference), (account, salary, salary.payment.reference)):
        result = generate(replace(remittance, payments=(first, second)))

        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)


@pytest.fixture
def invoice():
    return ItauInvoice(
        "FAT-2026-42", date(2026, 12, 20), Decimal("100.00"),
        Decimal("1.00"), Decimal("0.65"), Decimal("1.50"), Decimal("2.00"), Decimal("3.00"),
        Decimal("4.00"), Decimal("5.00"), Decimal("6.00"), Decimal("7.00"), Decimal("8.00"), Decimal("9.00"),
    )


def test_itau_segment_c_writes_the_acbr_invoice_layout(remittance, invoice):
    payment, = remittance.payments
    result = generate(replace(remittance, payments=(ItauInvoicePayment(payment, (invoice,)),)))

    assert result.errors == ()
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2001040 "
    assert a[:13] == b[:13] == c[:13] == "3410001300001"
    assert (a[13], b[13], c[13]) == ("A", "B", "C")
    assert c == (
        "3410001300001C"
        "000000000000100" + " " * 8 + "20122026"
        + "000000000010000"
        + "000000000000065"
        + "000000000000150"
        + "000000000000200"
        + "000000000000300"
        + "000000000000400"
        + "000000000000500"
        + "000000000000600"
        + "000000000000700"
        + "000000000000800"
        + "000000000000900"
        + "FAT-2026-42".ljust(20) + " " * 10
    )
    assert subtotal[17:41] == "000005000000000000015009"
    assert trailer[17:29] == "000001000007"


def test_itau_segment_c_repeats_logical_sequence_and_counts_physical_details(remittance, invoice):
    first, = remittance.payments
    second = replace(first, reference="nf-33", amount=Decimal("1.00"))
    second_invoice = ItauInvoice("FAT-2026-43", date(2026, 12, 20), Decimal("50.00"))
    result = generate(replace(remittance, payments=(ItauInvoicePayment(first, (invoice, second_invoice)), second)))

    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [detail[8:14] for detail in details] == ["00001A", "00001B", "00001C", "00001C", "00002A", "00002B"]
    assert details[3][14:29] == "0" * 15
    assert details[3][45:210] == "000000000005000" + "0" * 150
    assert details[3][210:230] == "FAT-2026-43".ljust(20)
    assert subtotal[17:41] == "000008000000000000015109"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize("changes,field", [
    ({"reference": ""}, "invoice.reference"),
    ({"due_date": None}, "invoice.due_date"),
    ({"nominal_amount": Decimal("0")}, "invoice.nominal_amount"),
    ({"pis": Decimal("0.001")}, "invoice.pis"),
])
def test_itau_segment_c_rejects_invalid_second_invoice_atomically(remittance, invoice, changes, field):
    payment, = remittance.payments
    bad = replace(invoice, **changes)
    result = generate(replace(remittance, payments=(ItauInvoicePayment(payment, (invoice, bad)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, payment.reference)]


def test_itau_segment_c_rejects_non_account_payment(remittance, invoice):
    wrapped = ItauInvoicePayment(None, (invoice,))
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert result.errors[0].field == "payment"


def test_itau_segment_c_rejects_empty_invoice_tuple(remittance):
    payment, = remittance.payments
    result = generate(replace(remittance, payments=(ItauInvoicePayment(payment, ()),)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("invoices", payment.reference)


def test_itau_segment_c_rejects_non_invoice_item(remittance):
    payment, = remittance.payments
    result = generate(replace(remittance, payments=(ItauInvoicePayment(payment, (object(),)),)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("invoices", payment.reference)


def test_itau_segment_c_stays_separate_from_pix(remittance, invoice):
    payment, = remittance.payments
    wrapped = ItauInvoicePayment(payment, (invoice,))
    pix = pix_transfer("a@b.com")
    for first, second in ((wrapped, pix), (pix, wrapped)):
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        reference = second.reference if isinstance(second, PixTransferPayment) else second.payment.reference
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)


@pytest.mark.parametrize("method,form", [("DOC", "03"), ("TED", "41")])
def test_itau_segment_c_preserves_external_account_form(remittance, invoice, method, form):
    payment, = remittance.payments
    wrapped = ItauInvoicePayment(external(payment, method), (invoice,))
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    _, batch, _, _, c, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "040"
    assert c[:14] == "3410001300001C"


@pytest.mark.parametrize(
    "route,form", [("same_holder", "06"), ("same_holder_doc", "07"), ("same_holder_ted", "43")],
)
def test_itau_segment_c_preserves_new_account_forms(remittance, invoice, route, form):
    payment, = remittance.payments
    if route == "same_holder":
        payment = same_holder(payment, remittance.company)
    elif route == "same_holder_doc":
        payment = same_holder(external(payment, "DOC"), remittance.company)
    else:
        payment = same_holder(external(payment, "TED"), remittance.company)

    result = generate(replace(remittance, payments=(ItauInvoicePayment(payment, (invoice,)),)))

    assert result.errors == ()
    _, batch, a, b, c, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "040"
    assert (a[13], b[13], c[13]) == ("A", "B", "C")
    assert (a[8:13], b[8:13], c[8:13]) == ("00001", "00001", "00001")


def test_itau_segment_c_rejects_savings_account(remittance, invoice):
    payment, = remittance.payments
    wrapped = ItauInvoicePayment(itau_savings(payment), (invoice,))

    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("invoices", payment.reference)]


def test_itau_segment_c_checks_physical_limit_before_formatting(remittance, invoice, monkeypatch):
    payment, = remittance.payments
    wrapped = ItauInvoicePayment(payment, (invoice,))

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(itau, "_MAX_DETAIL_RECORDS", 2, raising=False)
    monkeypatch.setattr(itau, "_company_fields", unexpected_company_fields)
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", payment.reference)


def external(payment, method):
    beneficiary = replace(payment.beneficiary, bank_account=BankAccount("001", "321", "X", "1234567890", "1"))
    return replace(payment, beneficiary=beneficiary, transfer_method=method,
                   transfer_code="00005" if method == "TED" else "07")


def itau_savings(payment):
    account = replace(payment.beneficiary.bank_account, account_type="03")
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))


def same_holder(payment, company):
    return replace(payment, beneficiary=replace(payment.beneficiary, tax_id=company.tax_id))


def ted_by_ispb(payment, ispb="01234567"):
    """TED para corretora: a câmara 888 identifica a rota ISPB do SISPAG."""
    return replace(external(payment, "TED"), clearing_house_code="888", ispb=ispb)


def pix_transfer(key, document="01234567890"):
    return PixTransferPayment(IdentifiedParty("José", document), date(2026, 12, 18),
                              Decimal("150.09"), "nf-32", key)


@pytest.fixture
def pix_banking_transfer():
    account = BankAccount("001", "321", "X", "1234567890", "1", account_type="01")
    beneficiary = Beneficiary("Loja Azul", "98765432000101", account)
    return PixTransferPayment(
        beneficiary, date(2026, 12, 18), Decimal("150.09"), "pix-b05", None,
        message="Mensagem B05", pix_txid="B05TXID",
    )


@pytest.mark.parametrize("key,document,code", [
    ("+5511991234567", "01234567890", "01"),
    ("Loja@example.com", "01234567890", "02"),
    ("01234567890", "01234567890", "03"),
    ("98765432000101", "98765432000101", "03"),
    ("A1B2C3D4-1234-5678-90AB-0123456789Ab", "01234567890", "04"),
])
def test_itau_pix_transfer_key_layout(remittance, key, document, code):
    first = pix_transfer(key, document)
    second = replace(first, message="Lote 123", reference="ab-02", amount=Decimal("0.01"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in records)
    _, batch, a1, b1, a2, b2, subtotal, trailer = records
    assert batch[:17] == "34100011C2045040 "
    assert a1[:43] == "3410001300001A00000900000000 000000000000  "
    assert a1[43:134] == ("JOSE".ljust(30) + "nf-32".ljust(20) + "18122026REA"
                          + "000000000400000" + "000000000015009")
    assert a1[203:217] == document.zfill(14)
    registration = ("1" if len(document) == 11 else "2") + document.zfill(14)
    assert b1 == ("3410001300001B" + code + " " + registration + " " * 95
                  + key.lower().ljust(100) + " " * 13)
    assert a2[8:14] == "00002A" and b2[8:14] == "00002B"
    assert b2[32:127] == " " * 30 + "Lote 123".ljust(65)
    assert subtotal[17:41] == "000006000000000000015010"
    assert trailer[17:29] == "000001000008"


def test_itau_pix_banking_data_writes_acbr_b05(pix_banking_transfer, remittance):
    second = replace(pix_banking_transfer, amount=Decimal("0.01"), reference="pix-b05-2", pix_txid=None, message="")

    result = generate(replace(remittance, payments=(pix_banking_transfer, second)))

    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(record) == 240 for record in (header, batch, a1, b1, a2, b2, subtotal, trailer))
    assert batch[:17] == "34100011C2045040 "
    assert a1[17:20] == "009"
    assert a1[20:43] == "00100321 001234567890X1"
    assert a1[104:119] == "000000000100000"
    assert b1[:17] == "3410001300001B05 "
    assert b1[17:32] == "298765432000101"
    assert b1[32:62] == "B05TXID".ljust(30)
    assert b1[62:127] == "Mensagem B05".ljust(65)
    assert b1[127:227] == " " * 100 and b1[227:] == " " * 13
    assert a2[8:14] == "00002A" and b2[8:14] == "00002B"
    assert a2[104:119] == "000000000100000"
    assert b2[17:32] == "298765432000101"
    assert b2[32:127] == " " * 95
    assert subtotal[17:41] == "000006000000000000015010"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize(("account_type", "payment_account_number", "account"), [
    ("02", "12345678901234567890", "00112345678901234567890"),
    ("03", None, "00100321 001234567890X1"),
])
def test_itau_pix_banking_data_writes_payment_and_savings_accounts(
    pix_banking_transfer, remittance, account_type, payment_account_number, account,
):
    bank_account = replace(
        pix_banking_transfer.beneficiary.bank_account,
        account_type=account_type, payment_account_number=payment_account_number,
    )
    if account_type == "02":
        bank_account = replace(bank_account, branch_digit=" ", account_number="", account_digit=" ")
    payment = replace(
        pix_banking_transfer,
        beneficiary=replace(pix_banking_transfer.beneficiary, bank_account=bank_account),
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, _, detail, b05, _, _ = result.content.decode("ascii").splitlines()
    assert detail[17:20] == "009" and detail[20:43] == account
    assert detail[104:119] == "00000000" + ("PG" if account_type == "02" else "03") + "00000"
    assert detail[224:229] == ("00321" if account_type == "02" else " " * 5)
    assert b05[13:17] == "B05 " and b05[17:32] == "298765432000101"
    assert b05[32:127] == "B05TXID".ljust(30) + "Mensagem B05".ljust(65)
    assert b05[127:] == " " * 113


@pytest.mark.parametrize("payment_changes,account_changes,field", [
    ({"beneficiary": IdentifiedParty("Sem conta", "01234567890")}, {}, "beneficiary"),
    ({"beneficiary": Beneficiary("Sem conta", "01234567890", None)}, {}, "bank_account"),
    ({}, {"account_type": None}, "account_type"),
    ({}, {"account_type": "PG"}, "account_type"),
    ({}, {"account_type": "02"}, "payment_account_number"),
    ({"ispb": "12345678"}, {}, "ispb"),
    ({}, {"bank_code": "000"}, "bank_code"),
    ({"pix_txid": "X" * 31}, {}, "pix_txid"),
    ({"message": "X" * 66}, {}, "message"),
])
def test_itau_pix_banking_data_rejects_invalid_second_item_atomically(
    pix_banking_transfer, remittance, payment_changes, account_changes, field,
):
    default_beneficiary = replace(
        pix_banking_transfer.beneficiary,
        bank_account=replace(pix_banking_transfer.beneficiary.bank_account, **account_changes),
    )
    beneficiary = payment_changes.get("beneficiary", default_beneficiary)
    changes = {name: value for name, value in payment_changes.items() if name != "beneficiary"}
    bad = replace(pix_banking_transfer, reference="b05-invalido", beneficiary=beneficiary, **changes)

    result = generate(replace(remittance, payments=(pix_banking_transfer, bad)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "b05-invalido")]


@pytest.mark.parametrize(("account_type", "payment_account_number", "field"), [
    ("02", "1234567890123456789", "payment_account_number"),
    ("02", "1234567890123456789A", "payment_account_number"),
    ("02", "123456789012345678901", "payment_account_number"),
    ("01", "12345678901234567890", "payment_account_number"),
    ("03", "12345678901234567890", "payment_account_number"),
])
def test_itau_pix_banking_data_rejects_incompatible_payment_account_number_atomically(
    pix_banking_transfer, remittance, account_type, payment_account_number, field,
):
    bank_account = replace(
        pix_banking_transfer.beneficiary.bank_account,
        account_type=account_type, payment_account_number=payment_account_number,
    )
    invalid = replace(
        pix_banking_transfer,
        reference="b05-conta-invalida",
        beneficiary=replace(pix_banking_transfer.beneficiary, bank_account=bank_account),
    )

    result = generate(replace(remittance, payments=(pix_banking_transfer, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "b05-conta-invalida")]


def test_itau_pix_banking_data_rejects_empty_key(pix_banking_transfer, remittance):
    result = generate(replace(remittance, payments=(replace(pix_banking_transfer, pix_key=""),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("pix_key", "pix-b05")]


def test_itau_pix_transfer_with_bank_account_for_dict_validation(remittance):
    item = replace(pix_transfer("a@b.com"), beneficiary=remittance.payments[0].beneficiary)
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode().splitlines()[2][17:43] == "00934104321 000000112233 7"


@pytest.mark.parametrize("first_digit,last_digit,expected", [("7", "0", "70"), ("0", "7", "07"), (" ", "0", " 0")])
def test_pix_external_account_preserves_dac_for_dict(remittance, first_digit, last_digit, expected):
    account = BankAccount("001", "123", first_digit, "456", last_digit)
    payee = replace(remittance.payments[0].beneficiary, bank_account=account)
    pix = replace(pix_transfer("a@b.com"), beneficiary=payee)
    result = generate(replace(remittance, payments=(pix,)))
    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][41:43] == expected


def test_ted_keeps_acbr_dac_rule_when_external_account_digit_is_zero(remittance):
    payment = external(remittance.payments[0], "TED")
    account = replace(payment.beneficiary.bank_account, branch_digit="7", account_digit="0")
    item = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][41:43] == " 0"


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "pix.example.com/abc"}, "pix_key"),
    ({"pix_key": "x" * 72 + "@a.com"}, "pix_key"),
    ({"pix_key": "98765432100"}, "pix_key"),
    ({"message": "x" * 66}, "message"),
    ({"message": "texto\r\n"}, "message"),
    ({"pix_txid": "Ref123"}, "pix_txid"),
    ({"beneficiary": None}, "beneficiary"),
    ({"amount": Decimal("0")}, "amount"),
])
def test_itau_pix_transfer_invalid_second_payment(remittance, changes, field):
    first = pix_transfer("a@b.com")
    bad = replace(first, reference="erro", **changes)
    result = generate(replace(remittance, payments=(first, bad)))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, "erro")]


def test_itau_pix_transfer_requires_separate_batch(remittance):
    pix = pix_transfer("a@b.com")
    account = replace(remittance.payments[0], reference="conta")
    for first, second in ((pix, account), (account, pix)):
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        assert [(e.field, e.reference) for e in result.errors] == [("payments", second.reference)]


def test_records_match_the_itau_acbr_account_payment_layout(remittance):
    first = remittance.payments[0]
    second = replace(first, reference="nf-33", amount=Decimal("5.92"),
                     beneficiary=replace(first.beneficiary, tax_id="98765432000101"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 8
    header, batch, a1, b1, a2, b2, subtotal, trailer = records
    company = ("201234567000189" + " " * 20 + "01234 000000078901 5" + "COMERCIO CEARA".ljust(30))
    assert header == ("34100000" + " " * 6 + "081" + company + "BANCO ITAU S.A.".ljust(40)
                      + "110122026090302" + "0" * 14 + " " * 69)
    assert batch == ("34100011C2001040 " + company + " " * 70 + "00000" + " " * 35 + "0" * 8 + " " * 20)
    assert a1 == ("3410001300001A00000034104321 000000112233 7" + "JOSE".ljust(30) + "nf-32".ljust(20)
                  + "18122026REA" + "0" * 15 + "000000000015009" + " " * 20 + "0" * 23 + " " * 20
                  + "00000000001234567890" + " " * 12 + "0" + " " * 10)
    assert b1 == ("3410001300001B   100001234567890" + " " * 30 + "00000" + " " * 50 + "0" * 8 + " " * 115)
    assert a2[:14] == "3410001300002A"
    assert b2[:32] == "3410001300002B   298765432000101"
    assert subtotal == "34100015" + " " * 9 + "000006000000000000015601" + "0" * 18 + " " * 181
    assert trailer == "34199999" + " " * 9 + "000001000008" + " " * 211


@pytest.mark.parametrize("method,form,purpose", [("TED", "41", "  00005"), ("DOC", "03", "07     ")])
def test_external_current_account_transfers(remittance, method, form, purpose):
    item = external(remittance.payments[0], method)
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "20" + form + "040"
    assert detail[17:43] == "00000100321 001234567890X1"
    assert detail[217:224] == purpose
    assert identification[8:14] == "00001B"


@pytest.mark.parametrize("ispb", ["01234567", "00000000"])
def test_itau_ted_broker_by_ispb_writes_888_and_segment_a_ispb(remittance, ispb):
    result = generate(replace(remittance, payments=(ted_by_ispb(remittance.payments[0], ispb),)))

    assert result.errors == ()
    _, batch, detail, complement, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2041040"
    assert detail[17:20] == "888"
    assert detail[20:43] == "00100321 001234567890X1"
    assert detail[104:112] == ispb
    assert detail[112:119] == "0" * 7
    assert detail[217:224] == "  00005"
    assert complement[232:240] == " " * 8


def test_itau_ted_broker_by_ispb_keeps_same_holder_form_43(remittance):
    item = same_holder(ted_by_ispb(remittance.payments[0]), remittance.company)
    result = generate(replace(remittance, payments=(item,)))

    assert result.errors == ()
    _, batch, detail, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2043040"
    assert detail[17:20] == "888"
    assert detail[104:119] == "01234567" + "0" * 7


@pytest.mark.parametrize(("payment_changes", "account_changes", "field"), [
    ({"transfer_method": None}, {}, "transfer_method"),
    ({"clearing_house_code": "018"}, {}, "clearing_house_code"),
    ({"ispb": None}, {}, "ispb"),
    ({"ispb": "0123456"}, {}, "ispb"),
    ({"ispb": "0123456A"}, {}, "ispb"),
    ({"transfer_code": "0000"}, {}, "transfer_code"),
    ({}, {"account_type": "03"}, "account_type"),
    ({}, {"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_itau_ted_broker_by_ispb_rejects_invalid_route_atomically(remittance, payment_changes, account_changes, field):
    payment = ted_by_ispb(remittance.payments[0])
    account = replace(payment.beneficiary.bank_account, **account_changes)
    invalid = replace(payment, reference="TED-ISPB-INVALID", beneficiary=replace(payment.beneficiary, bank_account=account),
                      **payment_changes)
    result = generate(replace(remittance, payments=(payment, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "TED-ISPB-INVALID")]


def test_itau_savings_account_uses_form_05(remittance):
    payment, = remittance.payments
    result = generate(replace(remittance, payments=(itau_savings(payment),)))

    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2005040"
    assert detail[17:43] == "00034104321 000000112233 7"
    assert identification[:17] == "3410001300001B   "


def test_itau_same_holder_internal_current_account_uses_form_06(remittance):
    payment, = remittance.payments
    result = generate(replace(remittance, payments=(same_holder(payment, remittance.company),)))

    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2006040"
    assert detail[17:43] == "00034104321 000000112233 7"
    assert identification[17:32] == "201234567000189"


def test_itau_same_holder_external_ted_uses_form_43(remittance):
    payment, = remittance.payments
    item = same_holder(external(payment, "TED"), remittance.company)
    result = generate(replace(remittance, payments=(item,)))

    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2043040"
    assert detail[17:43] == "00000100321 001234567890X1"
    assert detail[217:224] == "  00005"
    assert identification[17:32] == "201234567000189"


@pytest.mark.parametrize("route,field", [
    ("external_savings", "account_type"),
    ("same_holder_without_compe", "bank_code"),
    ("payment_account_number", "payment_account_number"),
    ("payment_account", "account_type"),
    ("ispb", "ispb"),
])
def test_itau_conventional_account_rejects_data_without_a_supported_route(remittance, route, field):
    payment, = remittance.payments
    if route == "external_savings":
        payment = external(payment, "TED")
        account = replace(payment.beneficiary.bank_account, account_type="03")
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    elif route == "same_holder_without_compe":
        payment = same_holder(external(payment, "TED"), remittance.company)
        account = replace(payment.beneficiary.bank_account, bank_code="000")
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    elif route == "payment_account_number":
        account = replace(payment.beneficiary.bank_account, payment_account_number="12345678901234567890")
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    elif route == "payment_account":
        account = replace(payment.beneficiary.bank_account, account_type="02")
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    else:
        payment = replace(payment, ispb="12345678")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, payment.reference)]


@pytest.mark.parametrize("method,changes,field", [
    (None, {"amount": Decimal("0.001")}, "amount"),
    (None, {"reference": "a" * 21}, "reference"),
    (None, {"clearing_house_code": "009"}, "clearing_house_code"),
    (None, {"transfer_code": "07"}, "transfer_code"),
    (None, {"transfer_method": "TED"}, "transfer_method"),
    ("TED", {"clearing_house_code": "018"}, "clearing_house_code"),
    ("DOC", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("DOC", {"transfer_code": "7"}, "transfer_code"),
    ("TED", {"transfer_code": "123456"}, "transfer_code"),
    ("TED", {"transfer_method": None}, "transfer_method"),
])
def test_invalid_payment_rejects_the_whole_file(remittance, method, changes, field):
    first = remittance.payments[0]
    if method:
        first = external(first, method)
    invalid = replace(replace(first, reference="nf-34"), **changes)
    result = generate(replace(remittance, payments=(first, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


@pytest.mark.parametrize("first,second", [(None, "TED"), ("DOC", "TED")])
def test_each_batch_has_one_modality(remittance, first, second):
    original = remittance.payments[0]
    first = external(original, first) if first else original
    second = replace(external(original, second), reference="nf-35")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("transfer_method", "nf-35")


def test_invalid_envelope_is_rejected(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, company=None), "company"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=False), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 100000), "payments"),
        (replace(remittance, payments=(object(),)), "payments"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="104"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field


def test_rejects_overflow_of_the_batch_amount(remittance):
    item = replace(remittance.payments[0], amount=Decimal("9999999999999.99"))
    result = generate(replace(remittance, payments=(item,) * 1001))
    assert result.content is None
    assert result.errors[0].field == "total"


def test_company_can_supply_its_dac_in_the_combined_field(remittance):
    account = replace(remittance.company.bank_account, account_digit=" ", branch_account_digit="9")
    company = replace(remittance.company, bank_account=account)
    result = generate(replace(remittance, company=company))
    assert result.errors == ()
    header, batch, *_ = result.content.decode("ascii").splitlines()
    assert header[70:72] == batch[70:72] == " 9"


@pytest.mark.parametrize("changes,field", [
    ({"account_number": "1234567"}, "account_number"),
    ({"branch_number": "12345"}, "branch_number"),
    ({"branch_digit": "1"}, "branch_digit"),
    ({"account_digit": "X"}, "account_digit"),
    ({"branch_account_digit": "2"}, "branch_account_digit"),
])
def test_invalid_internal_account_returns_the_payment_reference(remittance, changes, field):
    item = remittance.payments[0]
    account = replace(item.beneficiary.bank_account, **changes)
    invalid = replace(item, beneficiary=replace(item.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(invalid,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, item.reference)


def test_itau_same_holder_doc_uses_form_07(remittance):
    item = remittance.payments[0]
    payment = same_holder(external(item, "DOC"), remittance.company)
    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, detail, identification, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2007040"
    assert detail[17:43] == "00000100321 001234567890X1"
    assert detail[217:224] == "07     "
    assert identification[17:32] == "201234567000189"


@pytest.fixture
def boleto():
    return BoletoPayment(
        "34196166700000123451101234567880057123457000", "Ótica Sul", date(2026, 12, 20),
        Decimal("123.45"), Decimal("1.50"), Decimal("0.75"), date(2026, 12, 19), Decimal("122.70"),
        "nf-It01", "", IdentifiedParty("Comércio", "12345678000195"), IdentifiedParty("José", "01234567890"),
    )


@pytest.mark.parametrize("bank,form", [("341", "30"), ("237", "31")])
def test_boleto_uses_itau_j_and_repeats_sequence_on_j52(remittance, boleto, bank, form):
    boleto = replace(boleto, barcode=bank + boleto.barcode[3:])
    second = replace(boleto, sacador_avalista=IdentifiedParty("Garantía", "11222333000181"))
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.errors == ()
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in lines] == [240] * 8
    _, batch, j, j52, j2, j52b, subtotal, trailer = lines
    assert batch[:17] == "34100011C20" + form + "030 "
    assert j == ("3410001300001J000" + boleto.barcode + "OTICA SUL".ljust(30) + "20122026"
                 + "000000000012345000000000000150000000000000075" + "19122026"
                 + "000000000012270" + "0" * 15 + "nf-It01".ljust(20) + " " * 38)
    assert j52 == ("3410001300001J00052" + "2" + "12345678000195".zfill(15) + "COMERCIO".ljust(40)
                   + "1" + "01234567890".zfill(15) + "JOSE".ljust(40) + "0" * 16 + " " * 93)
    assert j2[8:14] == "00002J"
    assert j52b[8:19] == "00002J00052"
    assert j52b[131:] == "2" + "11222333000181".zfill(15) + "GARANTIA".ljust(40) + " " * 53
    assert subtotal[17:] == "000006000000000000024540" + "0" * 18 + " " * 181
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("key,txid", [
    ("a@empresa.br", None), ("pix.example.br/cob/AbC", "Aa" * 16),
    ("+5511991234567", None), ("01234567000189", None), ("01234567890", None),
    ("334BA431-F17C-4cad-bbce-fe7ea5a7ea20", None), ("Cobranca+Pix@Filial.empresa.br", None),
])
def test_qr_itau_77_plus_32_and_zero_barcode(remittance, boleto, key, txid):
    item = replace(boleto, barcode="", pix_key=key, pix_txid=txid)
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    _, batch, j, j52, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2047030"
    assert j[17:61] == "0" * 44
    assert j52[:19] == "3410001300001J00052"
    assert j52[131:] == key.ljust(77) + (txid or "").ljust(32)


@pytest.mark.parametrize("file_layout,key", [("081", "a@empresa.br"), ("080", "pix.example.br/cob/AbC")])
def test_qr_itau_j52_accepts_alphanumeric_cnpj_for_both_parties(remittance, boleto, file_layout, key):
    payer = replace(boleto.payer, tax_id="12ABC34501DE35")
    beneficiary = replace(boleto.beneficiary, tax_id="12DEF34501AB35")
    item = replace(boleto, barcode="", pix_key=key, payer=payer, beneficiary=beneficiary)

    result = ItauPagForGenerator().generate(replace(remittance, payments=(item,)), file_layout=file_layout)

    assert result.errors == ()
    _, _, _, j52, *_ = result.content.decode("ascii").splitlines()
    assert j52[19:35] == "20" + payer.tax_id
    assert j52[75:91] == "20" + beneficiary.tax_id
    assert j52[131:208] == key.ljust(77)


@pytest.fixture
def concession():
    return ConcessionPayment("84610000000362700060002000102000000457986595", "Agua Sul", date(2026, 12, 20),
                             date(2026, 12, 19), Decimal("36.27"), "fat-a")


def test_concession_optical_and_typed_codes_in_48_columns(remittance, concession):
    typed = "846100000005362700060001200010200000004579865959"
    result = generate(replace(remittance, payments=(concession, replace(concession, barcode=typed))))
    assert result.errors == ()
    _, batch, optical, line, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch == ("34100011C2013030 201234567000189" + " " * 20
                     + "01234 000000078901 5COMERCIO CEARA".ljust(50)
                     + " " * 70 + "00000" + " " * 35 + "0" * 8 + " " * 20)
    assert optical == ("3410001300001O000" + concession.barcode + " " * 4 + "Agua Sul".ljust(30)
                       + "20122026REA" + "0" * 15 + "00000000000362719122026" + "0" * 15
                       + "   000000000   " + "fat-a".ljust(20) + " " * 21 + "0" * 25)
    assert line[:65] == "3410001300002O000" + typed
    assert subtotal[17:] == "000004000000000000007254" + "0" * 15 + " " * 184
    assert trailer[17:29] == "000001000006"


@pytest.fixture
def municipal_tax():
    return MunicipalTaxPayment(
        "81640000000362700060002000102000000457986595", "Empresa Sul",
        date(2026, 12, 20), date(2026, 12, 19), Decimal("36.27"), "iptu-1",
    )


@pytest.mark.parametrize("optical,typed", [
    ("81640000000362700060002000102000000457986595", "816400000005362700060001200010200000004579865959"),
    ("81810000000362700060002000102000000457986695", "818100000006362700060005200010200005004579866958"),
    ("81830000000362700060002000102000000457986595", "818300000000362700060005200010200005004579865951"),
])
def test_municipal_o_layout_preserves_optical_and_typed_codes(remittance, municipal_tax, optical, typed):
    payments = (replace(municipal_tax, barcode=optical), replace(municipal_tax, barcode=typed))
    result = generate(replace(remittance, payments=payments))
    assert result.errors == ()
    header, batch, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[14:17] == "081"
    assert batch[:17] == "34100011C2219030 "
    assert batch[222:230] == " " * 8
    fields = ("Empresa Sul".ljust(30) + "20122026REA" + "0" * 15
              + "00000000000362719122026" + "0" * 15 + "   000000000   "
              + "iptu-1".ljust(20) + " " * 46)
    assert first == "3410001300001O000" + optical + " " * 4 + fields
    assert second == "3410001300002O000" + typed + fields
    assert subtotal == "34100015" + " " * 9 + "000004000000000000007254" + "0" * 15 + " " * 184
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "84610000000362700060002000102000000457986595"}, "barcode"),
    ({"barcode": "81740000000362700060002000102000000457986595"}, "barcode"),
    ({"barcode": "81940000000362700060002000102000000457986595"}, "barcode"),
    ({"barcode": "81650000000362700060002000102000000457986595"}, "barcode"),
    ({"barcode": "816400000006362700060001200010200000004579865959"}, "barcode"),
    ({"barcode": "818100000007362700060005200010200005004579866958"}, "barcode"),
    ({"barcode": "816" + "A" * 41}, "barcode"),
    ({"barcode": "816"}, "barcode"),
    ({"payment_amount": Decimal("36.28")}, "barcode"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payer_reference": " "}, "payer_reference"),
    ({"taxpayer_name": " "}, "taxpayer_name"),
    ({"due_date": None}, "due_date"),
    ({"payment_date": None}, "payment_date"),
])
def test_municipal_rejects_invalid_second_payment_atomically(remittance, municipal_tax, changes, field):
    second = replace(municipal_tax, **({"payer_reference": "iptu-2"} | changes))
    result = generate(replace(remittance, payments=(municipal_tax, second)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, second.payer_reference)


def test_municipal_requires_separate_batch_from_concession(remittance, municipal_tax, concession):
    for first, second in [(municipal_tax, concession), (concession, municipal_tax)]:
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("payments", second.payer_reference)


@pytest.fixture
def gnre():
    return pagfor.GnrePayment(
        "85620000000362700000000000000000000000000000", "Empresa Sul",
        date(2026, 12, 20), date(2026, 12, 19), Decimal("36.27"), "gnre-1", "SP", "10009.9", "12345",
    )


def test_gnre_writes_sp_invoice_and_tax_batch(remittance, gnre):
    # Detecta regressão da forma 91, da NF especial e do trailer O de 15 posições.
    result = generate(replace(remittance, payments=(gnre,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[14:17] == "081"
    assert batch == ("34100011C2291030 201234567000189" + " " * 20
                     + "01234 000000078901 5COMERCIO CEARA".ljust(50)
                     + " " * 70 + "00000" + " " * 35 + "0" * 8 + " " * 20)
    assert detail == (
        "3410001300001O000" + gnre.barcode + " " * 4 + "Empresa Sul".ljust(30)
        + "20122026REA" + "0" * 15 + "00000000000362719122026" + "0" * 15
        + "   000012345   " + "gnre-1".ljust(20) + " " * 46
    )
    assert subtotal == "34100015" + " " * 9 + "000003000000000000003627" + "0" * 15 + " " * 184
    assert trailer[17:29] == "000001000005"


def test_gnre_preserves_48_digit_line_and_zeroes_non_special_invoice(remittance, gnre):
    # Detecta normalização indevida da linha digitável e vazamento de nota fora da exceção SP.
    typed = "856200000003362700000007000000000000000000000000"
    ordinary = replace(gnre, barcode=typed, payer_reference="gnre-2", state="CE", revenue_code="100099", invoice_number="")

    result = generate(replace(remittance, payments=(ordinary,)))

    assert result.errors == ()
    _, batch, detail, subtotal, _ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "34100011C2291030 "
    assert detail[:65] == "3410001300001O000" + typed
    assert detail[162:171] == "0" * 9
    assert subtotal[41:56] == "0" * 15


@pytest.mark.parametrize("changes,field", [
    ({"state": "S"}, "state"),
    ({"state": "1P"}, "state"),
    ({"revenue_code": "10009"}, "revenue_code"),
    ({"revenue_code": "10009.1"}, "invoice_number"),
    ({"invoice_number": ""}, "invoice_number"),
    ({"invoice_number": "A"}, "invoice_number"),
    ({"invoice_number": "1" * 10}, "invoice_number"),
    ({"revenue_code": "100099", "invoice_number": ""}, "invoice_number"),
    ({"state": "CE", "revenue_code": "100099", "invoice_number": "1"}, "invoice_number"),
    ({"barcode": "85620000000362700000000000000000000000000001"}, "barcode"),
    ({"payment_amount": Decimal("36.28")}, "barcode"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"taxpayer_name": " "}, "taxpayer_name"),
    ({"payer_reference": " "}, "payer_reference"),
    ({"due_date": None}, "due_date"),
    ({"payment_date": None}, "payment_date"),
])
def test_gnre_rejects_invalid_second_payment_atomically(remittance, gnre, changes, field):
    # Detecta diagnóstico sem referência e geração parcial quando o segundo GNRE é inválido.
    second = replace(gnre, **({"payer_reference": "gnre-2"} | changes))

    result = generate(replace(remittance, payments=(gnre, second)))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, second.payer_reference)


def test_gnre_requires_separate_batch_from_other_segment_o_payments(remittance, gnre, municipal_tax, concession):
    # Detecta lote heterogêneo aceito entre as formas O 13, 19 e 91.
    for first, second in [(gnre, municipal_tax), (municipal_tax, gnre), (gnre, concession), (concession, gnre)]:
        result = generate(replace(remittance, payments=(first, second)))

        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("payments", second.payer_reference)


@pytest.mark.parametrize("kind,changes,field", [
    ("boleto", {"barcode": "123"}, "barcode"),
    ("boleto", {"barcode": "3418" + "0" * 40}, "barcode"),
    ("boleto", {"pix_txid": "tx"}, "pix_key"),
    ("boleto", {"our_number": "123"}, "our_number"),
    ("boleto", {"beneficiary": IdentifiedParty("X", "0" * 14)}, "beneficiary.tax_id"),
    ("pix", {"pix_key": "https://pix.example.br/cob/1"}, "pix_key"),
    ("pix", {"pix_key": "+12"}, "pix_key"),
    ("pix", {"pix_key": "+551199123456"}, "pix_key"),
    ("pix", {"pix_key": "a@local"}, "pix_key"),
    ("pix", {"pix_key": "a@empresa.123"}, "pix_key"),
    ("pix", {"pix_key": "a..b@empresa.br"}, "pix_key"),
    ("pix", {"pix_key": "AB123456000189"}, "pix_key"),
    ("pix", {"pix_key": "pix.example.br/" + "a" * 63}, "pix_key"),
    ("pix", {"pix_txid": "a" * 33}, "pix_txid"),
    ("pix", {"barcode": "3419" + "1" * 40}, "barcode"),
    ("pix", {"sacador_avalista": IdentifiedParty("X", "12345678901")}, "sacador_avalista"),
    ("concession", {"barcode": "8" * 47}, "barcode"),
    ("concession", {"barcode": "1" * 44}, "barcode"),
    ("concession", {"our_number": "123"}, "our_number"),
])
def test_collection_errors_are_atomic(remittance, boleto, concession, kind, changes, field):
    first = {"boleto": boleto, "pix": replace(boleto, barcode="", pix_key="A@test.com"),
             "concession": concession}[kind]
    second = replace(first, payer_reference="Bloco-2", **changes)
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "Bloco-2")


def test_rejects_mixed_payment_types_and_boleto_forms(remittance, boleto, concession):
    account, = remittance.payments
    other = replace(boleto, barcode="237" + boleto.barcode[3:])
    for first, second, field, reference in [
        (boleto, concession, "payments", concession.payer_reference),
        (concession, account, "payments", account.reference),
        (account, boleto, "payments", boleto.payer_reference),
        (boleto, other, "barcode", other.payer_reference),
    ]:
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == (field, reference)
