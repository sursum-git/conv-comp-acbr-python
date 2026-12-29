from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    DarfPayment, DarfSimplesPayment, FGTSPayment, GpsPayment, IdentifiedParty, PaymentRemittance, PixTransferPayment,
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


def generate(remittance, **options):
    return pagfor.SicoobPagForGenerator().generate(remittance, **options)


def generate_payroll(remittance, **options):
    return pagfor.SicoobPagForGenerator().generate_payroll(remittance, **options)


def test_sicoob_supplier_rejects_bb_specific_complement_atomically(remittance):
    payment, = remittance.payments
    invalid = replace(payment, reference="BB-B", bb_conventional_b=True)

    result = generate(replace(remittance, payments=(payment, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "bb_conventional_b", "BB-B")


def test_sicoob_siape_payroll_preserves_positions_and_supports_multilot(remittance):
    first, = remittance.payments
    siape = pagfor.SicoobSiapePayrollPayment(first, "12345", "123456789", "123456", "3")
    payroll = replace(remittance, payments=(siape,))
    single = generate_payroll(payroll, payroll_name="FOLHA SIAPE")
    assert not single.errors
    rows = single.content.decode("ascii").splitlines()
    assert rows[2][177:217] == "12345123456789123456" + " " * 18 + "3 "
    assert rows[2][8:13] == "00001" and rows[3][8:13] == "00002"
    assert rows[-2][17:23] == "000004"
    result = pagfor.SicoobPagForGenerator().generate_batches((remittance, payroll), payroll_names={2: "FOLHA SIAPE"})
    assert not result.errors
    details = [row for row in result.content.decode("ascii").splitlines() if row[3:8] == "00023" and row[13] == "A"]
    assert len(details) == 1 and details[0][177:217] == rows[2][177:217]


@pytest.mark.parametrize(("changes", "field"), [
    ({"agency_code": "1234"}, "agency_code"),
    ({"uapg": "123 56789"}, "uapg"),
    ({"management_unit": "12345é"}, "management_unit"),
    ({"functional_status": "7"}, "functional_status"),
])
def test_sicoob_siape_invalid_field_rejects_complete_file(remittance, changes, field):
    payment, = remittance.payments
    siape = pagfor.SicoobSiapePayrollPayment(payment, "12345", "123456789", "123456", "1")
    result = generate_payroll(replace(remittance, payments=(payment, replace(siape, **changes))), payroll_name="FOLHA")
    assert result.content is None
    assert result.errors[0].field == field
    assert result.errors[0].reference == payment.reference


@pytest.fixture
def gps():
    return GpsPayment(
        "2100", "CNPJ", "11222333000181", "Comércio CE", "122026",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 15), "GUIA-1", "",
    )


@pytest.fixture
def darf():
    return DarfPayment(
        "0561", "52998224725", "Comércio CE", date(2026, 11, 1), "456789",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 20),
        date(2026, 12, 15), "GUIA-1", "",
    )


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        "11222333000181", "Comércio CE", date(2026, 11, 1), Decimal("1234.56"),
        Decimal("5.25"), Decimal("100.25"), Decimal("0.75"), Decimal("1.00"),
        date(2026, 12, 15), "GUIA-1", "",
    )


@pytest.mark.parametrize(("payment", "form", "tax_fields"), [
    ("gps", "17", "2100  011122233300018117122026"
     "000000000010025000000000000075000000000000100" + " " * 45),
    ("darf", "16", "0561  0200052998224725160111202600000000000456789"
     "00000000001002500000000000007500000000000010020122026" + " " * 18),
    ("darf_simples", "18", "6106  011122233300018118011120260000000001234560000525"
     "000000000010025000000000000075000000000000100" + " " * 21),
])
def test_sicoob_tax_batch_positions_and_totals(remittance, request, payment, form, tax_fields):
    first = request.getfixturevalue(payment)
    second = replace(first, payer_reference="", our_number="BANCO-2")
    result = generate(replace(remittance, payments=(first, second)))

    assert not result.errors
    header, batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n1, n2, subtotal, trailer))
    assert header[:8] == "75600000" and header[163:166] == "087"
    assert batch[:17] == f"75600011C22{form}012 "
    assert batch[17:102] == header[17:102]
    assert batch[222:] == "01" + " " * 16
    assert n1[:57] == "7560001300001N000" + "GUIA-1".ljust(20) + " " * 20
    assert n2[:57] == "7560001300002N000" + " " * 20 + "BANCO-2".ljust(20)
    assert n1[57:] == n2[57:] == (
        "COMERCIO CE".ljust(30) + "15122026000000000010200" + tax_fields + " " * 10
    )
    assert subtotal == "75600015" + " " * 9 + "000004000000000000020400" + " " * 199
    assert trailer == "75699999" + " " * 9 + "000001000006000000" + " " * 205


