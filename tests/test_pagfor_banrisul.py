from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, IdentifiedParty, PaymentRemittance


@pytest.fixture
def remittance():
    company = Company("Comércio Sul", "12345678000195", BankAccount("041", "1234", "0", "547", "6"), "0042")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("041", "4321", "0", "123", "8", "0"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-1234567890123456", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.BanrisulPagForGenerator().generate(remittance)


@pytest.fixture
def pix(remittance):
    account, = remittance.payments
    return pagfor.PixTransferPayment(IdentifiedParty("José", "01234567890"), account.payment_date,
                                     account.amount, account.reference, "Financeiro@Exemplo.com")


@pytest.mark.parametrize("key,tax_id,code,address", [
    ("+5551999999999", "01234567890", "01", "+5551999999999"),
    ("+14155552671", "01234567890", "01", "+14155552671"),
    ("Financeiro@Exemplo.com", "01234567890", "02", "financeiro@exemplo.com"),
    ("01234567890", "01234567890", "03", ""),
    ("12345678000195", "12345678000195", "03", ""),
    ("AABBCCDD-1122-3344-5566-778899AABBCC", "01234567890", "04", "aabbccdd-1122-3344-5566-778899aabbcc"),
])
def test_pix_batch_fields_and_totals(remittance, pix, key, tax_id, code, address):
    first = replace(pix, beneficiary=IdentifiedParty("José", tax_id), pix_key=key, pix_txid="Ab1" * 11 + "X9")
    second = replace(pix, beneficiary=remittance.payments[0].beneficiary, amount=Decimal("0.05"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 8
    _, batch, a, b, a2, b2, subtotal, trailer = records
    assert batch[:17] == "04100011C2045107 "
    assert a[:43] == "0410001300001A000009" + "0" * 8 + " " + "0" * 12 + "  "
    assert a[43:104] == "JOSE".ljust(30) + first.reference.ljust(20) + "15122026BRL"
    assert a[104:134] == "0" * 15 + "000000000001995"
    assert b[:32] == "0410001300002B" + code + " " + ("1" if len(tax_id) == 11 else "2") + tax_id.zfill(14)
    assert b[32:127] == first.pix_txid + " " * 60
    assert b[127:] == address.ljust(99) + " " * 14
    assert a2[8:43] == "00003" + a[13:43]
    assert b2[8:17] == "00004B02 " and b2[32:127] == " " * 95
    assert subtotal[17:41] == "000006000000000000002000"
    assert trailer[17:29] == "000001000008"


def test_pix_ispb_selects_chamber_888(remittance, pix):
    payment = replace(pix, ispb="01234567")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    a, b = result.content.split(b"\r\n")[2:4]
    assert a[17:23] == b"888000"
    assert b[226:] == b"      01234567"


@pytest.mark.parametrize("key,code", [
    ("+14155552671", "01"),
    ("+123456789012345", "01"),
    ("Recebedor@Exemplo.com", "02"),
    ("AABBCCDD-1122-3344-5566-778899AABBCC", "04"),
])
def test_pix_non_document_keys_allow_omitting_registration(remittance, pix, key, code):
    payment = replace(pix, beneficiary=IdentifiedParty("", ""), pix_key=key)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    a, b = result.content.decode("ascii").split("\r\n")[2:4]
    assert a[43:73] == " " * 30
    assert b[14:32] == code + " " + "0" * 15
    assert b[127:226] == key.lower().ljust(99)


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "98765432109"}, "pix_key"),
    ({"beneficiary": IdentifiedParty("", ""), "pix_key": "01234567890"}, "pix_key"),
    ({"beneficiary": IdentifiedParty("", "12")}, "tax_id"),
    ({"pix_key": "+01234567"}, "pix_key"),
    ({"pix_key": "+1234567890123456"}, "pix_key"),
    ({"pix_key": "+12 34567"}, "pix_key"),
    ({"pix_key": "beneficiario@local"}, "pix_key"),
    ({"message": "texto no campo de conta"}, "message"),
    ({"pix_txid": "X" * 36}, "pix_txid"),
    ({"ispb": "1234"}, "ispb"),
    ({"ispb": "00000000"}, "ispb"),
    ({"payment_date": date(2026, 12, 9)}, "payment_date"),
])
def test_pix_rejects_invalid_second_payment(remittance, pix, changes, field):
    second = replace(pix, reference="pix2", **changes)
    result = generate(replace(remittance, payments=(pix, second)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "pix2")]


