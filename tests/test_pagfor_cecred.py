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
    company = Company("Comércio Exemplo", "12345678000195", BankAccount("085", "1234", "0", "547", "6"), "A-42")
    beneficiary = Beneficiary("José", "01234567890", BankAccount("085", "4321", "1", "123", "8"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-1234567890123456", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance):
    return pagfor.CecredPagForGenerator().generate(remittance)


def test_alphanumeric_company_and_beneficiary_in_088_account_and_return(remittance):
    company_id = "12ABC34501DE35"
    beneficiary_id = "12DEF34501AB35"
    account, = remittance.payments
    payment = replace(account, beneficiary=replace(account.beneficiary, tax_id=beneficiary_id))
    remittance = replace(remittance, company=replace(remittance.company, tax_id=company_id), payments=(payment,))

    result = generate(remittance)

    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[0][17:32] == rows[1][17:32] == b"2" + company_id.encode()
    assert rows[3][17:32] == b"2" + beneficiary_id.encode()
    rows[0] = rows[0][:142] + b"2" + rows[0][143:]
    content = b"\r\n".join(rows) + b"\r\n"
    for returned in (pagfor.parse_cecred_account_return(content), pagfor.parse_cecred_return(content)):
        item, = returned.batches[0].payments
        assert item.beneficiaries[0].registration_number == beneficiary_id
        assert not item.is_settled


@pytest.fixture
def boleto():
    return BoletoPayment(
        "0859" + "0" * 40, "Comércio", date(2026, 12, 20), Decimal("25.50"), Decimal("1.25"),
        Decimal("0.05"), date(2026, 12, 15), Decimal("24.30"), "Ref-1", "nOsSo1",
        IdentifiedParty("José", "01234567890"), IdentifiedParty("Comércio", "12345678000194"),
    )


def test_alphanumeric_company_in_boleto_inclusion_and_cancellation(remittance, boleto):
    company_id = "12ABC34501DE35"
    remittance = replace(remittance, company=replace(remittance.company, tax_id=company_id), payments=(boleto,))
    generator = pagfor.CecredPagForGenerator()
    for result in (generator.generate(remittance), generator.generate_boleto_cancellation(remittance)):
        assert result.errors == ()
        rows = result.content.splitlines()
        assert rows[0][17:32] == rows[1][17:32] == b"2" + company_id.encode()


@pytest.mark.parametrize("bank,form", [("085", "30"), ("237", "31")])
def test_boleto_forms_and_totals(remittance, boleto, bank, form):
    title = replace(boleto, barcode=bank + boleto.barcode[3:])
    second = replace(title, sacador_avalista=IdentifiedParty("Emitente", "87654321000190"))
    result = generate(replace(remittance, payments=(title, second)))
    assert result.errors == ()
    header, batch, j, j52, j2, j52_2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, j, j52, j2, j52_2, subtotal, trailer))
    assert header[163:171] == "08801600"
    assert batch[:17] == "08500011C20" + form + "045 "
    assert j == (
        "0850001300001J000" + title.barcode + "COMERCIO".ljust(30) + "20122026"
        + "00000000000255000000000000012500000000000000515122026000000000002430" + "0" * 15
        + "REF-1".ljust(20) + "nOsSo1".ljust(20) + "09" + " " * 16
    )
    assert j52 == (
        "0850001300002J 0052" + "1000001234567890" + "JOSE".ljust(40)
        + "2012345678000194" + "COMERCIO".ljust(40) + "0" * 16 + " " * 93
    )
    assert j2[8:14] == "00003J" and j52_2[8:19] == "00004J 0052"
    assert j52_2[131:] == "2087654321000190" + "EMITENTE".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000004860"
    assert trailer[17:29] == "000001000008"


