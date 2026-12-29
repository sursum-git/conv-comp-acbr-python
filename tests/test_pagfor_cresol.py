from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, IdentifiedParty,
    PaymentRemittance,
)


@pytest.fixture
def remittance():
    company = Company("Comércio Exemplo", "12345678000195", BankAccount("133", "1234", " ", "547", "6", "X"), "A-42")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("133", "4321", "1", "123", "8"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-1234567890123456", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.CresolPagForGenerator().generate(remittance)


@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
def test_origin_account_rejects_unrepresented_data_across_payment_modes(remittance, boleto, concession, field, value):
    account = replace(remittance.company.bank_account, **{field: value})
    company = replace(remittance.company, bank_account=account)
    invalid = replace(remittance, company=company)
    generator = pagfor.CresolPagForGenerator()
    darj = pagfor.DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "DARJ-100", "",
    )
    variants = (
        (invalid, {}),
        (replace(invalid, payments=(boleto,)), {}),
        (replace(invalid, payments=(concession,)), {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}),
        (replace(invalid, payments=(darj,)), {"darj_profile": "acbr_compatibility"}),
    )
    for batch, options in variants:
        result = generator.generate(batch, **options)
        assert result.content is None
        assert result.errors[0].field == field
    result = generator.generate_batches((invalid, invalid))
    assert result.content is None
    assert result.errors[0].field == field


def test_origin_account_explicit_current_type_preserves_bytes(remittance):
    account = replace(remittance.company.bank_account, account_type="01")
    updated = replace(remittance, company=replace(remittance.company, bank_account=account))
    assert generate(updated).content == generate(remittance).content


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="3419" + "1" * 40, beneficiary_name="Café", due_date=date(2026, 12, 18),
        title_amount=Decimal("10.00"), discount=Decimal("1.50"), addition=Decimal("0.05"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("8.55"),
        payer_reference="Fatura-á", our_number="tIT-9", payer=IdentifiedParty("Empresa", "12345678000195"),
        beneficiary=IdentifiedParty("Café", "01234567890"),
    )


@pytest.mark.parametrize("issuer,form,version,debit", [("341", "31", "040", "  "), ("133", "30", "000", "01")])
def test_cresol_boleto_layout_and_totals(remittance, boleto, issuer, form, version, debit):
    first = replace(boleto, barcode=issuer + boleto.barcode[3:])
    second = replace(
        first, payer_reference="", our_number="", sacador_avalista=IdentifiedParty("Avalista", "01234567000189"),
    )
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, j, j52, j2, j52_2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(r) == 240 for r in (header, batch, j, j52, j2, j52_2, subtotal, trailer))
    assert header[163:166] == "087"
    assert batch[:17] == "13300011C20" + form + version + " "
    assert batch[222:224] == debit
    assert j[:99] == "1330001300001J000" + first.barcode + "CAFE".ljust(30) + "18122026"
    assert j[99:182] == "00000000000100000000000000015000000000000000515122026000000000000855" + "0" * 15
    assert j[182:] == "FATURA-A".ljust(20) + "tIT-9".ljust(20) + "09" + " " * 16
    parties = "2012345678000195" + "EMPRESA".ljust(40) + "1000001234567890" + "CAFE".ljust(40)
    assert j52 == "1330001300002J 0052" + parties + "0" * 16 + " " * 93
    assert j2[8:14] == "00003J" and j2[182:222] == " " * 40
    assert j52_2 == "1330001300004J 0052" + parties + "2001234567000189" + "AVALISTA".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000001710" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1339" + "1" * 40}, "barcode"),
    ({"barcode": "3418" + "1" * 40}, "barcode"),
    ({"pix_key": "cobranca@example.com"}, "pix_key"), ({"pix_txid": "Pix"}, "pix_txid"),
    ({"sacador_avalista": IdentifiedParty("Avalista", "1")}, "sacador_avalista.tax_id"),
])
def test_second_invalid_boleto_rejects_file(remittance, boleto, changes, field):
    second = replace(boleto, payer_reference="Fatura 2", **changes)
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "Fatura 2")


def test_boleto_and_account_must_be_separate(remittance, boleto):
    account, = remittance.payments
    for payments, ref in [((account, boleto), boleto.payer_reference), ((boleto, account), account.reference)]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field, error.reference) == ("invalid_field", "payments", ref)


def test_cresol_layout_and_physical_totals(remittance):
    first, = remittance.payments
    second = replace(
        first, reference="NF-22", amount=Decimal("0.07"),
        beneficiary=replace(first.beneficiary, tax_id="01234567000189"),
    )
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(record) for record in records] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = records
    assert header[:17] == "13300000" + " " * 9
    assert batch[:17] == "13300011C2001045 "
    for record in (header, batch):
        assert record[17:52] == "212345678000195" + "A-42".ljust(20)
        assert record[52:102] == "01234 0000000005476X" + "COMERCIO EXEMPLO".ljust(30)
    assert header[102:] == "CRESOL".ljust(40) + "11012202609050300007808701600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000  01" + " " * 16
    assert a[:43] == "1330001300001A0000001330432110000000001238 "
    assert a[43:93] == "JOSE".ljust(30) + "Ref-1234567890123456"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert a2[8:14] == "00003A"
    assert a2[119:134] == "000000000000007"
    b_filler = " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0" * 7 + " " * 8
    assert b == "1330001300002B   100001234567890" + b_filler
    assert b2 == "1330001300004B   201234567000189" + b_filler
    assert subtotal == "13300015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "13399999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