@pytest.mark.parametrize(("first", "second"), [
    ("gps", "darf"), ("gps", "concession"), ("boleto", "darf"), ("darf_simples", "pix"),
    ("account", "gps"), ("darf", "darf_simples"),
])
def test_sicoob_tax_batches_reject_mixing_in_both_orders(remittance, request, first, second):
    original = remittance.payments[0]
    one, two = (original if name == "account" else request.getfixturevalue(name) for name in (first, second))
    for payments in ((one, two), (two, one)):
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        error, = result.errors
        assert error.field == "payments"


@pytest.mark.parametrize(("payment", "field", "value"), [
    ("gps", "revenue_code", "210"),
    ("gps", "revenue_code", "0000"),
    ("gps", "contributor_id", "1"),
    ("gps", "contributor_id", "11222333000180"),
    ("gps", "contributor_type", "DESCONHECIDO"),
    ("gps", "competence", "010000"),
    ("gps", "tax_amount", Decimal("0")),
    ("darf", "taxpayer_tax_id", "52998224724"),
    ("darf", "taxpayer_tax_id", "00ABCD12345678"),
    ("darf", "revenue_code", "6106"),
    ("darf", "reference", "123456789012345678"),
    ("darf", "payment_date", "15122026"),
    ("darf_simples", "taxpayer_tax_id", "00000000000000"),
    ("darf_simples", "percentage", Decimal("5.255")),
    ("darf_simples", "due_date", date(2026, 12, 20)),
])
def test_sicoob_tax_batch_rejects_invalid_second_guide_atomically(remittance, request, payment, field, value):
    valid = request.getfixturevalue(payment)
    invalid = replace(valid, payer_reference="INVALIDA", **{field: value})
    result = generate(replace(remittance, payments=(valid, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "INVALIDA")


def test_sicoob_gps_writes_valid_cpf(remittance, gps):
    cpf = replace(gps, contributor_type="CPF", contributor_id="52998224725")
    result = generate(replace(remittance, payments=(cpf,)))

    assert not result.errors
    n = result.content.decode("ascii").split("\r\n")[2]
    assert n[116:132] == "0200052998224725"


@pytest.fixture
def pix():
    account = BankAccount("001", "1234", " ", "3456", "8", account_type="01")
    return PixTransferPayment(Beneficiary("José", "01234567890", account), date(2026, 12, 15),
                              Decimal("12.30"), "Pix-001", "Teste@Exemplo.com")


@pytest.mark.parametrize("key", ["Teste@Exemplo.com", None])
def test_sicoob_pix_rejects_unrepresented_payment_account_number(remittance, pix, key):
    account = replace(pix.beneficiary.bank_account, account_type="02", payment_account_number="12345678901234567890")
    invalid = replace(pix, beneficiary=replace(pix.beneficiary, bank_account=account), pix_key=key, reference="Pix-002")
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None
    assert result.errors[0].field == "payment_account_number"
    assert result.errors[0].reference == "Pix-002"


@pytest.mark.parametrize("key,code,kind", [
    ("+5585991234567", "01", "01"), ("Teste@Exemplo.com", "02", "02"),
    ("01234567-89AB-4CDE-ABCD-0123456789AB", "04", "03"),
])
def test_sicoob_pix_positions_and_totals(remittance, pix, key, code, kind):
    receiver = replace(pix.beneficiary, bank_account=replace(pix.beneficiary.bank_account, account_type=kind))
    first = replace(pix, beneficiary=receiver, pix_key=key, pix_txid="Tx1")
    result = generate(replace(remittance, payments=(first, replace(first, pix_txid=None))))
    assert not result.errors
    header, batch, a, b, a2, b2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, a2, b2, subtotal, trailer))
    assert header[163:166] == "087" and batch[:17] == "75600011C2045045 " and batch[222:224] == "01"
    assert a[:43] == "7560001300001A00000900101234 0000000034568 "
    assert a[43:93] == "JOSE".ljust(30) + "Pix-001".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + f"{1230:015d}"
    assert a[134:217] == " " * 20 + "0" * 23 + " " * 38 + kind
    assert a[217:] == "  00000" + " " * 5 + "0" + " " * 10
    assert b[:32] == "7560001300002B" + code + " " + "1" + "01234567890".zfill(14)
    assert b[32:127] == "Tx1".ljust(35) + " " * 60 and b[127:226] == key.lower().ljust(99)
    assert b[226:240] == "000000" + " " * 8
    assert a2[8:13] == "00003" and b2[8:13] == "00004" and b2[32:67] == " " * 35
    assert subtotal[17:41] == "000006000000000000002460" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize(("kind", "txid"), [
    ("01", "B05-TXID"), ("02", None), ("03", "X" * 35),
])
def test_sicoob_pix_banking_data_positions_and_mixed_batch(remittance, pix, kind, txid):
    receiver = replace(pix.beneficiary, bank_account=replace(pix.beneficiary.bank_account, account_type=kind))
    banking = replace(pix, beneficiary=receiver, pix_key=None, pix_txid=txid)
    keyed = replace(pix, pix_txid="CHAVE-TXID")

    result = generate(replace(remittance, payments=(banking, keyed)))

    assert result.errors == ()
    header, batch, a, b, key_a, key_b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, a, b, key_a, key_b, subtotal, trailer))
    assert header[163:166] == "087" and batch[:17] == "75600011C2045045 " and batch[222:224] == "01"
    assert a[:43] == "7560001300001A00000900101234 0000000034568 "
    assert a[134:217] == " " * 20 + "0" * 23 + " " * 38 + kind
    assert b[:17] == "7560001300002B05 " and b[17:32] == "1" + "01234567890".zfill(14)
    assert b[32:67] == (txid or "").ljust(35)
    assert b[67:127] == " " * 60
    assert b[127:129] == kind and b[129:226] == " " * 97
    assert b[226:] == "000000" + " " * 8
    assert key_a[8:13] == "00003" and key_b[:17] == "7560001300004B02 "
    assert key_b[32:127] == "CHAVE-TXID".ljust(35) + " " * 60
    assert key_b[127:226] == "teste@exemplo.com".ljust(99)
    assert subtotal[17:41] == "000006000000000000002460" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("field,value", [
    ("bank_code", "000"), ("branch_number", "0"), ("account_number", "0"), ("account_digit", "X"),
    ("account_digit", ""), ("account_type", None), ("account_type", "04"),
])
def test_sicoob_pix_rejects_incomplete_destination(remittance, pix, field, value):
    receiver = replace(pix.beneficiary, bank_account=replace(pix.beneficiary.bank_account, **{field: value}))
    result = generate(replace(remittance, payments=(replace(pix, beneficiary=receiver),)))
    assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (field, "Pix-001")


