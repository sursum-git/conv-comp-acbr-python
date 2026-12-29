from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, DarfPayment, DarfSimplesPayment,
    GpsPayment, IdentifiedParty, PaymentRemittance,
)


@pytest.fixture
def remittance():
    company = Company("Comércio Sul", "12345678000195", BankAccount("041", "1234", "0", "547", "6"), "0042")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("041", "4321", "0", "123", "8", "0"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-1234567890123456", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.BanrisulPagForGenerator().generate(remittance)


def cancel_concession(remittance, *, agreement="0042", last_sequence=77):
    return pagfor.BanrisulPagForGenerator().generate_concession_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def cancel_transfer(remittance, *, agreement="0042", last_sequence=77):
    return pagfor.BanrisulPagForGenerator().generate_transfer_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "03"}, "account_type"),
    ({"account_type": "02"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_banrisul_rejects_unrepresented_origin_across_operations(remittance, changes, field):
    generator = pagfor.BanrisulPagForGenerator()
    origin = replace(remittance.company.bank_account, **changes)
    batch = replace(remittance, company=replace(remittance.company, bank_account=origin))
    payroll = replace(batch, payments=(pagfor.BanrisulPayrollPayment(batch.payments[0]),))
    cancellation = {"original_agreement_code": "0042", "last_file_sequence": 77}
    results = (
        generator.generate(batch),
        generator.generate_transfer_cancellation(batch, **cancellation),
        generator.generate_payroll(payroll),
        generator.generate_batches((batch,)),
        generator.generate_batches((payroll,), operations=("payroll",)),
    )
    assert all(result.content is None and result.errors[0].field == field for result in results)


def test_banrisul_accepts_explicit_checking_origin(remittance):
    origin = replace(remittance.company.bank_account, account_type="01")
    batch = replace(remittance, company=replace(remittance.company, bank_account=origin))
    generator = pagfor.BanrisulPagForGenerator()
    assert generator.generate(batch).errors == ()
    assert generator.generate_batches((batch,)).errors == ()


@pytest.fixture
def order_payment():
    return pagfor.BanrisulOrderPayment(
        beneficiary=IdentifiedParty("José da Silva", "01234567890"),
        withdrawal_branch="4321",
        address=pagfor.PostalAddress(
            street="Rua São José", number="123", complement="Apto 42", neighborhood="Centro",
            city="Porto Alegre", postal_code="90000000", state="RS",
        ),
        due_date=date(2026, 12, 20),
        nominal_amount=Decimal("25.50"),
        payment_date=date(2026, 12, 15),
        payment_amount=Decimal("19.95"),
        reference="OP-123",
    )


def test_order_payment_writes_banripag_form_10_a_and_b(remittance, order_payment):
    second = replace(order_payment, reference="OP-2", payment_amount=Decimal("0.05"))

    result = generate(replace(remittance, payments=(order_payment, second)))

    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 8
    _, batch, a, b, a2, b2, subtotal, trailer = records
    assert batch[:17] == "04100011C2010107 "
    assert a[:43] == (
        "0410001300001A000" + "000" + "041" + "04321" + "0" + "0" * 12 + "00"
    )
    assert a[43:104] == "JOSE DA SILVA".ljust(30) + "OP-123".ljust(20) + "15122026BRL"
    assert a[104:134] == "0" * 15 + "000000000001995"
    assert b[:32] == "0410001300002B   100001234567890"
    assert b[32:127] == (
        "RUA SAO JOSE".ljust(30) + "123".ljust(5) + "APTO 42".ljust(15) + "CENTRO".ljust(15)
        + "PORTO ALEGRE".ljust(20) + "90000" + "000" + "RS"
    )
    assert b[127:] == (
        "20122026" + "000000000002550" + "0" * 60 + " " * 15 + "0" + " " * 14
    )
    assert a2[8:43] == "00003" + a[13:43]
    assert b2[8:32] == "00004B   100001234567890"
    assert subtotal[17:41] == "000006000000000000002000"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"beneficiary": IdentifiedParty("", "01234567890")}, "beneficiary.name"),
    ({"beneficiary": IdentifiedParty("José", "0" * 11)}, "tax_id"),
    ({"withdrawal_branch": "0000"}, "withdrawal_branch"),
    ({"address": None}, "address"),
    ({"address": pagfor.PostalAddress("", "123", "Porto Alegre", "90000000", "RS")}, "street"),
    ({"address": pagfor.PostalAddress("Rua Um", "123", "Porto Alegre", "00000000", "RS")}, "postal_code"),
    ({"address": pagfor.PostalAddress("Rua Um", "123", "Porto Alegre", "90000000", "R1")}, "state"),
    ({"due_date": None}, "due_date"),
    ({"payment_date": date(2026, 12, 9)}, "payment_date"),
    ({"nominal_amount": Decimal("0")}, "nominal_amount"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"reference": ""}, "reference"),
])
def test_order_payment_rejects_invalid_data_atomically(remittance, order_payment, changes, field):
    invalid = replace(order_payment, **{"reference": "OP-2", **changes})

    result = generate(replace(remittance, payments=(order_payment, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_order_payment_allows_blank_optional_address_fields(remittance, order_payment):
    payment = replace(order_payment, address=replace(order_payment.address, complement="", neighborhood=""))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    detail_b = result.content.decode("ascii").split("\r\n")[3]
    assert detail_b[67:97] == " " * 30


def test_order_payment_pads_a_banrisul_withdrawal_branch(remittance, order_payment):
    payment = replace(order_payment, withdrawal_branch="321")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    detail_a = result.content.decode("ascii").split("\r\n")[2]
    assert detail_a[23:29] == "003210"


@pytest.mark.parametrize("order_first", [False, True])
def test_order_payment_requires_its_own_batch(remittance, order_payment, order_first):
    account, = remittance.payments
    payments = (order_payment, account) if order_first else (account, order_payment)

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    error, = result.errors
    expected_reference = account.reference if order_first else order_payment.reference
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", expected_reference)


def test_account_payment_does_not_accept_banrisul_order_payment_method(remittance):
    account, = remittance.payments
    payment = replace(account, transfer_method="OP")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", payment.reference)


@pytest.fixture
def pix(remittance):
    account, = remittance.payments
    return pagfor.PixTransferPayment(IdentifiedParty("José", "01234567890"), account.payment_date,
                                     account.amount, account.reference, "Financeiro@Exemplo.com")


@pytest.mark.parametrize("fixture_name", ["account", "pix", "pix_by_account"])
def test_transfer_alpha_cnpj_preserved_in_inclusion_and_cancellation(remittance, request, fixture_name):
    payment = remittance.payments[0] if fixture_name == "account" else request.getfixturevalue(fixture_name)
    company_id, beneficiary_id = "12ABC34501DE35", "23DEF45602FG42"
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=beneficiary_id))
    remittance = replace(remittance, company=replace(remittance.company, tax_id=company_id), payments=(payment,))

    initial = generate(remittance)
    cancellation = cancel_transfer(remittance)

    assert not initial.errors and not cancellation.errors
    before = initial.content.decode("ascii").splitlines()
    after = cancellation.content.decode("ascii").splitlines()
    assert before[0][17:32] == before[1][17:32] == "2" + company_id
    assert before[3][17:32] == "2" + beneficiary_id
    assert after[3] == before[3] and after[2][14:17] == "999"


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


@pytest.fixture
def pix_by_account(pix):
    beneficiary = Beneficiary("José", "01234567890", BankAccount("341", "4321", " ", "123", "x", None, "01"))
    return replace(pix, pix_key=None, beneficiary=beneficiary)


@pytest.mark.parametrize("kind,tax_id,registration,combined,dv,txid", [
    ("01", "01234567890", "100001234567890", None, " ", None),
    ("03", "12345678000195", "212345678000195", "0", "0", "Ab1" * 11 + "X9"),
    ("02", "01234567890", "100001234567890", " ", " ", ""),
])
def test_pix_b05_and_key_share_batch(remittance, pix, pix_by_account, kind, tax_id, registration, combined, dv, txid):
    account = replace(pix_by_account.beneficiary.bank_account, account_type=kind, branch_account_digit=combined)
    beneficiary = replace(pix_by_account.beneficiary, bank_account=account, tax_id=tax_id)
    payment = replace(pix_by_account, beneficiary=beneficiary, pix_txid=txid)
    by_key = replace(pix, amount=Decimal("0.05"), ispb="01234567")

    result = generate(replace(remittance, payments=(payment, by_key)))

    assert result.errors == ()
    _, batch, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert batch[:17] == "04100011C2045107 "
    assert a[:73] == "0410001300001A00000934104321 000000000123X" + dv + "JOSE".ljust(30)
    assert b == "0410001300002B05 " + registration + (txid or "").ljust(35) + kind + " " * 171
    assert a2[8:43] == "00003A000888" + "0" * 8 + " " + "0" * 12 + "  "
    assert b2[8:17] == "00004B02 " and b2[226:] == "      01234567"
    assert subtotal[17:41] == "000006000000000000002000"
    assert trailer[17:29] == "000001000008"


def test_pix_b05_by_ispb_uses_chamber_888_and_preserves_compe(remittance, pix_by_account):
    payment = replace(pix_by_account, ispb="01234567", pix_txid="TXID-ISP B05")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, _, detail_a, detail_b, *_ = result.content.decode("ascii").split("\r\n")
    assert detail_a[17:43] == "88834104321 000000000123X "
    assert detail_b == (
        "0410001300002B05 100001234567890TXID-ISP B05".ljust(67) + "01" + " " * 163 + "01234567"
    )


@pytest.mark.parametrize("changes,field", [
    ({"beneficiary": IdentifiedParty("José", "01234567890")}, "beneficiary"),
    ({"message": "mensagem"}, "message"),
    ({"pix_txid": "A" * 36}, "pix_txid"),
    ({"payment_date": date(2026, 12, 9)}, "payment_date"),
])
def test_pix_b05_rejects_invalid_payment(remittance, pix, pix_by_account, changes, field):
    invalid = replace(pix_by_account, reference="B05", **changes)
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "B05")