@pytest.mark.parametrize("rich_b", [False, True])
def test_cresol_rejects_unrepresented_payment_ispb(remittance, rich_b):
    payment = replace(remittance.payments[0], ispb="12345678")
    entry = payment
    if rich_b:
        segment = pagfor.AcbrSupplierSegmentB(
            payment.beneficiary.tax_id, pagfor.PostalAddress("Rua", "1", "Cidade", "12345678", "SP"),
        )
        entry = pagfor.AcbrSupplierSegmentBPayment(payment, (segment,))
    result = generate(replace(remittance, payments=(entry,)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("ispb", payment.reference)]


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit="X")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        clearing_house_code=chamber, transfer_method=method, transfer_code=purpose,
    )


@pytest.mark.parametrize("method,chamber,purpose,form,wire,amount", [
    ("TED", "018", "00010", "41", "  00010", Decimal("5000")),
    ("DOC", "700", "07", "03", "07     ", Decimal("4999.99")),
])
def test_external_transfer(remittance, method, chamber, purpose, form, wire, amount):
    payment = replace(external(remittance.payments[0], method, chamber, purpose), amount=amount)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "045"
    assert a[17:43] == chamber + "34104321 0000000001238X"
    assert a[217:224] == wire


@pytest.mark.parametrize("method,changed_fields,field", [
    (None, {"reference": "X" * 21}, "reference"),
    (None, {"amount": Decimal("2.001")}, "amount"),
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"transfer_method": "PIX"}, "transfer_method"),
    (None, {"transfer_code": "01"}, "transfer_code"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("TED", {"transfer_code": "01"}, "transfer_code"),
    ("TED", {"transfer_method": None}, "transfer_method"),
    ("DOC", {"transfer_code": "00010"}, "transfer_code"),
    ("DOC", {"amount": Decimal("5000")}, "amount"),
])
def test_invalid_second_payment_is_atomic(remittance, method, changed_fields, field):
    first, = remittance.payments
    if method == "TED":
        first = external(first, method, "018", "00010")
    elif method == "DOC":
        first = external(first, method, "700", "07")
    second = replace(first, **{"reference": "NF-2", **changed_fields})
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.reference)


@pytest.mark.parametrize("first_method,second_method", [(None, "TED"), ("TED", "DOC"), ("DOC", None)])
def test_mixed_modalities_are_rejected_atomically(remittance, first_method, second_method):
    payment, = remittance.payments
    ted = external(payment, "TED", "018", "00010")
    doc = external(payment, "DOC", "700", "07")
    by_method = {None: payment, "TED": ted, "DOC": doc}
    first = by_method[first_method]
    second = replace(by_method[second_method], reference="NF-2")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", "NF-2")


def test_invalid_beneficiary_document_is_atomic(remittance):
    first, = remittance.payments
    second = replace(first, beneficiary=replace(first.beneficiary, tax_id="12"), reference="NF-2")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "tax_id", "NF-2")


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
        (replace(remittance, company=replace(company, agreement_code="X" * 21)), "agreement_code"),
        (replace(remittance, company=replace(company, agreement_code="A\n42")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="756"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field) == ("invalid_field", field)


@pytest.mark.parametrize("dda", [False, True])
def test_dda_adds_one_j53_per_selected_boleto(remittance, boleto, dda):
    plain = boleto
    linked = replace(plain, dda_linked=True, payer=IdentifiedParty("Agregador", "01234567890"))
    envelope = replace(remittance, payments=(linked, plain))
    result = pagfor.CresolPagForGenerator().generate(envelope, dda=dda)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    details = rows[2:-2]
    assert all(len(row) == 240 for row in rows)
    codes = ["J000", "J 0052", "J 0053", "J000", "J 0052"] + (["J 0053"] if dda else [])
    assert len(details) == len(codes)
    for sequence, (row, code) in enumerate(zip(details, codes), 1):
        assert row.startswith(f"13300013{sequence:05d}{code}")
    company = "2012345678000195" + "COMERCIO EXEMPLO".ljust(40)
    assert details[2][19:] == company + "1000001234567890" + "AGREGADOR".ljust(40) + " " * 109
    if dda:
        assert details[5][19:] == company + details[4][19:75] + " " * 109
    assert rows[-2][17:41] == f"{len(details) + 2:06d}000000000000001710"
    assert rows[-1][17:29] == f"000001{len(rows):06d}"


@pytest.mark.parametrize("invalid", [0, 1, None, "false"])
def test_invalid_dda_flag_rejects_remittance(remittance, boleto, invalid):
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=(boleto,)), dda=invalid)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "dda")