@pytest.mark.parametrize("pix_first", [True, False])
def test_pix_requires_own_batch(remittance, pix, pix_first):
    other, = remittance.payments
    items = (pix, other) if pix_first else (other, pix)
    result = generate(replace(remittance, payments=items))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", items[1].reference)]


@pytest.fixture
def concession():
    return pagfor.ConcessionPayment(
        "8" + "1" * 43, "Água e Esgoto", date(2026, 12, 18), date(2026, 12, 15),
        Decimal("12.50"), "Ref-123", "b-42",
    )


def test_concession_segment_and_physical_totals(remittance, concession):
    second = replace(concession, payment_amount=Decimal("7.75"), our_number="")
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 6
    header, batch, first, last, subtotal, trailer = records
    assert header[163:166] == "107"
    assert batch[:17] == "04100011C2211107 "
    assert first == (
        "0410001300001O000" + concession.barcode + "AGUA E ESGOTO".ljust(30)
        + "1812202615122026" + "000000000001250" + "Ref-123".ljust(20)
        + "b-42".ljust(20) + " " * 78
    )
    assert last[8:14] == "00002O" and last[142:162] == " " * 20
    assert subtotal[17:41] == "000004000000000000002025"
    assert trailer[17:29] == "000001000006"


def test_concession_batch_limits_and_diagnostics(remittance, concession, boleto):
    account = remittance.payments[0]
    bad = replace(concession, barcode="1" * 44, payer_reference="bad")
    for payments, field, reference in [
        ((account, concession), "payments", concession.payer_reference),
        ((concession, account), "payments", account.reference),
        ((boleto, concession), "payments", concession.payer_reference),
        ((concession, boleto), "payments", boleto.payer_reference),
        ((concession, bad) + (concession,) * 99997, "barcode", "bad"),
        ((concession,) * 100000, "payments", None),
    ]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == (field, reference)


@pytest.fixture
def boleto():
    return BoletoPayment(
        "0419" + "1" * 40, "Loja Gaúcha", date(2026, 12, 18), Decimal("20.19"), Decimal("0.25"),
        Decimal("0.04"), date(2026, 12, 15), Decimal("19.98"), "ref-5", "nUm-7",
        IdentifiedParty("Comércio Sul", "12345678000195"), IdentifiedParty("Ana", "01234567890"),
    )


@pytest.mark.parametrize("bank,form", [("041", "30"), ("341", "31")])
def test_boleto_j_j52_fields_and_totals(remittance, boleto, bank, form):
    first = replace(boleto, barcode=bank + boleto.barcode[3:])
    second = replace(first, payment_amount=Decimal("9.81"), payer_reference="12345678901234567890", our_number="")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in lines] == [240] * 8
    _, batch, j, j52, j2, j52_2, subtotal, trailer = lines
    assert batch[:17] == f"04100011C20{form}107 "
    assert j[:61] == "0410001300001J000" + first.barcode
    assert j[61:99] == "LOJA GAUCHA".ljust(30) + "18122026"
    assert j[99:144] == "000000000002019000000000000025000000000000004"
    assert j[144:182] == "15122026000000000001998" + "0" * 15
    assert j[182:] == "0" * 15 + "ref-5" + "0" * 15 + "nUm-7" + "09" + " " * 16
    assert j52[:75] == "0410001300002J 01522012345678000195" + "COMERCIO SUL".ljust(40)
    assert j52[75:] == "1000001234567890" + "ANA".ljust(40) + "0" * 16 + " " * 93
    assert j2[8:14] == "00003J"
    assert j2[182:222] == "12345678901234567890" + "0" * 20
    assert j52_2[8:19] == "00004J 0152"
    assert subtotal[17:41] == "000006000000000000002979"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("document,expected", [
    ("98765432100", b"1000098765432100"),
    ("01234567000189", b"2001234567000189"),
])
def test_boleto_j52_writes_sacador_avalista(remittance, boleto, document, expected):
    payment = replace(boleto, sacador_avalista=IdentifiedParty("Emissão Gaúcha", document))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    j52 = result.content.split(b"\r\n")[3]
    assert j52[131:] == expected + b"EMISSAO GAUCHA".ljust(40) + b" " * 53