@pytest.mark.parametrize("ispb", ["1234", "0123456A", "00000000"])
def test_pix_b05_rejects_invalid_ispb(remittance, pix, pix_by_account, ispb):
    invalid = replace(pix_by_account, reference="B05", ispb=ispb)

    result = generate(replace(remittance, payments=(pix, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "ispb", "B05")


@pytest.mark.parametrize("field,value", [
    ("bank_account", None), ("name", ""), ("name", "  "), ("tax_id", ""),
    ("tax_id", "0" * 11), ("tax_id", "0" * 14), ("tax_id", "123"),
])
def test_pix_b05_requires_identified_beneficiary(remittance, pix, pix_by_account, field, value):
    beneficiary = replace(pix_by_account.beneficiary, **{field: value})
    invalid = replace(pix_by_account, beneficiary=beneficiary, reference="B05")
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "B05")


@pytest.mark.parametrize("field,value", [
    ("bank_code", "000"), ("bank_code", "41"), ("branch_number", "00"), ("branch_number", ""),
    ("account_number", "000"), ("account_number", "1A"), ("account_digit", ""),
    ("branch_digit", ""), ("branch_account_digit", "1"),
    ("account_type", None), ("account_type", "05"),
])
def test_pix_b05_requires_valid_bank_details(remittance, pix, pix_by_account, field, value):
    account = replace(pix_by_account.beneficiary.bank_account, **{field: value})
    beneficiary = replace(pix_by_account.beneficiary, bank_account=account)
    invalid = replace(pix_by_account, beneficiary=beneficiary, reference="B05")
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "B05")