@pytest.mark.parametrize("dda", [False, True])
@pytest.mark.parametrize("invalid", [0, 1, None, "false"])
def test_invalid_dda_linked_on_second_boleto_rejects_whole_file(remittance, boleto, dda, invalid):
    second = replace(boleto, payer_reference="NF-2", dda_linked=invalid)
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=(boleto, second)), dda=dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "dda_linked", "NF-2")


def test_one_linked_boleto_fits_99999_physical_details(remittance, boleto):
    linked = replace(boleto, dda_linked=True)
    result = generate(replace(remittance, payments=(boleto,) * 49998 + (linked,)))
    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[-3][8:19] == b"99999J 0053"
    assert rows[-2][17:23] == b"100001" and rows[-1][17:29] == b"000001100003"


def test_two_linked_boletos_exceed_capacity_before_header(remittance, boleto, monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_supplier._record", unexpected_record)
    linked = replace(boleto, dda_linked=True)
    result = generate(replace(remittance, payments=(boleto,) * 49997 + (linked, linked)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "payments")


@pytest.fixture
def concession():
    return ConcessionPayment(
        "82680000000180700010000000000000000000000001", "Águas do Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1", "nosso-1",
    )


def acbr_concession(remittance, **options):
    settings = {
        "concession_profile": "acbr_compatibility",
        "concession_service": "22",
        "concession_form": "11",
    }
    settings.update(options)
    return pagfor.CresolPagForGenerator().generate(remittance, **settings)


@pytest.mark.parametrize("service,form,version,indicator,debit", [
    ("22", "11", "012", None, "01"), ("20", "13", "000", "03", "03"),
    ("30", "16", "012", "02", "02"), ("98", "31", "040", "02", "  "),
])
def test_acbr_compatibility_concession_serializes_generic_o(
    remittance, concession, service, form, version, indicator, debit,
):
    second = replace(
        concession, barcode="82600000000000500010000000000000000000000001",
        payer_reference="guia-2", payment_amount=Decimal("0.05"), our_number="",
    )
    result = acbr_concession(
        replace(remittance, payments=(concession, second)),
        concession_service=service, concession_form=form, concession_debit_indicator=indicator,
    )

    assert result.errors == ()
    header, batch, first, other, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, first, other, subtotal, trailer))
    assert header[163:166] == "087"
    assert batch[:17] == f"13300011C{service}{form}{version} "
    assert batch[222:224] == ("  " if form == "31" else debit)
    assert first == (
        "1330001300001O000" + concession.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + "nosso-1".ljust(20) + " " * 78
    )
    assert other[8:17] == "00002O000"
    assert other[107:] == "000000000000005" + "guia-2".ljust(20) + " " * 98
    assert subtotal[17:41] == "000004000000000000001812"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("profile,service,form,indicator,field", [
    (None, "22", "11", None, "concession_profile"),
    ("outro", "22", "11", None, "concession_profile"),
    ("acbr_compatibility", None, "11", None, "concession_service"),
    ("acbr_compatibility", "99", "11", None, "concession_service"),
    ("acbr_compatibility", [], "11", None, "concession_service"),
    ("acbr_compatibility", "22", None, None, "concession_form"),
    ("acbr_compatibility", "22", "99", None, "concession_form"),
    ("acbr_compatibility", "22", {}, None, "concession_form"),
    ("acbr_compatibility", "22", "11", "04", "concession_debit_indicator"),
])
def test_acbr_compatibility_validates_its_options(remittance, concession, profile, service, form, indicator, field):
    result = pagfor.CresolPagForGenerator().generate(
        replace(remittance, payments=(concession,)),
        concession_profile=profile,
        concession_service=service,
        concession_form=form,
        concession_debit_indicator=indicator,
    )

    assert result.content is None
    assert result.errors[0].field == field


def test_concession_without_the_opt_in_profile_remains_rejected(remittance, concession):
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=(concession,)))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_acbr_compatibility_requires_an_o_only_lot_and_rejects_dda(remittance, concession, boleto):
    account, = remittance.payments
    options = {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}
    for payments, reference in [((account,), account.reference), ((concession, account), account.reference)]:
        result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=payments), **options)
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=(concession,)), dda=True, **options)
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_cresol_darj_profile_cannot_combine_with_concession_options(remittance):
    darj = pagfor.DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "DARJ-100", "",
    )

    result = pagfor.CresolPagForGenerator().generate(
        replace(remittance, payments=(darj,)), darj_profile="acbr_compatibility",
        concession_profile="acbr_compatibility",
    )

    assert result.content is None
    assert result.errors[0].field == "darj_profile"


def test_acbr_compatibility_rejects_an_invalid_second_o_atomically(remittance, concession):
    invalid = replace(concession, barcode="7" * 44, payer_reference="guia-2")
    result = acbr_concession(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", "guia-2")


def test_acbr_compatibility_checks_the_o_limit_before_writing(remittance, concession, monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_supplier._record", unexpected_record)
    result = acbr_concession(replace(remittance, payments=(concession,) * 100000))
    assert result.content is None
    assert result.errors[0].field == "payments"