@pytest.mark.parametrize("field,value", [
    ("bank_code", "000"), ("branch_number", "0"), ("account_number", "0"), ("account_digit", "X"),
    ("account_digit", ""), ("account_type", None), ("account_type", "04"),
])
def test_sicoob_pix_banking_data_requires_complete_destination(remittance, pix, field, value):
    receiver = replace(pix.beneficiary, bank_account=replace(pix.beneficiary.bank_account, **{field: value}))
    payment = replace(pix, beneficiary=receiver, pix_key=None)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (field, "Pix-001")


@pytest.mark.parametrize("field,value,expected", [
    ("beneficiary", IdentifiedParty("José", "01234567890"), "bank_account"),
    ("pix_key", "11234567890", "pix_key"), ("pix_key", "12345678000195", "pix_key"),
    ("pix_key", "chave@example", "pix_key"), ("pix_key", "5585991234567", "pix_key"),
    ("message", "mensagem", "message"), ("ispb", "00000000", "ispb"), ("pix_txid", "x" * 36, "pix_txid"),
])
def test_sicoob_pix_rejects_unsupported_fields(remittance, pix, field, value, expected):
    result = generate(replace(remittance, payments=(replace(pix, **{field: value}),)))
    assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (expected, "Pix-001")


@pytest.mark.parametrize("changes,expected", [
    ({"beneficiary": IdentifiedParty("José", "01234567890")}, "bank_account"),
    ({"message": "mensagem"}, "message"), ({"ispb": "00000000"}, "ispb"),
    ({"pix_txid": "X" * 36}, "pix_txid"), ({"pix_key": ""}, "pix_key"),
])
def test_sicoob_pix_banking_data_rejects_invalid_fields_atomically(remittance, pix, changes, expected):
    invalid = replace(pix, **{"pix_key": None, "reference": "B05-invalido", **changes})

    result = generate(replace(remittance, payments=(pix, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(expected, "B05-invalido")]


@pytest.mark.parametrize("pix_key", ["Teste@Exemplo.com", None])
@pytest.mark.parametrize("tax_id", ["", "00000000000", "00000000000000"])
def test_sicoob_pix_requires_document_for_every_key(remittance, pix, pix_key, tax_id):
    payment = replace(pix, pix_key=pix_key, beneficiary=replace(pix.beneficiary, tax_id=tax_id))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "tax_id"


@pytest.mark.parametrize("document,kind", [
    ("01234567890", "1"), ("01234567000195", "2"), ("AB12CD34000195", "2"),
])
def test_sicoob_pix_document_appears_as_registration_and_key(remittance, pix, document, kind):
    receiver = replace(pix.beneficiary, tax_id=document)
    payment = replace(pix, beneficiary=receiver, pix_key=document)
    other = replace(pix, beneficiary=receiver, pix_key="Teste@Exemplo.com")
    result = generate(replace(remittance, payments=(payment, other)))
    assert not result.errors
    header, batch, a, b, second_a, second_b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[163:166] == "087" and batch[9:16] == "2045045"
    assert a[17:43] == second_a[17:43] == "00900101234 0000000034568 "
    assert a[215:217] == second_a[215:217] == "01"
    assert b[:32] == "7560001300002B03 " + kind + document.zfill(14)
    assert b[32:127] == " " * 95 and b[127:226] == document.ljust(99)
    assert b[226:] == "000000" + " " * 8
    assert second_b[:32] == "7560001300004B02 " + kind + document.zfill(14)
    assert second_b[127:226] == "teste@exemplo.com".ljust(99)
    assert subtotal[17:41] == "000006" + f"{2460:018d}" and trailer[17:29] == "000001000008"


def test_sicoob_pix_mismatched_document_does_not_return_partial_file(remittance, pix):
    receiver = replace(pix.beneficiary, tax_id="AB12CD34000195")
    wrong = replace(pix, beneficiary=receiver, pix_key="AB12CD34000196", reference="Outra")
    result = generate(replace(remittance, payments=(pix, wrong)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("pix_key", "Outra")


def test_sicoob_pix_requires_own_batch(remittance, pix, boleto, concession):
    for other in (remittance.payments[0], boleto, concession):
        for items in ((other, pix), (pix, other)):
            result = generate(replace(remittance, payments=items))
            assert result.content is None and result.errors[0].field == "payments"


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


def _fgts_barcode(cents=1201, agreement="0181", indicator="6", *, segment="5", dac_offset=0):
    prefix = f"8{segment}{indicator}"
    payload = f"{cents:011d}{agreement}" + "0" * 25
    digits = list(map(int, reversed(prefix + payload)))
    if indicator == "8":
        weights = (2, 3, 4, 5, 6, 7, 8, 9)
        remainder = sum(digit * weights[index % 8] for index, digit in enumerate(digits)) % 11
        dac = 11 - remainder if remainder > 1 else 0
    else:
        products = [digit * (2 if index % 2 == 0 else 1) for index, digit in enumerate(digits)]
        dac = (10 - sum(product // 10 + product % 10 for product in products)) % 10
    return f"{prefix}{(dac + dac_offset) % 10}{payload}"


@pytest.fixture
def fgts():
    return FGTSPayment(
        revenue_code="418", contributor_type="CNPJ", contributor_id="12345678000195",
        contributor_name="Empresa Contribuinte", barcode=_fgts_barcode(),
        fgts_identifier="FGTS-001", seal_number="LACRE-1", seal_digit="D1",
        payment_date=date(2026, 12, 18), payment_amount=Decimal("12.01"),
        payer_reference="FGTS-01", due_date=date(2026, 12, 20),
    )


def test_sicoob_fgts_writes_o_w1_sequences_offsets_and_totals(remittance, fgts):
    cnpj = replace(fgts, revenue_code="0418")
    cei = replace(
        fgts, revenue_code="604", contributor_type="CEI", contributor_id="123456789012",
        payer_reference="FGTS-02", payment_amount=Decimal("0.99"),
        barcode=_fgts_barcode(99),
    )

    result = generate(replace(remittance, payments=(cnpj, cei)))

    assert result.errors == ()
    header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer))
    assert header[:8] == "75600000" and header[163:166] == "087"
    assert batch[:17] == "75600011C2211012 " and batch[222:240] == "01" + " " * 16
    assert (first_o[8:17], first_w1[8:16], second_o[8:17], second_w1[8:16]) == (
        "00001O000", "00002W19", "00003O000", "00004W19",
    )
    assert first_o[:61] == "7560001300001O000" + cnpj.barcode
    assert second_o[:61] == "7560001300003O000" + cei.barcode
    assert first_o[61:91] == second_o[61:91] == " " * 30
    assert first_o[91:122] == "2012202618122026000000000001201"
    assert first_w1[176:178] == second_w1[176:178] == "01"
    assert first_w1[178:184] == "0418  "
    assert second_w1[178:184] == "0604  "
    assert first_w1[184:200] == "01" + cnpj.contributor_id
    assert second_w1[184:200] == "04" + "00" + cei.contributor_id
    assert first_w1[200:227] == (
        fgts.fgts_identifier.ljust(16) + fgts.seal_number.ljust(9) + fgts.seal_digit
    )
    assert second_w1[200:227] == first_w1[200:227]
    assert subtotal[17:41] == "000006000000000000001300"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("concessionaire_name", ["", "Caixa preenchida", "X" * 31])
def test_sicoob_fgts_ignores_concessionaire_name_in_o(remittance, fgts, concessionaire_name):
    result = generate(replace(remittance, payments=(replace(fgts, concessionaire_name=concessionaire_name),)))

    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][61:91] == " " * 30


@pytest.mark.parametrize("indicator", ["6", "8"])
@pytest.mark.parametrize("short,complete,agreement", [
    ("418", "0418", "0181"), ("604", "0604", "0181"), ("327", "0327", "0182"),
    ("337", "0337", "0182"), ("345", "0345", "0182"),
])
def test_sicoob_fgts_normalizes_documented_revenue_codes(remittance, fgts, short, complete, agreement, indicator):
    barcode = _fgts_barcode(agreement=agreement, indicator=indicator)
    for revenue_code in (short, complete):
        guide = replace(fgts, revenue_code=revenue_code, barcode=barcode)
        result = generate(replace(remittance, payments=(guide,)))
        assert result.errors == ()
        _, _, segment_o, segment_w1, *_ = result.content.decode("ascii").splitlines()
        assert segment_o[17:61] == barcode
        assert segment_w1[178:184] == complete + "  "


@pytest.mark.parametrize("revenue_code,barcode", [
    pytest.param("418", _fgts_barcode(segment="4"), id="segmento-telecom"),
    pytest.param("418", _fgts_barcode(indicator="7"), id="indicador-7"),
    pytest.param("418", _fgts_barcode(dac_offset=1), id="dac-alterado"),
    pytest.param("418", _fgts_barcode(1202), id="valor-divergente"),
    pytest.param("418", _fgts_barcode(agreement="0182"), id="convenio-0182"),
    pytest.param("327", _fgts_barcode(agreement="0181"), id="convenio-0181"),
])
def test_sicoob_fgts_rejects_invalid_barcode_atomically(remittance, fgts, revenue_code, barcode):
    invalid = replace(fgts, revenue_code=revenue_code, barcode=barcode, payer_reference="FGTS-barcode-inv")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("barcode", invalid.payer_reference)]


@pytest.mark.parametrize("revenue_code", ["0417", "4180", "0000", "0605", "0181", "418A"])
def test_sicoob_fgts_rejects_uncontracted_revenue_atomically(remittance, fgts, revenue_code):
    invalid = replace(fgts, revenue_code=revenue_code, payer_reference="FGTS-receita-invalida")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"payment_amount": Decimal("0"), "barcode": ""}, "payment_amount"),
    ({"barcode": "8" * 43}, "barcode"), ({"barcode": "8" * 48}, "barcode"),
    ({"barcode": "1" + "0" * 43}, "barcode"), ({"due_date": None}, "due_date"),
    ({"payment_date": None}, "payment_date"), ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payer_reference": "x" * 21}, "payer_reference"), ({"our_number": "x" * 21}, "our_number"),
    ({"contributor_type": "CPF"}, "contributor_type"), ({"contributor_id": "1" * 13}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": "1" * 14}, "contributor_id"),
    ({"fgts_identifier": ""}, "fgts_identifier"), ({"fgts_identifier": "x" * 17}, "fgts_identifier"),
    ({"seal_number": ""}, "seal_number"), ({"seal_number": "x" * 10}, "seal_number"),
    ({"seal_digit": ""}, "seal_digit"), ({"seal_digit": "x" * 3}, "seal_digit"),
])
def test_sicoob_fgts_validates_o_w1_fields_atomically(remittance, fgts, changes, field):
    invalid = replace(fgts, **{"payer_reference": "FGTS-invalida", **changes})

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_sicoob_fgts_requires_an_exclusive_batch(remittance, fgts, pix, concession, boleto, gps, darf, darf_simples):
    account, = remittance.payments
    for other in (account, pix, concession, boleto, gps, darf, darf_simples):
        for payments in ((fgts, other), (other, fgts)):
            last = payments[-1]
            reference = last.reference if isinstance(last, (AccountPayment, PixTransferPayment)) else last.payer_reference
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_sicoob_fgts_limit_is_49999_guides_with_two_physical_details(remittance, fgts):
    within_limit = (replace(fgts, barcode="", payer_reference="FGTS-invalida"),) + (fgts,) * 49998

    result = generate(replace(remittance, payments=within_limit))
    assert [(error.field, error.reference) for error in result.errors] == [("barcode", "FGTS-invalida")]

    result = generate(replace(remittance, payments=within_limit + (fgts,)))
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="7569" + "1" * 40, beneficiary_name="João", due_date=date(2026, 12, 16),
        title_amount=Decimal("25.22"), discount=Decimal("0.10"), addition=Decimal("0.01"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("25.13"),
        payer_reference="ref-ação", our_number="nF-001", payer=IdentifiedParty("Comércio CE", "01234567000189"),
        beneficiary=IdentifiedParty("João", "01234567890"),
    )