def test_boleto_pix_qr_static_writes_only_j_and_pix_j52(remittance, boleto):
    payment = replace(boleto, barcode="", pix_key="financeiro@exemplo.com", pix_txid="TXID-AB1")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in lines] == [240] * 6
    _, batch, j, j52, subtotal, trailer = lines
    assert batch[:17] == "04100011C2047107 "
    assert j[8:17] == "00001J000" and j[17:61] == " " * 44
    assert j52[8:13] == "00002" and j52[13:19] == "J 0152"
    assert j52[131:210] == payment.pix_key.ljust(79)
    assert j52[210:240] == payment.pix_txid.ljust(30)
    assert subtotal[17:41] == "000004000000000000001998"
    assert trailer[17:29] == "000001000006"


def test_boleto_pix_qr_dynamic_allows_empty_beneficiary_and_txid(remittance, boleto):
    payment = replace(
        boleto, barcode="0" * 44, beneficiary_name="", beneficiary=IdentifiedParty("", ""),
        pix_key="pix.exemplo.com/cobrancas/123", pix_txid=None,
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, j, j52, _, _ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "04100011C2047107 "
    assert j[17:61] == "0" * 44 and j[61:91] == " " * 30
    assert j52[75:131] == " " * 56
    assert j52[131:210] == payment.pix_key.ljust(79)
    assert j52[210:240] == " " * 30


@pytest.mark.parametrize("changes,field", [
    ({"pix_txid": None}, "pix_txid"),
    ({"pix_key": None, "pix_txid": "TXID-AB1"}, "pix_txid"),
    ({"pix_key": "chave-invalida"}, "pix_key"),
    ({"barcode": "0419" + "1" * 40}, "barcode"),
    ({"title_amount": Decimal("0")}, "title_amount"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payer": IdentifiedParty("", "")}, "payer.tax_id"),
    ({"payer": IdentifiedParty("", "01234567890")}, "payer.name"),
    ({"beneficiary": IdentifiedParty("Ana", "")}, "beneficiary.tax_id"),
    ({"beneficiary": IdentifiedParty("", "01234567890")}, "beneficiary.name"),
    ({"sacador_avalista": IdentifiedParty("Emissor", "01234567890")}, "sacador_avalista"),
])
def test_boleto_pix_qr_rejects_invalid_data(remittance, boleto, changes, field):
    payment = replace(boleto, **{
        "barcode": "", "pix_key": "financeiro@exemplo.com", "pix_txid": "TXID-AB1", **changes,
    })

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, payment.payer_reference)


@pytest.mark.parametrize("qr_first", [False, True])
def test_boleto_pix_qr_requires_its_own_batch(remittance, boleto, qr_first):
    qr = replace(boleto, barcode="", pix_key="financeiro@exemplo.com", pix_txid="TXID-AB1", payer_reference="qr-1")
    payments = (qr, boleto) if qr_first else (boleto, qr)

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("barcode", payments[1].payer_reference)


@pytest.mark.parametrize("change,field", [
    ({"barcode": "0419" + "3" * 39}, "barcode"),
    ({"barcode": "0412" + "3" * 40}, "barcode"),
    ({"barcode": "3419" + "4" * 40}, "barcode"),
    ({"title_amount": Decimal("1.001")}, "title_amount"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"beneficiary": IdentifiedParty("Ana", "123")}, "beneficiary.tax_id"),
    ({"sacador_avalista": IdentifiedParty("Emissor", "123")}, "sacador_avalista.tax_id"),
    ({"sacador_avalista": IdentifiedParty("", "01234567000189")}, "sacador_avalista.name"),
    ({"payer_reference": "x" * 21}, "payer_reference"),
    ({"our_number": "á"}, "our_number"),
    ({"our_number": "x\ny"}, "our_number"),
    ({"pix_key": "conta@empresa.com", "pix_txid": "T-01"}, "barcode"),
    ({"pix_txid": "T-01"}, "pix_txid"),
])
def test_invalid_second_boleto_reports_field_and_reference(remittance, boleto, change, field):
    second = replace(boleto, **{"payer_reference": "ref-2", **change})
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.payer_reference)