def test_acbr_compatibility_serializes_the_inherited_concession_o(remittance):
    payment = ConcessionPayment(
        "82680000000180700010000000000000000000000001", "Águas do Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1", "nosso-1",
    )
    result = pagfor.CecredPagForGenerator().generate(
        replace(remittance, payments=(payment,)),
        concession_profile="acbr_compatibility", concession_service="22", concession_form="11",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "088"
    assert batch[:17] == "08500011C2211045 "
    assert batch[222:224] == "  "
    assert detail == (
        "0850001300001O000" + payment.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + "nosso-1".ljust(20) + " " * 78
    )
    assert subtotal[17:41] == "000003000000000000001807"
    assert trailer[17:29] == "000001000005"


@pytest.fixture
def concession():
    return ConcessionPayment(
        "82680000000180700010000000000000000000000001", "Águas do Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1", "nosso-1",
    )


def test_concession_without_profile_remains_rejected(remittance, concession):
    result = generate(replace(remittance, payments=(concession,)))

    assert result.content is None
    assert result.errors[0].field == "payments"


def acbr_concession(remittance, **options):
    settings = {
        "concession_profile": "acbr_compatibility",
        "concession_service": "22",
        "concession_form": "11",
    }
    settings.update(options)
    return pagfor.CecredPagForGenerator().generate(remittance, **settings)


@pytest.mark.parametrize("service,form", [("20", "13"), ("98", "31")])
def test_acbr_compatibility_preserves_acbr_service_and_form(remittance, concession, service, form):
    result = acbr_concession(
        replace(remittance, payments=(concession,)), concession_service=service, concession_form=form,
    )
    assert result.errors == ()
    _, batch, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == f"08500011C{service}{form}045 "
    assert batch[222:224] == "  "


@pytest.mark.parametrize("profile,service,form,indicator,field", [
    (None, "22", "11", None, "concession_profile"),
    ("outro", "22", "11", None, "concession_profile"),
    ("acbr_compatibility", None, "11", None, "concession_service"),
    ("acbr_compatibility", "99", "11", None, "concession_service"),
    ("acbr_compatibility", [], "11", None, "concession_service"),
    ("acbr_compatibility", "22", None, None, "concession_form"),
    ("acbr_compatibility", "22", "99", None, "concession_form"),
    ("acbr_compatibility", "22", {}, None, "concession_form"),
    ("acbr_compatibility", "22", "11", "01", "concession_debit_indicator"),
])
def test_acbr_compatibility_validates_its_options(remittance, concession, profile, service, form, indicator, field):
    result = pagfor.CecredPagForGenerator().generate(
        replace(remittance, payments=(concession,)),
        concession_profile=profile,
        concession_service=service,
        concession_form=form,
        concession_debit_indicator=indicator,
    )
    assert result.content is None
    assert result.errors[0].field == field


def test_acbr_compatibility_requires_an_o_only_lot_and_rejects_dda(remittance, concession, boleto):
    account, = remittance.payments
    for payments, reference in [((account,), account.reference), ((concession, account), account.reference)]:
        result = acbr_concession(replace(remittance, payments=payments))
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)
    result = acbr_concession(replace(remittance, payments=(concession,)), dda=True)
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_acbr_compatibility_rejects_an_invalid_second_o_atomically(remittance, concession):
    invalid = replace(concession, barcode="7" * 44, payer_reference="guia-2")
    result = acbr_concession(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", "guia-2")


def test_acbr_compatibility_checks_the_o_limit_before_writing(remittance, concession, monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor.cecred._record", unexpected_record)
    result = acbr_concession(replace(remittance, payments=(concession,) * 100000))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_cecred_darj_profile_cannot_combine_with_concession_options(remittance):
    darj = pagfor.DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "DARJ-100", "",
    )

    result = pagfor.CecredPagForGenerator().generate(
        replace(remittance, payments=(darj,)), darj_profile="acbr_compatibility",
        concession_profile="acbr_compatibility",
    )

    assert result.content is None
    assert result.errors[0].field == "darj_profile"


def test_boleto_dda_writes_and_counts_each_j53(remittance, boleto):
    result = pagfor.CecredPagForGenerator().generate(replace(remittance, payments=(boleto, boleto)), dda=True)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == [f"{seq:05d}J" for seq in range(1, 7)]
    assert rows[4] == (
        "0850001300003J 0053" + "2012345678000195" + "COMERCIO EXEMPLO".ljust(40)
        + "1000001234567890" + "JOSE".ljust(40) + " " * 109
    )
    assert rows[7][13:] == rows[4][13:]
    assert rows[-2][17:41] == "000008000000000000004860"
    assert rows[-1][17:29] == "000001000010"


def test_boleto_dda_writes_j53_only_after_linked_titles(remittance, boleto):
    first = replace(boleto, dda_linked=True, payment_amount=Decimal("10.01"))
    second = replace(boleto, payer_reference="Ref-2")
    third = replace(
        boleto, dda_linked=True, payer_reference="Ref-3", payment_amount=Decimal("3.50"),
        payer=IdentifiedParty("Outro Agregador", "12345678000196"),
    )
    result = generate(replace(remittance, payments=(first, second, third)))
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:19] for row in rows[2:-2]] == [
        "00001J00008", "00002J 0052", "00003J 0053", "00004J00008",
        "00005J 0052", "00006J00008", "00007J 0052", "00008J 0053",
    ]
    assert [rows[i][182:202].strip() for i in (2, 5, 7)] == ["REF-1", "REF-2", "REF-3"]
    final_payer = "2012345678000195" + "COMERCIO EXEMPLO".ljust(40)
    assert rows[4][19:] == final_payer + "1000001234567890" + "JOSE".ljust(40) + " " * 109
    assert rows[9][19:] == final_payer + "2012345678000196" + "OUTRO AGREGADOR".ljust(40) + " " * 109
    assert rows[-2][17:41] == "000010000000000000003781"
    assert rows[-1][17:29] == "000001000012"