@pytest.mark.parametrize("global_dda", [False, True])
def test_dda_boleto_details_and_totals(remittance, boleto, global_dda):
    linked = replace(boleto, dda_linked=True, payer=IdentifiedParty("Agregador", "12345678901"))
    ordinary = replace(boleto, payer_reference="ref-2")
    result = generate(replace(remittance, payments=(linked, ordinary)), dda=global_dda)
    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(record) == 240 for record in details)
    assert [record[8:13] for record in details] == [f"{i:05d}" for i in range(1, len(details) + 1)]
    assert [record[13:17] for record in details] == ["J000", "J 01", "J 00", "J000", "J 01"] + ["J 00"] * global_dda
    assert details[1][17:19] == details[4][17:19] == "52"
    assert details[2] == (
        "7560001300003J 0053" + "2001234567000189" + "COMERCIO CE".ljust(40)
        + "1000012345678901" + "AGREGADOR".ljust(40) + " " * 109
    )
    if global_dda:
        assert details[5][13:19] == "J 0053" and details[5][75:131] == details[4][19:75]
    assert int(subtotal[17:23]) == len(details) + 2
    assert int(subtotal[23:41]) == 5026
    assert int(trailer[23:29]) == len(details) + 4


@pytest.mark.parametrize("global_dda,field", [(False, "dda_linked"), (True, "dda")])
def test_dda_rejects_qr(remittance, boleto, global_dda, field):
    qr = replace(boleto, pix_key="chave@example.com", pix_txid="Tx1", dda_linked=not global_dda)
    result = generate(replace(remittance, payments=(qr,)), dda=global_dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, qr.payer_reference)


