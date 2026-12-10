from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    IdentifiedParty, PaymentRemittance,
)


@pytest.fixture
def remittance():
    company = Company(
        "Comércio CE", "01234567000189", BankAccount("756", "1234", "5", "318", "9"),
        "3984",
    )
    beneficiary = Beneficiary(
        "João", "01234567890", BankAccount("756", "123", "4", "4567", "8", "X"),
    )
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "NF-a", "000")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,))


def generate(remittance):
    return pagfor.SicoobPagForGenerator().generate(remittance)


@pytest.fixture
def concession():
    return ConcessionPayment(
        barcode="8" + "1" * 43, concessionaire_name="Água", due_date=date(2026, 12, 17),
        payment_date=date(2026, 12, 16), payment_amount=Decimal("25.13"),
        payer_reference="Guia-1", our_number="nF-01",
    )


def test_sicoob_concession_wire(remittance, concession):
    second = replace(concession, payment_amount=Decimal("0.01"), payer_reference="Guia-2", our_number="")
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    header, batch, o1, o2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, o1, o2, subtotal, trailer))
    assert header[163:166] == "087"
    assert batch[:17] == "75600011C2211012 "
    assert batch[222:240] == "01" + " " * 16
    account = concession.barcode + "AGUA".ljust(30) + "1712202616122026"
    assert o1 == ("7560001300001O000" + account + "000000000002513" + "Guia-1".ljust(20)
                  + "nF-01".ljust(20) + " " * 78)
    assert o2 == ("7560001300002O000" + account + "000000000000001" + "Guia-2".ljust(20)
                  + " " * 98)
    assert subtotal[17:41] == "000004000000000000002514"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1" * 44}, "barcode"),
    ({"barcode": "8" * 48}, "barcode"),
    ({"payment_amount": Decimal("1.005")}, "payment_amount"),
    ({"our_number": "A" * 21}, "our_number"),
])
def test_sicoob_rejects_invalid_concession(remittance, concession, changes, field):
    invalid = replace(concession, payer_reference="Guia-2", **changes)
    result = generate(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    diagnostic, = result.errors
    assert (diagnostic.field, diagnostic.reference) == (field, "Guia-2")


def test_sicoob_concession_requires_own_batch(remittance, concession, boleto):
    account, = remittance.payments
    for other, reference in [(account, account.reference), (boleto, boleto.payer_reference)]:
        for payments, ref in [((other, concession), concession.payer_reference), ((concession, other), reference)]:
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            diagnostic, = result.errors
            assert (diagnostic.field, diagnostic.reference) == ("payments", ref)


def test_sicoob_concession_detail_sequence_limit(remittance, concession):
    invalid = replace(concession, barcode="", payer_reference="Guia-2")
    within_limit = (concession, invalid) + (concession,) * 99997
    result = generate(replace(remittance, payments=within_limit))
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", "Guia-2")
    overflow = generate(replace(remittance, payments=within_limit + (concession,)))
    assert (overflow.errors[0].field, overflow.errors[0].reference) == ("payments", None)


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="7569" + "1" * 40, beneficiary_name="João", due_date=date(2026, 12, 16),
        title_amount=Decimal("25.22"), discount=Decimal("0.10"), addition=Decimal("0.01"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("25.13"),
        payer_reference="ref-ação", our_number="nF-001", payer=IdentifiedParty("Comércio CE", "01234567000189"),
        beneficiary=IdentifiedParty("João", "01234567890"),
    )


@pytest.mark.parametrize("issuer,form,debit", [("756", "30", "01"), ("341", "31", "  ")])
def test_sicoob_boleto_wire(remittance, boleto, issuer, form, debit):
    boleto = replace(boleto, barcode=issuer + boleto.barcode[3:])
    second = replace(boleto, sacador_avalista=IdentifiedParty("Avalista", "12345678000195"),
                     payer_reference="", our_number="")
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.errors == ()
    header, batch, j, j52, j2, j52_2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, j, j52, j2, j52_2, subtotal, trailer))
    assert header[163:166] == "087"
    assert batch[:17] == "75600011C20" + form + "040 "
    assert batch[222:240] == debit + " " * 16
    assert j[:99] == "7560001300001J000" + boleto.barcode + "JOAO".ljust(30) + "16122026"
    assert j[99:182] == ("000000000002522" + "000000000000010" + "000000000000001"
                          + "15122026" + "000000000002513" + "0" * 15)
    assert j[182:] == "REF-ACAO".ljust(20) + "nF-001".ljust(20) + "09" + " " * 16
    assert j2[8:14] == "00003J" and j2[182:222] == " " * 40
    parties = "2001234567000189" + "COMERCIO CE".ljust(40) + "1000001234567890" + "JOAO".ljust(40)
    assert j52 == "7560001300002J 0052" + parties + "0" * 16 + " " * 93
    assert j52_2 == "7560001300004J 0052" + parties + "2012345678000195" + "AVALISTA".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000005026"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "3419" + "0" * 40}, "barcode"),
    ({"barcode": "7568" + "0" * 40}, "barcode"),
    ({"barcode": "7569"}, "barcode"),
    ({"pix_key": "chave@example.com"}, "pix_key"),
    ({"pix_txid": "tx"}, "pix_txid"),
    ({"payment_amount": Decimal("1.005")}, "payment_amount"),
    ({"our_number": "B" * 21}, "our_number"),
    ({"sacador_avalista": IdentifiedParty("Avalista", "1")}, "sacador_avalista.tax_id"),
])
def test_sicoob_rejects_invalid_second_boleto(remittance, boleto, changes, field):
    invalid = replace(boleto, payer_reference="Ref-2", **changes)
    result = generate(replace(remittance, payments=(boleto, invalid)))
    assert result.content is None
    diagnostic, = result.errors
    assert (diagnostic.field, diagnostic.reference) == (field, "Ref-2")