def test_global_dda_keeps_identical_bytes_with_an_individually_linked_title(remittance, boleto):
    generator = pagfor.CecredPagForGenerator()
    batch = replace(remittance, payments=(boleto, boleto))
    legacy = generator.generate(batch, dda=True)
    mixed_flags = replace(batch, payments=(boleto, replace(boleto, dda_linked=True)))
    result = generator.generate(mixed_flags, dda=True)
    assert legacy.errors == result.errors == ()
    assert result.content == legacy.content


@pytest.mark.parametrize("dda", [False, True])
@pytest.mark.parametrize("invalid_flag", [0, 1, "false", None])
def test_invalid_dda_linked_on_second_boleto_rejects_entire_lot(remittance, boleto, dda, invalid_flag):
    invalid = replace(boleto, payer_reference="Ref-2", dda_linked=invalid_flag)
    batch = replace(remittance, payments=(boleto, invalid))
    result = pagfor.CecredPagForGenerator().generate(batch, dda=dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "dda_linked", "Ref-2")


def test_selective_dda_accepts_99999_physical_details(remittance, boleto):
    linked = replace(boleto, dda_linked=True)
    result = generate(replace(remittance, payments=(boleto,) * 49998 + (linked,)))
    assert result.errors == ()
    rows = result.content.splitlines()
    assert len(rows) == 100003
    assert rows[-3][8:19] == b"99999J 0053"
    assert rows[-2][17:23] == b"100001"
    assert rows[-1][17:29] == b"000001100003"