def test_dda_rejects_non_boleto_and_non_boolean(remittance, boleto):
    account = generate(remittance, dda=True)
    assert account.content is None and account.errors[0].field == "payments"
    batch = replace(remittance, payments=(boleto,))
    invalid_global = generate(batch, dda=1)
    assert invalid_global.content is None and invalid_global.errors[0].field == "dda"
    invalid = replace(boleto, dda_linked=1, payer_reference="ref-2")
    result = generate(replace(batch, payments=(boleto, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("dda_linked", "ref-2")


@pytest.mark.parametrize("issuer,form,debit", [("756", "30", "  "), ("341", "31", "  ")])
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
    assert j52 == "7560001300002J 0152" + parties + "0" * 16 + " " * 93
    assert j52_2 == "7560001300004J 0152" + parties + "2012345678000195" + "AVALISTA".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000005026"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "3419" + "0" * 40}, "barcode"),
    ({"barcode": "7568" + "0" * 40}, "barcode"),
    ({"barcode": "7569"}, "barcode"),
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


@pytest.fixture
def qr_boleto(boleto):
    return replace(
        boleto, barcode="75691166200000025221111111111111111111111111",
        pix_key="Chave@Exemplo.com", pix_txid="Tx1",
    )


def test_sicoob_qr_static_and_dynamic_positions_and_totals(remittance, qr_boleto):
    url = "pix.exemplo.com.br/cob/token"
    txid = "Tx2" * 10
    dynamic = replace(
        qr_boleto, barcode="34191166200000000012222222222222222222222222",
        pix_key=url, pix_txid=txid, title_amount=Decimal("0.01"),
        discount=Decimal("0"), addition=Decimal("0"), payment_amount=Decimal("0.01"),
        payer_reference="", our_number="",
    )
    result = generate(replace(remittance, payments=(qr_boleto, dynamic)))

    assert result.errors == ()
    header, batch, j1, pix1, j2, pix2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, j1, pix1, j2, pix2, subtotal, trailer))
    assert header[163:166] == "087"
    assert batch[:17] == "75600011C2047040 "
    assert batch[222:230] == " " * 8
    assert j1[:99] == "7560001300001J000" + qr_boleto.barcode + "JOAO".ljust(30) + "16122026"
    assert j1[99:182] == (
        "000000000002522" + "000000000000010" + "000000000000001" + "15122026" + "000000000002513" + "0" * 15
    )
    assert j2[:99] == "7560001300003J000" + dynamic.barcode + "JOAO".ljust(30) + "16122026"
    assert j2[99:182] == "000000000000001" + "0" * 30 + "15122026" + "000000000000001" + "0" * 15
    assert j2[182:222] == " " * 40
    parties = "2001234567000189" + "COMERCIO CE".ljust(40) + "1000001234567890" + "JOAO".ljust(40)
    assert pix1[:131] == "7560001300002J 0152" + parties
    assert pix2[:131] == "7560001300004J 0152" + parties
    assert pix1[131:210] == "Chave@Exemplo.com".ljust(79)
    assert pix1[210:240] == "Tx1".ljust(30)
    assert pix2[131:210] == url.ljust(79) and pix2[210:240] == txid
    assert subtotal[17:41] == "000006000000000000002514"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("field,value", [
    ("pix_key", None),
    ("pix_key", ""),
    ("pix_key", " " * 3),
    ("pix_key", "Chavé"),
    ("pix_key", "sem-formato-pix"),
    ("pix_key", "pix.exemplo.com.br/cob/" + "A" * 57),
    ("pix_txid", None),
    ("pix_txid", ""),
    ("pix_txid", "***"),
    ("pix_txid", "Tx\t1"),
    ("pix_txid", "T" * 31),
    ("barcode", ""),
    ("barcode", " " * 44),
    ("barcode", "0" * 44),
    ("barcode", "7569" + "1" * 39),
    ("barcode", "7569" + "A" * 40),
    ("sacador_avalista", IdentifiedParty("Avalista", "12345678000195")),
    ("title_amount", Decimal("0")),
    ("payment_amount", Decimal("0")),
    ("payment_amount", Decimal("25.14")),
])
def test_sicoob_qr_rejects_invalid_second_charge_atomically(remittance, qr_boleto, field, value):
    invalid = replace(qr_boleto, payer_reference="QR-2", **{field: value})
    result = generate(replace(remittance, payments=(qr_boleto, invalid)))

    assert result.content is None
    diagnostic, = result.errors
    assert (diagnostic.code, diagnostic.field, diagnostic.reference) == ("invalid_field", field, "QR-2")


@pytest.mark.parametrize("issuer", ["756", "341"])
def test_sicoob_qr_rejects_mixed_boleto_forms_in_both_orders(remittance, boleto, qr_boleto, issuer):
    conventional = replace(boleto, barcode=issuer + boleto.barcode[3:], payer_reference="Boleto")
    for payments in ((qr_boleto, conventional), (conventional, qr_boleto)):
        result = generate(replace(remittance, payments=payments))

        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.code, diagnostic.field, diagnostic.reference) == (
            "invalid_field", "barcode", payments[1].payer_reference,
        )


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


