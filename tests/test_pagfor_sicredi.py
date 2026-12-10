from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, IdentifiedParty, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio Sul", "12345678000195", BankAccount("748", "1234", " ", "547", "6"), "0a42")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("748", "4321", "5", "123", "8", "X"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "ref-123456789012", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.SicrediPagForGenerator().generate(remittance)


@pytest.fixture
def concession():
    return pagfor.ConcessionPayment(
        "82680000000180700010000000000000000000000001", "Águas do Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1",
    )


def test_sicredi_arrecadacao_writes_two_o_records_and_totals(remittance, concession):
    second = replace(concession, barcode="82600000000000500010000000000000000000000001",
                     payer_reference="", payment_amount=Decimal("0.05"))
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    header, batch, first, other, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, first, other, subtotal, trailer))
    assert header[163:166] == "082"
    assert batch[:17] == "74800011C2211042 "
    assert first == (
        "7480001300001O000" + concession.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + " " * 98
    )
    assert other[8:17] == "00002O000"
    assert other[107:] == "000000000000005" + " " * 118
    assert subtotal[17:41] == "000004000000000000001812"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1" * 44}, "barcode"), ({"barcode": "8" * 48}, "barcode"),
    ({"our_number": "99"}, "our_number"), ({"payer_reference": "a" * 21}, "payer_reference"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
])
def test_sicredi_invalid_arrecadacao_is_atomic(remittance, concession, changes, field):
    invalid = replace(concession, **{"payer_reference": "guia-2", **changes})
    result = generate(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, invalid.payer_reference)


def test_sicredi_arrecadacao_requires_separate_batch(remittance, concession, boleto):
    gps = pagfor.GpsPayment("2100", "CNPJ", remittance.company.tax_id, "Empresa", "112026", Decimal("1"),
                            Decimal("0"), Decimal("0"), date(2026, 12, 15), "gps-1", "")
    for other in (boleto, remittance.payments[0], gps):
        for payments in ((other, concession), (concession, other)):
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            assert result.errors[0].field == "payments"


def test_sicredi_arrecadacao_limit(remittance, concession):
    allowed = generate(replace(remittance, payments=(concession,) * 10000))
    assert allowed.errors == ()
    assert allowed.content.split(b"\r\n")[-3][17:23] == b"010002"
    result = generate(replace(remittance, payments=(concession,) * 10001))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", None)


@pytest.fixture
def boleto():
    return BoletoPayment(
        "7489" + "1" * 40, "Beneficiário", date(2026, 12, 17), Decimal("12.34"), Decimal("0.10"),
        Decimal("0.01"), date(2026, 12, 16), Decimal("12.25"), "ref-a", "",
        IdentifiedParty("Pagadora", "12345678000195"), IdentifiedParty("José", "01234567890"),
    )


