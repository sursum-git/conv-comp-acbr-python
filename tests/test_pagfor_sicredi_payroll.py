from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, IdentifiedParty, PaymentRemittance


@pytest.fixture
def payroll_remittance():
    company = Company(
        "Comércio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42",
    )
    beneficiary = Beneficiary(
        "José", "01234567890", BankAccount("748", "4321", "5", "123", "8", "X"),
    )
    payment = AccountPayment(
        beneficiary, date(2026, 12, 15), Decimal("19.95"), "FOLHA-2026-12-000001", "000",
    )
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def payroll(remittance):
    return pagfor.SicrediPagForGenerator().generate_payroll(remittance)


def test_sicredi_payroll_serializes_official_082_042_profile(payroll_remittance):
    result = payroll(payroll_remittance)

    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(record) for record in records] == [240] * 6
    header, batch, a, b, subtotal, trailer = records
    assert header[163:166] == "082"
    assert header[32:39] == "0a42   "
    assert header[39:52] == " " * 13
    assert batch[:17] == "74800011C3001042 "
    assert batch[32:39] == "0a42   "
    assert batch[39:52] == " " * 13
    assert a[13:17] == "A000"
    assert a[17:20] == "000"
    assert a[20:23] == "748"
    assert a[73:93] == "FOLHA-2026-12-000001"
    assert a[93:101] == "15122026"
    assert a[101:104] == "BRL"
    assert a[104:119] == "0" * 15
    assert a[119:134] == "000000000001995"
    assert a[134:154] == " " * 20
    assert a[154:177] == "0" * 23
    assert a[177:229] == " " * 52
    assert a[229:240] == " " * 11
    assert b[13:17] == "B   "
    assert b[17] == "1"
    assert b[18:32] == "00001234567890"
    assert b[32:62] == " " * 30
    assert b[62:67] == "00000"
    assert b[67:117] == " " * 50
    assert b[117:125] == "00000000"
    assert b[125:127] == " " * 2
    assert b[127:210] == "0" * 83
    assert b[210:225] == " " * 15
    assert b[225] == " "
    assert b[226:232] == "000000"
    assert b[232:240] == "00000000"
    assert subtotal[17:23] == "000004"
    assert subtotal[23:41] == "000000000000001995"
    assert subtotal[41:59] == "0" * 18
    assert subtotal[59:65] == " " * 6
    assert trailer[17:23] == "000001"
    assert trailer[23:29] == "000006"
    assert trailer[29:35] == "000000"


def test_sicredi_payroll_sequences_and_totals_each_employee(payroll_remittance):
    first = payroll_remittance.payments[0]
    second = replace(first, reference="FOLHA-2", amount=Decimal("25.00"))
    result = payroll(replace(payroll_remittance, payments=(first, second)))

    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in records[2:6]] == ["00001A", "00002B", "00003A", "00004B"]
    assert records[6][17:23] == "000006"
    assert records[6][23:41] == "000000000000004495"
    assert records[7][23:29] == "000008"


def test_sicredi_payroll_cancellation_changes_only_segment_a_command(payroll_remittance):
    inclusion = payroll(payroll_remittance)
    cancellation = pagfor.SicrediPagForGenerator().generate_payroll_cancellation(
        replace(payroll_remittance, sequence=79),
    )

    assert inclusion.errors == cancellation.errors == ()
    inclusion_records = inclusion.content.decode("ascii").splitlines()
    cancellation_records = cancellation.content.decode("ascii").splitlines()
    assert cancellation_records[0][157:163] == "000079"
    assert cancellation_records[1] == inclusion_records[1]
    assert cancellation_records[2][13:17] == "A999"
    assert cancellation_records[2][:14] == inclusion_records[2][:14]
    assert cancellation_records[2][17:] == inclusion_records[2][17:]
    assert cancellation_records[3] == inclusion_records[3]
    assert cancellation_records[4:] == inclusion_records[4:]