def test_sicoob_payroll_writes_c30_01_045_with_required_payroll_name(remittance):
    """Catches the payroll path falling back to the supplier C/20 header."""
    first, = remittance.payments
    second = replace(first, amount=Decimal("14.99"), reference="NF-b")

    result = generate_payroll(
        replace(remittance, payments=(first, second)), payroll_name="Folha dezembro",
    )

    assert result.errors == ()
    header, batch, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, a2, b2, subtotal, trailer)] == [240] * 8
    assert header[:17] == "75600000" + " " * 9
    assert batch[:17] == "75600011C3001045 "
    assert batch[17:102] == header[17:102]
    assert batch[102:142] == "FOLHA DEZEMBRO".ljust(40)
    assert batch[142:] == " " * 30 + "00000" + " " * 35 + "00000000  01" + " " * 16
    assert a[:43] == "7560001300001A0000007560012340000000045678X"
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert b[:32] == "7560001300002B   100001234567890"
    assert a2[8:14] == "00003A" and b2[8:32] == "00004B   100001234567890"
    assert subtotal == "75600015" + " " * 9 + "000006000000000000004012" + "0" * 24 + " " * 175
    assert trailer == "75699999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code=chamber, transfer_code=purpose,
    )


@pytest.mark.parametrize("payroll_name", ["", " FOLHA", "0" * 40, "F" * 41, None])
def test_sicoob_payroll_rejects_non_identifiable_name(remittance, payroll_name):
    result = generate_payroll(remittance, payroll_name=payroll_name)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payroll_name", None)]