def test_pix_b05_by_ispb_still_requires_a_compe_code(remittance, pix, pix_by_account):
    account = replace(pix_by_account.beneficiary.bank_account, bank_code="000")
    payment = replace(
        pix_by_account, beneficiary=replace(pix_by_account.beneficiary, bank_account=account),
        reference="B05", ispb="01234567",
    )

    result = generate(replace(remittance, payments=(pix, payment)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "bank_code", "B05")


@pytest.mark.parametrize("bank,branch,number,wire", [
    ("041", "4321", "123456789", "04321 000123456789X "),
    ("041", "04321", "000123456789", "04321 000123456789X "),
    ("341", "14321", "123456789012", "14321 123456789012X "),
])
def test_pix_b05_bank_specific_account_format(remittance, pix_by_account, bank, branch, number, wire):
    account = replace(pix_by_account.beneficiary.bank_account, bank_code=bank,
                      branch_number=branch, account_number=number)
    payment = replace(pix_by_account, beneficiary=replace(pix_by_account.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").split("\r\n")[2]
    assert detail[17:43] == "009" + bank + wire


@pytest.mark.parametrize("field,value", [("branch_number", "14321"), ("account_number", "1234567890")])
def test_pix_b05_rejects_invalid_banrisul_account_prefix(remittance, pix, pix_by_account, field, value):
    account = replace(pix_by_account.beneficiary.bank_account, bank_code="041", **{field: value})
    beneficiary = replace(pix_by_account.beneficiary, bank_account=account)
    invalid = replace(pix_by_account, beneficiary=beneficiary, reference="B05")
    result = generate(replace(remittance, payments=(pix, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "B05")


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


def test_concession_cancellation_preserves_the_original_o_and_advances_nsa(remittance, concession):
    """Catches a BanriPag exclusion with wrong movement, NSA, total, or O identity."""
    original = generate(replace(remittance, payments=(concession,)))

    result = cancel_concession(replace(remittance, payments=(concession,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    original_detail = original.content.decode("ascii").splitlines()[2]
    assert header[157:166] == "000078107"
    assert batch[:17] == "04100011C2211107 "
    assert detail[:17] == "0410001300001O999"
    assert detail[17:] == original_detail[17:]
    assert subtotal[17:41] == "000003000000000000001250"
    assert trailer[17:29] == "000001000005"


def test_concession_cancellation_requires_the_original_agreement_and_next_nsa(remittance, concession):
    remittance = replace(remittance, payments=(concession,))

    assert cancel_concession(remittance, agreement="0043").errors[0].field == "original_agreement_code"
    assert cancel_concession(remittance, last_sequence=78).errors[0].field == "sequence"
    assert cancel_concession(remittance, last_sequence=0).errors[0].field == "last_file_sequence"


def test_concession_cancellation_rejects_mixed_batches_atomically(remittance, concession):
    account, = remittance.payments

    result = cancel_concession(replace(remittance, payments=(concession, account)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", account.reference)]


def test_concession_cancellation_rebuilds_sequences_and_total_for_selected_guides(remittance, concession):
    second = replace(concession, payer_reference="Ref-124", our_number="", payment_amount=Decimal("7.75"))

    result = cancel_concession(replace(remittance, payments=(concession, second)))

    assert result.errors == ()
    _, _, first, last, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert (first[:17], last[:17]) == ("0410001300001O999", "0410001300002O999")
    assert last[122:162] == "Ref-124".ljust(20) + " " * 20
    assert subtotal[17:41] == "000004000000000000002025"
    assert trailer[17:29] == "000001000006"


def test_transfer_cancellation_preserves_original_a_b_and_advances_nsa(remittance):
    """A exclusão BanriPag reapresenta A/B e muda somente o comando de A."""
    original = generate(remittance)

    result = cancel_transfer(remittance)

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    original_a, original_b = original.content.decode("ascii").splitlines()[2:4]
    assert header[157:166] == "000078107"
    assert batch[:17] == "04100011C2001107 "
    assert a[:17] == "0410001300001A999"
    assert a[17:] == original_a[17:]
    assert b == original_b
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


def test_transfer_cancellation_preserves_ted_a_b(remittance):
    payment = external(remittance.payments[0], "TED", "018", "00010")
    original = generate(replace(remittance, payments=(payment,)))

    result = cancel_transfer(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, a, b, *_ = result.content.decode("ascii").splitlines()
    original_a, original_b = original.content.decode("ascii").splitlines()[2:4]
    assert batch[:17] == "04100011C2003107 "
    assert a[:17] == "0410001300001A999"
    assert a[17:] == original_a[17:]
    assert b == original_b


@pytest.mark.parametrize("fixture_name", ["pix", "pix_by_account"])
def test_transfer_cancellation_preserves_pix_a_b(remittance, request, fixture_name):
    payment = request.getfixturevalue(fixture_name)
    original = generate(replace(remittance, payments=(payment,)))

    result = cancel_transfer(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, a, b, *_ = result.content.decode("ascii").splitlines()
    original_a, original_b = original.content.decode("ascii").splitlines()[2:4]
    assert batch[:17] == "04100011C2045107 "
    assert a[:17] == "0410001300001A999"
    assert a[17:] == original_a[17:]
    assert b == original_b


def test_transfer_cancellation_preserves_pix_b05_by_ispb_a_b(remittance, pix_by_account):
    payment = replace(pix_by_account, ispb="01234567")
    original = generate(replace(remittance, payments=(payment,)))

    result = cancel_transfer(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, detail_a, detail_b, *_ = result.content.decode("ascii").splitlines()
    original_a, original_b = original.content.decode("ascii").splitlines()[2:4]
    assert batch[:17] == "04100011C2045107 "
    assert detail_a[:17] == "0410001300001A999"
    assert detail_a[17:] == original_a[17:]
    assert detail_b == original_b


def test_transfer_cancellation_requires_original_agreement_and_next_nsa(remittance):
    assert cancel_transfer(remittance, agreement="0043").errors[0].field == "original_agreement_code"
    assert cancel_transfer(remittance, last_sequence=78).errors[0].field == "sequence"
    assert cancel_transfer(remittance, last_sequence=0).errors[0].field == "last_file_sequence"


def test_transfer_cancellation_rejects_mixed_batches_atomically(remittance, concession):
    account, = remittance.payments

    result = cancel_transfer(replace(remittance, payments=(account, concession)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [
        ("payments", concession.payer_reference),
    ]


def test_transfer_cancellation_rejects_pix_and_account_mixing_atomically(remittance, pix):
    account, = remittance.payments

    result = cancel_transfer(replace(remittance, payments=(account, pix)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", pix.reference)]


def test_transfer_cancellation_rebuilds_sequences_and_total_for_selected_payments(remittance):
    first, = remittance.payments
    second = replace(first, reference="NF-22", amount=Decimal("0.07"))

    result = cancel_transfer(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, _, a, b, a2, b2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert (a[:17], b[:17], a2[:17], b2[:17]) == (
        "0410001300001A999", "0410001300002B   ", "0410001300003A999", "0410001300004B   ",
    )
    assert a2[73:93] == "NF-22".ljust(20)
    assert subtotal[17:41] == "000006000000000000002002"
    assert trailer[17:29] == "000001000008"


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
def gps():
    return GpsPayment(
        "2100", "NIT_PIS_PASEP", "12345678901", "Comércio Sul", "112026", Decimal("14.30"),
        Decimal("1.70"), Decimal("0.25"), date(2026, 12, 15), "GPS-100", "BANCO-100",
    )


@pytest.fixture
def darf():
    return DarfPayment(
        "0561", "12345678000195", "Comércio Sul", date(2026, 11, 30), "00000000000012345",
        Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), date(2026, 12, 15),
        "DARF-100", "BANCO-101",
    )


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        "12345678000195", "Comércio Sul", date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
        Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), date(2026, 12, 15), "DAS-100", "BANCO-102",
    )


@pytest.mark.parametrize("fixture_name,form,revenue,kind,total", [
    ("gps", "17", "2100  ", "03", 1625),
    ("darf", "16", "0561  ", "01", 2050),
    ("darf_simples", "18", "6106  ", "01", 60200),
])
def test_federal_tax_writes_banripag_n_and_correct_envelope(
    remittance, request, fixture_name, form, revenue, kind, total,
):
    payment = request.getfixturevalue(fixture_name)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 5
    header, batch, detail, subtotal, trailer = records
    assert header[163:166] == "107"
    assert batch[:17] == f"04100011C22{form}012 "
    assert detail[:17] == "0410001300001N000"
    assert detail[17:37] == payment.payer_reference.ljust(20)
    assert detail[37:57] == payment.our_number.ljust(20)
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:116] == revenue and detail[116:118] == kind
    assert subtotal[17:41] == f"000003{total:018d}"
    assert trailer[17:29] == "000001000005"


def test_federal_tax_writes_n1_n2_and_n3_complements(remittance, gps, darf, darf_simples):
    gps_line = generate(replace(remittance, payments=(gps,))).content.split(b"\r\n")[2].decode()
    darf_line = generate(replace(remittance, payments=(darf,))).content.split(b"\r\n")[2].decode()
    simples_line = generate(replace(remittance, payments=(darf_simples,))).content.split(b"\r\n")[2].decode()

    assert gps_line[118:230] == (
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45
    )
    assert darf_line[118:230] == (
        "12345678000195" + "16" + "30112026" + "00000000000012345" + "000000000002000"
        + "000000000000030" + "000000000000020" + "12122026" + " " * 18
    )
    assert simples_line[118:230] == (
        "12345678000195" + "18" + "30112026" + "000000001000000" + "0000600"
        + "000000000060000" + "000000000000120" + "000000000000080" + " " * 21
    )


@pytest.mark.parametrize("name", ["gps", "darf"])
@pytest.mark.parametrize("revenue", ["1234", "01234", "123456"])
def test_federal_tax_revenue_uses_six_position_field_and_survives_cancellation(remittance, request, name, revenue):
    payment = replace(request.getfixturevalue(name), revenue_code=revenue)
    batch = replace(remittance, payments=(payment,))
    generator = pagfor.BanrisulPagForGenerator()
    inclusion = generator.generate(batch)
    cancellation = generator.generate_tax_cancellation(
        batch, original_agreement_code="0042", last_file_sequence=77,
    )

    assert inclusion.errors == cancellation.errors == ()
    source = inclusion.content.splitlines()[2]
    excluded = cancellation.content.splitlines()[2]
    assert source[110:116] == revenue.encode("ascii").ljust(6)
    assert excluded[14:17] == b"999" and excluded[17:] == source[17:]
    rows = inclusion.content.splitlines()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    returned = pagfor.parse_banrisul_tax_return(b"\r\n".join(rows) + b"\r\n")
    assert returned.batches[0].payments[0].guide.revenue_code == revenue


@pytest.mark.parametrize("name,revenue", [
    ("gps", "00000"), ("gps", "123"), ("gps", "1234567"), ("gps", "12A456"),
    ("darf", "000000"), ("darf", "06106"), ("darf", "006106"),
])
def test_federal_tax_rejects_invalid_or_simples_revenue(remittance, request, name, revenue):
    payment = replace(request.getfixturevalue(name), revenue_code=revenue)
    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None and result.errors[0].field == "revenue_code"


@pytest.mark.parametrize("first_name,second_name,reference", [
    ("gps", "darf", "DARF-100"),
    ("darf", "darf_simples", "DAS-100"),
])
def test_federal_tax_requires_a_single_guide_type(remittance, request, first_name, second_name, reference):
    result = generate(replace(
        remittance,
        payments=(request.getfixturevalue(first_name), request.getfixturevalue(second_name)),
    ))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payments", reference)


@pytest.mark.parametrize("tax_first", [False, True])
def test_federal_tax_requires_its_own_batch(remittance, gps, tax_first):
    account, = remittance.payments
    payments = (gps, account) if tax_first else (account, gps)

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    error, = result.errors
    assert error.field == "payments"
    assert error.reference == (account.reference if tax_first else gps.payer_reference)


@pytest.mark.parametrize("fixture_name,changes,field", [
    ("gps", {"revenue_code": "0000"}, "revenue_code"),
    ("gps", {"contributor_type": "UNKNOWN"}, "contributor_type"),
    ("darf", {"revenue_code": "6106"}, "revenue_code"),
    ("darf_simples", {"due_date": date(2026, 12, 12)}, "due_date"),
])
def test_federal_tax_rejects_invalid_data_atomically(remittance, request, fixture_name, changes, field):
    payment = replace(request.getfixturevalue(fixture_name), **changes)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, payment.payer_reference)


def test_federal_tax_batch_limit_is_one_n_per_guide(remittance, gps):
    result = generate(replace(remittance, payments=(gps,) * 100000))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payments", None)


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