def test_sicredi_payroll_reference_is_optional_but_unique_in_a_file(payroll_remittance):
    first = replace(payroll_remittance.payments[0], reference="")
    assert payroll(replace(payroll_remittance, payments=(first, first))).errors == ()

    repeated = replace(first, reference="EMP-1")
    result = payroll(replace(payroll_remittance, payments=(repeated, repeated)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("reference", "EMP-1")]


@pytest.mark.parametrize(("replacement", "field"), [
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, bank_code="341"),
    )), "bank_code"),
    (lambda payment: replace(payment, transfer_method="TED"), "transfer_method"),
    (lambda payment: replace(payment, clearing_house_code="018"), "clearing_house_code"),
    (lambda payment: replace(payment, transfer_code="00001"), "transfer_code"),
    (lambda payment: replace(payment, ispb="12345678"), "ispb"),
    (lambda payment: replace(payment, bb_conventional_b=True), "bb_conventional_b"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type="02"),
    )), "account_type"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type="03"),
    )), "account_type"),
    (lambda payment: replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, payment_account_number="123"),
    )), "payment_account_number"),
    (lambda payment: replace(payment, beneficiary=IdentifiedParty("José", "01234567890")), "beneficiary"),
    (lambda payment: replace(payment, beneficiary=replace(payment.beneficiary, tax_id="12345678000195")), "tax_id"),
    (lambda payment: replace(payment, beneficiary=replace(payment.beneficiary, tax_id="0123456789")), "tax_id"),
    (lambda payment: replace(payment, reference="x" * 21), "reference"),
    (lambda payment: replace(payment, reference=" EMP-1"), "reference"),
    (lambda payment: replace(payment, reference="0" * 20), "reference"),
])
def test_sicredi_payroll_rejects_non_salary_payment_shapes(payroll_remittance, replacement, field):
    payment = replacement(payroll_remittance.payments[0])
    result = payroll(replace(payroll_remittance, payments=(payment,)))

    assert result.content is None
    assert [error.field for error in result.errors] == [field]


@pytest.mark.parametrize(("company", "field"), [
    (lambda source: replace(source, agreement_code=""), "agreement_code"),
    (lambda source: replace(source, agreement_code="x" * 8), "agreement_code"),
    (lambda source: replace(source, bank_account=replace(source.bank_account, bank_code="001")), "bank_code"),
    (lambda source: replace(source, bank_account=replace(source.bank_account, branch_number="0")), "branch_number"),
])
def test_sicredi_payroll_requires_identifiable_company_data(payroll_remittance, company, field):
    result = payroll(replace(payroll_remittance, company=company(payroll_remittance.company)))

    assert result.content is None
    assert [error.field for error in result.errors] == [field]


def test_sicredi_payroll_limit_is_ten_thousand_employees(payroll_remittance):
    payment = replace(payroll_remittance.payments[0], reference="")
    accepted = payroll(replace(payroll_remittance, payments=(payment,) * 10_000))
    rejected = payroll(replace(payroll_remittance, payments=(payment,) * 10_001))

    assert accepted.errors == ()
    assert len(accepted.content.decode("ascii").splitlines()) == 20_004
    assert rejected.content is None
    assert [error.field for error in rejected.errors] == ["payments"]


def test_sicredi_payroll_leaves_legacy_generator_unchanged(payroll_remittance):
    generator = pagfor.SicrediPagForGenerator()
    legacy_payment = replace(payroll_remittance.payments[0], reference="LEGACY-000000001")
    legacy_remittance = replace(payroll_remittance, payments=(legacy_payment,))
    before = generator.generate(legacy_remittance)
    payroll_result = generator.generate_payroll(legacy_remittance)
    after = generator.generate(legacy_remittance)

    assert before.errors == payroll_result.errors == after.errors == ()
    assert before.content == after.content
    assert before.content.decode("ascii").splitlines()[1][:17] == "74800011C2001042 "
    assert payroll_result.content.decode("ascii").splitlines()[1][:17] == "74800011C3001042 "