def test_sicoob_payroll_rejects_non_internal_or_unserialized_payments_atomically(remittance, concession):
    first, = remittance.payments
    for invalid, field in [
        (replace(first, ispb="12345678", reference="ISPB"), "ispb"),
        (replace(first, bb_conventional_b=True, reference="BB-B"), "bb_conventional_b"),
        (replace(first, clearing_house_code="018", reference="CAMARA"), "clearing_house_code"),
        (replace(first, transfer_code="00010", reference="FINALIDADE"), "transfer_code"),
        (external(first, "TED", "018", "00010"), "transfer_method"),
    ]:
        result = generate_payroll(
            replace(remittance, payments=(first, invalid)), payroll_name="Folha dezembro",
        )

        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]

    result = generate_payroll(replace(remittance, payments=(concession,)), payroll_name="Folha dezembro")
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", concession.payer_reference)]


def test_sicoob_payroll_rejects_dda_and_uses_its_own_limit(remittance):
    result = generate_payroll(remittance, payroll_name="Folha dezembro", dda=True)
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("dda", None)]

    too_many = replace(remittance, payments=remittance.payments * 50000)
    result = generate_payroll(too_many, payroll_name="Folha dezembro")
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]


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


def test_sicoob_internal_savings_uses_form_05_and_conventional_a_b(remittance):
    """Catches savings being serialized as a current-account credit (01)."""
    first, = remittance.payments
    savings_account = replace(first.beneficiary.bank_account, account_type="03")
    savings = replace(
        first, beneficiary=replace(first.beneficiary, bank_account=savings_account), reference="POUP-01",
    )

    result = generate(replace(remittance, payments=(savings,)))

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "75600011C2005045 "
    assert batch[222:] == "01" + " " * 16
    assert a[:43] == "7560001300001A0000007560012340000000045678X"
    assert a[43:93] == "JOAO".ljust(30) + "POUP-01".ljust(20)
    assert a[217:] == " " * 12 + "0" + " " * 10
    assert b[:32] == "7560001300002B   100001234567890"
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_sicoob_same_holder_ted_uses_form_43_and_preserves_a_b(remittance):
    """Catches a TED of the company being emitted as supplier TED (41)."""
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    own_ted = replace(ted, beneficiary=replace(ted.beneficiary, tax_id=remittance.company.tax_id))

    result = generate(replace(remittance, payments=(own_ted,)))

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "75600011C2043045 "
    assert batch[222:] == "01" + " " * 16
    assert a[:43] == "7560001300001A00001834100123 0000000045678X"
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert a[217:] == "  00010" + " " * 5 + "0" + " " * 10
    assert b[:32] == "7560001300002B   201234567000189"
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_sicoob_rejects_same_holder_ted_without_an_external_compe_bank(remittance):
    """Catches form 43 being emitted with the invalid COMPE bank 000."""
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    invalid = replace(
        ted,
        beneficiary=replace(
            ted.beneficiary,
            tax_id=remittance.company.tax_id,
            bank_account=replace(ted.beneficiary.bank_account, bank_code="000"),
        ),
        reference="TED-SEM-BANCO",
    )

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("bank_code", invalid.reference)]