@pytest.mark.parametrize("issuer,form", [("748", "30"), ("001", "31")])
def test_sicredi_titles_write_service_03_j_and_j52(remittance, boleto, issuer, form):
    first = replace(boleto, barcode=issuer + boleto.barcode[3:])
    second = replace(first, payer_reference="", sacador_avalista=IdentifiedParty("Ával", "12345678901"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, j, j52, j2, j52b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(r) == 240 for r in (header, batch, j, j52, j2, j52b, subtotal, trailer))
    assert header[163:166] == "082"
    assert batch[:17] == "74800011C03" + form + "042 "
    assert j[:61] == "7480001300001J000" + first.barcode
    assert j[61:99] == "BENEFICIARIO".ljust(30) + "17122026"
    assert j[99:167] == "00000000000123400000000000001000000000000000116122026000000000001225"
    assert j[167:] == "0" * 15 + "REF-A".ljust(20) + " " * 20 + "09" + " " * 16
    assert j52 == ("7480001300002J 0152" + "2012345678000195" + "PAGADORA".ljust(40) +
                   "1000001234567890" + "JOSE".ljust(40) + "0" * 16 + " " * 93)
    assert j2[8:14] == "00003J" and j2[182:202] == " " * 20
    assert j52b[8:19] == "00004J 0152"
    assert j52b[131:] == "1000012345678901" + "AVAL".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000002450"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("barcode,wire,txid", [
    ("", " " * 44, None), ("0" * 44, "0" * 44, "abc123ABC12345678901234567"),
])
def test_sicredi_dynamic_qr(remittance, boleto, barcode, wire, txid):
    location = "pix.exemplo.com.br/qr/Ref123"
    qr = replace(boleto, barcode=barcode, pix_key=location, pix_txid=txid)
    result = generate(replace(remittance, payments=(qr,)))
    assert result.errors == ()
    _, batch, j, j52, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "74800011C0347042 "
    assert j[17:61] == wire
    assert j[99:114] == "000000000001234"
    assert j52[8:19] == "00002J 0152"
    assert j52[131:] == location.ljust(79) + (txid or "").ljust(30)
    assert subtotal[17:41] == "000004000000000000001225"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "0019" + "2" * 40}, "barcode"),
    ({"barcode": "7480" + "2" * 40}, "barcode"),
    ({"barcode": "", "pix_key": "contato@exemplo.com.br"}, "pix_key"),
    ({"barcode": "", "pix_txid": "ABC"}, "pix_key"),
    ({"barcode": "", "pix_key": "invalid"}, "pix_key"),
    ({"pix_key": "pix.exemplo.br/cob/1"}, "barcode"),
    ({"barcode": "", "pix_key": "pix.exemplo.br/cob/1", "pix_txid": "X" * 31}, "pix_txid"),
    ({"barcode": "", "pix_key": "pix.exemplo.br/cob/1", "pix_txid": "abc"}, "pix_txid"),
    ({"barcode": "", "pix_key": "pix.exemplo.br/cob/1", "pix_txid": "?" * 26}, "pix_txid"),
    ({"barcode": "", "pix_key": "pix.exemplo.br/cob/1", "sacador_avalista": IdentifiedParty("Aval", "01234567890")}, "sacador_avalista"),
    ({"sacador_avalista": IdentifiedParty("Aval", "12")}, "sacador_avalista.tax_id"),
    ({"our_number": "123"}, "our_number"),
])
def test_sicredi_invalid_title_is_atomic(remittance, boleto, changes, field):
    invalid = replace(boleto, payer_reference="ref-b", **changes)
    first = replace(boleto, barcode="", pix_key="pix.exemplo.br/cob/2") if "pix_key" in changes else boleto
    result = generate(replace(remittance, payments=(first, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "ref-b")


def test_sicredi_titles_and_account_cannot_mix(remittance, boleto):
    account, = remittance.payments
    for payments, reference in [((account, boleto), "ref-a"), ((boleto, account), account.reference)]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("payments", reference)


def test_sicredi_title_limit(remittance, boleto):
    result = generate(replace(remittance, payments=(boleto,) * 10001))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_sicredi_cnab240_two_payments(remittance):
    first, = remittance.payments
    second = replace(first, reference="NF-22", amount=Decimal("0.07"),
                     beneficiary=replace(first.beneficiary, tax_id="01234567000189"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = records
    assert header[:17] == "74800000" + " " * 9
    assert batch[:17] == "74800011C2001042 "
    for line in (header, batch):
        assert line[17:52] == "212345678000195" + "0a42".ljust(20)
        assert line[52:72] == "01234 0000000005476 "
        assert line[72:102] == "COMERCIO SUL".ljust(30)
    assert header[102:] == "SICREDI".ljust(40) + "11012202609050300007808201600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "7480001300001A0000007480432150000000001238X"
    assert a[43:93] == "JOSE".ljust(30) + "ref-123456789012" + " " * 4
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "7480001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83
                      + " " * 15 + "0" + " " * 14)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   201234567000189"
    assert subtotal == "74800015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "74899999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit=None)
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account),
                   clearing_house_code=chamber, transfer_method=method, transfer_code=purpose)


@pytest.mark.parametrize("method,chamber,purpose,form,wire", [
    ("TED", "018", "00010", "41", "  00010"),
    ("DOC", "700", "07", "03", "07     "),
])
def test_sicredi_external_transfer(remittance, method, chamber, purpose, form, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "042"
    assert a[17:43] == chamber + "34104321 0000000001238 "
    assert a[217:224] == wire


def test_sicredi_invalid_second_payment_is_atomic(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, reference="X" * 17), "reference"),
        (first, replace(first, amount=Decimal("2.001")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (first, replace(first, transfer_method="PIX"), "transfer_method"),
        (first, replace(first, transfer_code="01"), "transfer_code"),
        (first, replace(first, beneficiary=replace(first.beneficiary, tax_id="12")), "tax_id"),
        (ted, replace(ted, clearing_house_code="700"), "clearing_house_code"),
        (ted, replace(ted, transfer_code="01"), "transfer_code"),
        (ted, replace(ted, transfer_method=None), "transfer_method"),
        (doc, replace(doc, transfer_code="00010"), "transfer_code"),
        (doc, replace(doc, amount=Decimal("5000.00")), "amount"),
        (first, ted, "transfer_method"),
        (ted, doc, "transfer_method"),
    ]:
        if field != "reference":
            invalid = replace(invalid, reference="p-2")
        result = generate(replace(remittance, payments=(valid, invalid)))
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_sicredi_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=1000000), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, company=replace(company, agreement_code="A"*21)), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="756"))), "bank_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, branch_account_digit="X"))), "branch_account_digit"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