def test_sicoob_rejects_mixed_account_and_boleto(remittance, boleto):
    account, = remittance.payments
    for payments, ref in [((account, boleto), boleto.payer_reference), ((boleto, account), account.reference)]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.field, diagnostic.reference) == ("payments", ref)


def test_sicoob_file_records(remittance):
    first, = remittance.payments
    second = replace(
        first, amount=Decimal("14.99"), reference="NF-b",
        beneficiary=replace(first.beneficiary, tax_id="12345678000195"),
    )
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, a2, b2, subtotal, trailer)] == [240] * 8
    assert header[:17] == "75600000" + " " * 9
    assert batch[:17] == "75600011C2001045 "
    for line in (header, batch):
        assert line[17:32] == "201234567000189"
        assert line[32:52] == "00000000000000003984"
        assert line[52:72] == "0123450000000003189 "
        assert line[72:102] == "COMERCIO CE".ljust(30)
    assert header[102:142] == "SICOOB".ljust(40)
    assert header[142:] == "11012202609030200001208701600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000  01" + " " * 16
    assert a[:43] == "7560001300001A0000007560012340000000045678X"
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "7560001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "0" * 8 + "  " + "0" * 83
                       + " " * 15 + "0" * 7 + " " * 8)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   212345678000195"
    assert subtotal == "75600015" + " " * 9 + "000006000000000000004012" + "0" * 24 + " " * 175
    assert trailer == "75699999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code=chamber, transfer_code=purpose,
    )


@pytest.mark.parametrize("method,chamber,purpose,form,wire", [
    ("TED", "018", "00010", "41", "  00010"),
    ("DOC", "700", "07", "03", "07     "),
])
def test_sicoob_external_transfer(remittance, method, chamber, purpose, form, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "045"
    assert a[17:29] == chamber + "34100123 "
    assert a[217:224] == wire


def test_sicoob_rejects_the_entire_file_after_an_invalid_payment(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, amount=Decimal("1.234")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (first, replace(first, transfer_code="00010"), "transfer_code"),
        (first, replace(first, beneficiary=replace(first.beneficiary, tax_id="X")), "tax_id"),
        (first, replace(first, reference="X" * 21), "reference"),
        (ted, replace(ted, transfer_code=None), "transfer_code"),
        (ted, replace(ted, transfer_method=None, transfer_code=None), "transfer_method"),
        (doc, replace(doc, clearing_house_code="018"), "clearing_house_code"),
        (first, ted, "transfer_method"),
        (ted, doc, "transfer_method"),
    ]:
        if field != "reference":
            invalid = replace(invalid, reference="NF-invalid")
        result = generate(replace(remittance, payments=(valid, invalid)))
        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.code, diagnostic.field, diagnostic.reference) == (
            "invalid_field", field, invalid.reference,
        )


def test_sicoob_invalid_envelope(remittance):
    company = remittance.company
    invalid_account = replace(company.bank_account, bank_code="001")
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=0), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, company=replace(company, agreement_code="")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=invalid_account)), "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