def test_sicoob_uses_form_43_for_same_holder_cpf_ted(remittance):
    """Catches form 43 only recognizing company CNPJ values."""
    company = replace(remittance.company, tax_id="01234567890")
    ted = external(remittance.payments[0], "TED", "018", "00010")
    own_ted = replace(ted, beneficiary=replace(ted.beneficiary, tax_id=company.tax_id))

    result = generate(replace(remittance, company=company, payments=(own_ted,)))

    assert result.errors == ()
    _, batch, _, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == "43045"
    assert b[17:32] == "100001234567890"


def test_sicoob_rejects_internal_savings_outside_internal_chamber(remittance):
    """Catches savings form 05 accepting a TED clearing chamber."""
    first, = remittance.payments
    invalid = replace(
        first,
        beneficiary=replace(
            first.beneficiary, bank_account=replace(first.beneficiary.bank_account, account_type="03"),
        ),
        clearing_house_code="018",
        reference="POUP-CAMARA",
    )

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("clearing_house_code", invalid.reference)]


@pytest.mark.parametrize(
    ("kind", "reverse"), (("01_05", False), ("01_05", True), ("41_43", False), ("41_43", True)),
)
def test_sicoob_rejects_mixed_account_forms_atomically(remittance, kind, reverse):
    """Catches a last payment silently replacing the form declared by the batch."""
    first, = remittance.payments
    savings = replace(
        first,
        beneficiary=replace(first.beneficiary, bank_account=replace(first.beneficiary.bank_account, account_type="03")),
        reference="POUP-MISTA",
    )
    supplier_ted = external(first, "TED", "018", "00010")
    own_ted = replace(
        supplier_ted, beneficiary=replace(supplier_ted.beneficiary, tax_id=remittance.company.tax_id), reference="TED-PROPRIA",
    )
    valid, invalid = (first, savings) if kind == "01_05" else (supplier_ted, own_ted)
    first_payment, second_payment = (invalid, valid) if reverse else (valid, invalid)

    result = generate(replace(remittance, payments=(first_payment, second_payment)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", second_payment.reference)]


@pytest.mark.parametrize("kind,field,reference", (
    ("conta_pagamento", "account_type", "CONTA-PG"),
    ("conta_pagamento_bruta", "payment_account_number", "PAG-BRUTA"),
    ("ispb", "ispb", "ISPB-INV"),
))
def test_sicoob_rejects_uncontracted_conventional_account_data(remittance, kind, field, reference):
    """Catches conventional fields being silently ignored outside the documented forms."""
    first, = remittance.payments
    if kind == "conta_pagamento":
        invalid = replace(
            first,
            beneficiary=replace(first.beneficiary, bank_account=replace(first.beneficiary.bank_account, account_type="02")),
        )
    elif kind == "conta_pagamento_bruta":
        invalid = replace(
            first,
            beneficiary=replace(
                first.beneficiary,
                bank_account=replace(first.beneficiary.bank_account, payment_account_number="12345678901234567890"),
            ),
        )
    else:
        invalid = replace(first, ispb="12345678")
    invalid = replace(invalid, reference=reference)

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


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