def test_payroll_messages_and_address_use_official_positions_and_preserve_cancellation(payroll_remittance):
    payment = payroll_remittance.payments[0]
    other = replace(payment, reference="SEGUNDO")
    remittance = replace(payroll_remittance, payments=(payment, other))
    address = pagfor.PostalAddress("Rua das Flores", "12", "Porto Alegre", "90000001", "RS", "AP 2", "Centro")
    options = dict(batch_message="FOLHA DEZEMBRO", payment_messages=("PRIMEIRO", "SEGUNDO"),
                   beneficiary_addresses=(address, None))
    generator = pagfor.SicrediPagForGenerator()
    inclusion = generator.generate_payroll(remittance, **options)
    cancellation = generator.generate_payroll_cancellation(replace(remittance, sequence=79), **options)
    assert not inclusion.errors and not cancellation.errors
    original, excluded = inclusion.content.decode("ascii").splitlines(), cancellation.content.decode("ascii").splitlines()
    assert original[1][102:142] == "FOLHA DEZEMBRO".ljust(40)
    assert original[2][177:217] == "PRIMEIRO".ljust(40)
    assert original[4][177:217] == "SEGUNDO".ljust(40)
    b = original[3]
    assert b[32:62] == "RUA DAS FLORES".ljust(30)
    assert b[62:67] == "00012"
    assert b[67:82] == "AP 2".ljust(15)
    assert b[82:97] == "CENTRO".ljust(15)
    assert b[97:117] == "PORTO ALEGRE".ljust(20)
    assert b[117:127] == "90000001RS"
    assert original[5][32:127] == " " * 30 + "00000" + " " * 50 + "00000000  "
    assert excluded[1] == original[1] and excluded[3] == original[3] and excluded[5] == original[5]
    assert excluded[2][:14] + "000" + excluded[2][17:] == original[2]
    assert excluded[4][:14] + "000" + excluded[4][17:] == original[4]


@pytest.mark.parametrize("options", [
    {"payment_messages": ()},
    {"payment_messages": ("X" * 41,)},
    {"batch_message": "X" * 41},
    {"beneficiary_addresses": ()},
    {"beneficiary_addresses": ("endereço",)},
    {"beneficiary_addresses": (pagfor.PostalAddress("Rua", "12A", "Cidade", "12345678", "RS"),)},
])
def test_payroll_invalid_options_return_no_partial_file(payroll_remittance, options):
    result = pagfor.SicrediPagForGenerator().generate_payroll(payroll_remittance, **options)
    assert result.errors and not result.content


def test_payroll_multibatch_optional_messages_and_addresses(payroll_remittance):
    payment = replace(payroll_remittance.payments[0], reference="OUTRO")
    second = replace(payroll_remittance, payments=(payment,))
    address = pagfor.PostalAddress("Rua", "3", "Cidade", "12345678", "RS")
    result = pagfor.SicrediPagForGenerator().generate_payroll_batches(
        (payroll_remittance, second), operations=("cancel", "cancel"),
        batch_messages=("LOTE 1", "LOTE 2"), payment_messages=(("PRIMEIRO",), ("SEGUNDO",)),
        beneficiary_addresses=((None,), (address,)),
    )
    assert not result.errors
    records = result.content.decode("ascii").splitlines()
    assert records[1][102:142].rstrip() == "LOTE 1"
    assert records[5][102:142].rstrip() == "LOTE 2"
    assert records[6][13:17] == "A999" and records[6][177:217].rstrip() == "SEGUNDO"
    assert records[7][32:62].rstrip() == "RUA" and records[7][62:67] == "00003"
    assert records[-1][17:29] == "000002000010"


def test_payroll_multibatch_invalid_second_address_produces_no_file(payroll_remittance):
    second = replace(payroll_remittance, payments=(replace(payroll_remittance.payments[0], reference="SEGUNDO"),))
    invalid = pagfor.PostalAddress("Rua", "ABC", "Cidade", "12345678", "RS")
    result = pagfor.SicrediPagForGenerator().generate_payroll_batches(
        (payroll_remittance, second), beneficiary_addresses=((None,), (invalid,)),
    )
    assert result.errors and not result.content
    assert result.errors[0].reference == "SEGUNDO"