def test_selective_dda_rejects_100000_physical_details(remittance, boleto, monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor.cecred._record", unexpected_record)
    linked = replace(boleto, dda_linked=True)
    result = generate(replace(remittance, payments=(boleto,) * 49997 + (linked, linked)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "payments")


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "exemplo@ailos.coop.br"}, "pix_key"), ({"pix_txid": "tx"}, "pix_txid"),
    ({"barcode": "2379" + "0" * 40}, "barcode"), ({"barcode": "0850" + "0" * 40}, "barcode"),
    ({"sacador_avalista": IdentifiedParty("A", "123")}, "sacador_avalista.tax_id"),
])
def test_second_invalid_boleto_rejects_entire_lot(remittance, boleto, changes, field):
    invalid = replace(boleto, payer_reference="Ref-2", **changes)
    result = generate(replace(remittance, payments=(boleto, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "Ref-2")


@pytest.mark.parametrize("account_first", [True, False])
def test_mixing_boleto_and_account_is_atomic(remittance, boleto, account_first):
    account, = remittance.payments
    payments = (account, boleto) if account_first else (boleto, account)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("payments", boleto.payer_reference if account_first else account.reference)


def test_global_dda_reports_account_after_boleto(remittance, boleto):
    account = replace(remittance.payments[0], reference="Ref-Conta")
    batch = replace(remittance, payments=(boleto, account))
    result = pagfor.CecredPagForGenerator().generate(batch, dda=True)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", "Ref-Conta")
    assert error.message == "Separe os pagamentos em conta em um lote próprio."


@pytest.mark.parametrize("filler_count", [0, 49996])
@pytest.mark.parametrize("account_first,options,reference", [
    (True, {}, "Ref-DDA-1"),
    (False, {}, "Ref-Conta"),
    (True, {"dda": True}, None),
    (False, {"dda": True}, "Ref-Conta"),
])
def test_mixing_linked_boleto_and_account_preserves_diagnostic(
    remittance, boleto, filler_count, account_first, options, reference,
):
    account = replace(remittance.payments[0], reference="Ref-Conta")
    first_linked = replace(boleto, payer_reference="Ref-DDA-1", dda_linked=True)
    second_linked = replace(boleto, payer_reference="Ref-DDA-2", dda_linked=True)
    if account_first:
        payments = (account, first_linked, second_linked) + (account,) * filler_count
    else:
        payments = (first_linked, second_linked) + (boleto,) * filler_count + (account,)
    batch = replace(remittance, payments=payments)
    result = pagfor.CecredPagForGenerator().generate(batch, **options)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", reference)


@pytest.mark.parametrize("count", [0, 50000])
@pytest.mark.parametrize("dda,limit", [(True, 33333), (False, 49999)])
def test_invalid_lot_size_reports_limit_for_dda_mode(remittance, boleto, count, dda, limit):
    batch = replace(remittance, payments=(boleto,) * count)
    result = pagfor.CecredPagForGenerator().generate(batch, dda=dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "payments")
    assert error.message == f"Informe um lote com 1 a {limit} pagamentos."


@pytest.mark.parametrize("count", [0, 50000])
@pytest.mark.parametrize("invalid", [0, 1, "false", None])
def test_invalid_dda_takes_precedence_over_lot_size(remittance, boleto, count, invalid):
    batch = replace(remittance, payments=(boleto,) * count)
    result = pagfor.CecredPagForGenerator().generate(batch, dda=invalid)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "dda")


def test_dda_lot_limits_and_type(remittance, boleto):
    generator = pagfor.CecredPagForGenerator()
    for batch, options, field in (
        (remittance, {"dda": True}, "payments"),
        (replace(remittance, payments=(boleto,) * 33334), {"dda": True}, "payments"),
        (replace(remittance, payments=(boleto,)), {"dda": "false"}, "dda"),
    ):
        result = generator.generate(batch, **options)
        assert result.content is None and result.errors[0].field == field


def test_cecred_layout_and_physical_totals(remittance):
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
    assert header[:17] == "08500000" + " " * 9
    assert batch[:17] == "08500011C2001045 "
    for record in (header, batch):
        assert record[17:52] == "212345678000195" + "A-42".ljust(20)
        assert record[52:102] == "0123400000000005476 " + "COMERCIO EXEMPLO".ljust(30)
    assert header[102:] == "COOP CENTRAL AILOS".ljust(40) + "11012202609050300007808801600" + " " * 69
    assert batch[102:] == " " * 110 + "00000000" + " " * 20
    assert a[:43] == "0850001300001A0000000850432110000000001238 "
    assert a[43:93] == "JOSE".ljust(30) + "Ref-1234567890123456"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert a2[8:14] == "00003A"
    assert b == "0850001300002B   100001234567890" + " " * 194 + "0" * 14
    assert b2 == "0850001300004B   201234567000189" + " " * 194 + "0" * 14
    assert subtotal == "08500015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "08599999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ", branch_account_digit="X")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        clearing_house_code=chamber, transfer_method=method, transfer_code=purpose,
    )


@pytest.mark.parametrize("method,chamber,purpose,form,wire", [
    ("TED", "018", "00010", "41", "  00010"),
    ("DOC", "700", "07", "03", "07     "),
])
def test_external_transfer(remittance, method, chamber, purpose, form, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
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
    second = replace(first, **{"reference": "P-2", **changed_fields})
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.reference)


@pytest.mark.parametrize("first_method,second_method", [(None, "TED"), ("TED", "DOC")])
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
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, branch_account_digit="X"))),
         "branch_account_digit"),
    ]:
        result = generate(invalid)
        assert result.content is None
        error, = result.errors
        assert (error.code, error.field) == ("invalid_field", field)


def test_selective_dda_rejects_qr_before_serializing(remittance, boleto, monkeypatch):
    def unexpected_record(*parts):
        pytest.fail("A remessa Pix com DDA iniciou a serialização")

    monkeypatch.setattr("pagfor.cecred._record", unexpected_record)
    qr = replace(boleto, pix_key="pix@example.com", dda_linked=True)
    result = generate(replace(remittance, payments=(qr,)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "dda_linked", qr.payer_reference)