@pytest.mark.parametrize("boleto_first", [False, True])
def test_account_and_boleto_require_distinct_batches(remittance, boleto, boleto_first):
    account, = remittance.payments
    payments = (boleto, account) if boleto_first else (account, boleto)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payments", account.reference if boleto_first else boleto.payer_reference)


def test_banrisul_layout_and_physical_totals(remittance):
    first, = remittance.payments
    second = replace(first, reference="NF-22", amount=Decimal("0.07"),
                     beneficiary=replace(first.beneficiary, tax_id="01234567000189"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = records
    assert header[:17] == "04100000" + " " * 9
    assert batch[:17] == "04100011C2001107 "
    for line in (header, batch):
        assert line[17:52] == "212345678000195000042" + " " * 14
        assert line[52:102] == "0123400000000005476 " + "COMERCIO SUL".ljust(30)
    assert header[102:] == "BANRISUL".ljust(40) + "11012202609050300007810701600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "0410001300001A00000004104321000000000012380"
    assert a[43:93] == "JOSE".ljust(30) + "Ref-1234567890123456"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "0410001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "00000000  "
                      + "0" * 83 + " " * 15 + "0" + " " * 14)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   201234567000189"
    assert subtotal == "04100015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "04199999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit=None)
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account),
                   clearing_house_code=chamber, transfer_method=method, transfer_code=purpose)


@pytest.mark.parametrize("method,chamber,purpose,wire", [
    ("TED", "018", "00010", "  00010"),
    ("DOC", "700", "07", "07     "),
])
def test_external_transfer(remittance, method, chamber, purpose, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == "03107"
    assert a[17:43] == chamber + "34104321 0000000001238 "
    assert a[217:224] == wire


def test_invalid_second_payment_is_atomic(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, reference="X" * 21), "reference"),
        (first, replace(first, amount=Decimal("2.001")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (first, replace(first, transfer_method="PIX"), "transfer_method"),
        (first, replace(first, transfer_code="01"), "transfer_code"),
        (first, replace(first, beneficiary=replace(first.beneficiary, tax_id="12")), "tax_id"),
        (ted, replace(ted, clearing_house_code="700"), "clearing_house_code"),
        (ted, replace(ted, transfer_code="01"), "transfer_code"),
        (ted, replace(ted, transfer_method=None), "transfer_method"),
        (doc, replace(doc, transfer_code="00010"), "transfer_code"),
        (doc, replace(doc, amount=Decimal("5000")), "amount"),
        (first, ted, "transfer_method"),
        (ted, doc, "transfer_method"),
    ]:
        if field != "reference":
            invalid = replace(invalid, reference="p-2")
        result = generate(replace(remittance, payments=(valid, invalid)))
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"),
        (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=1000000), "sequence"),
        (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, company=replace(company, agreement_code="1234567")), "agreement_code"),
        (replace(remittance, company=replace(company, agreement_code="12A")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, branch_digit="2"))), "branch_digit"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="756"))), "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
