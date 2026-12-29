from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, IdentifiedParty,
    DarjPayment, PaymentRemittance, PixTransferPayment,
)


@pytest.fixture
def remittance():
    company = Company(
        "Comércio Exemplo", "12345678000195", BankAccount("136", "2143", " ", "8912", "3"), "Conv-94",
    )
    beneficiary = Beneficiary(
        "José", "01234567890", BankAccount("136", "4321", "1", "123", "8", "X"),
    )
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("19.95"), "Ref-123456789012", "000")
    return PaymentRemittance(company, 78, datetime(2026, 12, 10, 9, 5, 3), (payment,))


def generate(remittance, **options):
    generator = getattr(pagfor, "UnicredCooperativaPagForGenerator", None)
    assert generator is not None, "O adaptador público Unicred Cooperativa deve existir."
    return generator().generate(remittance, **options)


@pytest.fixture
def concession():
    return ConcessionPayment(
        "82680000000180700010000000000000000000000001", "Águas do Sul",
        date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1",
    )


def acbr_concession(remittance, **options):
    settings = {
        "concession_profile": "acbr_compatibility",
        "concession_service": "22",
        "concession_form": "11",
    }
    settings.update(options)
    return generate(remittance, **settings)


@pytest.fixture
def pix():
    return PixTransferPayment(
        IdentifiedParty("João", "01234567890"), date(2026, 12, 15), Decimal("19.95"), "PIX-1",
        "+5511987654321", "Pagamento imediato", "TX-1", "12345678",
    )


def acbr_pix(remittance, **options):
    settings = {"pix_profile": "acbr_compatibility"}
    settings.update(options)
    return generate(remittance, **settings)


@pytest.fixture
def darj():
    return DarjPayment(
        "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
        Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3",
        date(2026, 12, 15), "DARJ-100", "NOSSO-100",
    )


def test_unicred_darj_acbr_serializes_the_source_envelope(remittance, darj):
    result = generate(replace(remittance, payments=(darj,)), darj_profile="acbr_compatibility")

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == "13600011C2221042 "
    assert batch[222:224] == "  "
    assert detail[:17] == "1360001300001N000"
    assert subtotal[17:41] == "000003000000000000001234"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize(("options", "field"), [
    ({"pix_profile": "acbr_compatibility"}, "darj_profile"),
    ({"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}, "darj_profile"),
])
def test_unicred_darj_acbr_rejects_another_compatibility_profile(remittance, darj, options, field):
    result = generate(
        replace(remittance, payments=(darj,)), darj_profile="acbr_compatibility", **options,
    )

    assert result.content is None
    assert result.errors[0].field == field


def test_unicred_pix_acbr_serializes_phone_key_and_source_envelope(remittance, pix):
    result = acbr_pix(replace(remittance, payments=(pix,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, a, b, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == "13600011C2045042 "
    assert batch[222:224] == "  "
    assert a[:43] == "1360001300001A000009" + "0" * 8 + " " + "0" * 13 + " "
    assert a[43:93] == "JOAO".ljust(30) + "PIX-1".ljust(16) + " " * 4
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert b[:17] == "1360001300002B01 "
    assert b[17:32] == "100001234567890"
    assert b[32:62] == "TX-1".ljust(30)
    assert b[62:127] == "Pagamento imediato".ljust(65)
    assert b[127:226] == pix.pix_key.ljust(99)
    assert b[226:232] == " " * 6 and b[232:240] == "12345678"
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("key,tax_id,code,serialized_key", [
    ("contato@EXAMPLE.com", "01234567890", "02", "contato@example.com"),
    ("01234567890", "01234567890", "03", "01234567890"),
    ("550E8400-E29B-41D4-A716-446655440000", "01234567890", "04", "550e8400-e29b-41d4-a716-446655440000"),
])
def test_unicred_pix_acbr_serializes_remaining_static_key_types(remittance, pix, key, tax_id, code, serialized_key):
    payment = replace(pix, beneficiary=IdentifiedParty("João", tax_id), pix_key=key, ispb=None)
    result = acbr_pix(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, _, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "13600011C2045042 "
    assert b[13:17] == f"B{code} "
    assert b[127:226] == serialized_key.ljust(99)
    assert b[226:] == " " * 14


def test_unicred_pix_acbr_serializes_banking_data_without_account_type(remittance, pix):
    beneficiary = Beneficiary(
        "José", "01234567000189", BankAccount("341", "4321", "1", "123", "8", "X"),
    )
    payment = replace(pix, beneficiary=beneficiary, pix_key=None, message="Dados bancarios", pix_txid="TX-05")
    result = acbr_pix(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, a, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == "13600011C2045042 "
    assert a[17:43] == "0093410432110000000001238X"
    assert b[:32] == "1360001300002B05 201234567000189"
    assert b[32:62] == "TX-05".ljust(30)
    assert b[62:127] == "Dados bancarios".ljust(65)
    assert b[127:232] == " " * 105
    assert b[232:240] == "12345678"


@pytest.mark.parametrize("profile,field", [
    ("outro", "pix_profile"),
    (None, "payments"),
])
def test_unicred_pix_acbr_requires_its_explicit_profile(remittance, pix, profile, field):
    options = {} if profile is None else {"pix_profile": profile}
    result = generate(replace(remittance, payments=(pix,)), **options)

    assert result.content is None
    assert result.errors[0].field == field


def test_unicred_pix_acbr_rejects_mixed_dda_and_second_invalid_item_atomically(remittance, pix):
    account, = remittance.payments
    mixed = acbr_pix(replace(remittance, payments=(pix, account)))
    dda = acbr_pix(replace(remittance, payments=(pix,)), dda=True)
    invalid = replace(pix, reference="PIX-2", pix_key="invalida")
    atomic = acbr_pix(replace(remittance, payments=(pix, invalid)))

    assert (mixed.errors[0].field, mixed.errors[0].reference) == ("payments", account.reference)
    assert dda.content is None and dda.errors[0].field == "payments"
    assert (atomic.errors[0].field, atomic.errors[0].reference) == ("pix_key", "PIX-2")


def test_unicred_pix_acbr_checks_physical_limit_before_serializing(remittance, pix, monkeypatch):
    def unexpected_company_fields(*args):
        pytest.fail("A remessa Pix excedente iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_transfer_042._TransferBatch042._company_fields", unexpected_company_fields)
    result = acbr_pix(replace(remittance, payments=(pix,) * 50000))

    assert result.content is None
    assert result.errors[0].field == "payments"


def test_unicred_acbr_compatibility_serializes_inherited_o(remittance, concession):
    payment = replace(concession, our_number="nosso-1")
    result = acbr_concession(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == "13600011C2211042 "
    assert batch[222:224] == "  "
    assert detail == (
        "1360001300001O000" + payment.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + "nosso-1".ljust(20) + " " * 78
    )
    assert subtotal[17:41] == "000003000000000000001807"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("service,form", [("20", "13"), ("98", "31")])
def test_unicred_acbr_compatibility_preserves_acbr_service_and_form(remittance, concession, service, form):
    result = acbr_concession(
        replace(remittance, payments=(concession,)), concession_service=service, concession_form=form,
    )

    assert result.errors == ()
    _, batch, *_ = result.content.decode("ascii").splitlines()
    assert batch[:17] == f"13600011C{service}{form}042 "
    assert batch[222:224] == "  "


@pytest.mark.parametrize("profile,service,form,indicator,field", [
    (None, "22", "11", None, "concession_profile"),
    ("outro", "22", "11", None, "concession_profile"),
    ("acbr_compatibility", None, "11", None, "concession_service"),
    ("acbr_compatibility", "99", "11", None, "concession_service"),
    ("acbr_compatibility", "22", None, None, "concession_form"),
    ("acbr_compatibility", "22", "99", None, "concession_form"),
    ("acbr_compatibility", "22", "11", "01", "concession_debit_indicator"),
    ("unimed_lavras_2023", "22", "11", None, "concession_form"),
    ("unimed_lavras_2023", "22", None, "01", "concession_debit_indicator"),
])
def test_unicred_concession_profiles_validate_their_options(
    remittance, concession, profile, service, form, indicator, field,
):
    result = generate(
        replace(remittance, payments=(concession,)),
        concession_profile=profile,
        concession_service=service,
        concession_form=form,
        concession_debit_indicator=indicator,
    )

    assert result.content is None
    assert result.errors[0].field == field


def test_unicred_acbr_compatibility_requires_o_only_and_rejects_dda(remittance, concession, boleto):
    account, = remittance.payments
    for payments, reference in [((account,), account.reference), ((concession, account), account.reference)]:
        result = acbr_concession(replace(remittance, payments=payments))
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)
    result = acbr_concession(replace(remittance, payments=(concession,)), dda=True)
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_unicred_acbr_compatibility_rejects_an_invalid_second_o_atomically(remittance, concession):
    invalid = replace(concession, barcode="7" * 44, payer_reference="guia-2")
    result = acbr_concession(replace(remittance, payments=(concession, invalid)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", "guia-2")


def test_unicred_acbr_compatibility_checks_o_limit_before_writing(remittance, concession, monkeypatch):
    def unexpected_company_fields(*args):
        pytest.fail("A remessa excedente iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_transfer_042._TransferBatch042._company_fields", unexpected_company_fields)
    result = acbr_concession(replace(remittance, payments=(concession,) * 100000))

    assert result.content is None
    assert result.errors[0].field == "payments"


@pytest.mark.parametrize("service", ["20", "22"])
def test_unicred_unimed_lavras_arrecadacao_writes_o_and_totals(remittance, concession, service):
    second = replace(
        concession, barcode="82600000000000500010000000000000000000000001",
        payer_reference="guia-2", payment_amount=Decimal("0.05"),
    )
    result = generate(
        replace(remittance, payments=(concession, second)),
        concession_profile="unimed_lavras_2023", concession_service=service,
    )

    assert result.errors == ()
    header, batch, first, other, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, first, other, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == f"13600011C{service}11046 "
    assert batch[220:222] == "  " and batch[222:224] == "01" and batch[224:] == " " * 16
    assert first == (
        "1360001300001O000" + concession.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + " " * 98
    )
    assert other[8:17] == "00002O000"
    assert other[107:] == "000000000000005" + "guia-2".ljust(20) + " " * 98
    assert subtotal[17:41] == "000004000000000000001812"
    assert trailer[17:29] == "000001000006"


def test_unicred_unimed_lavras_requires_explicit_profile_and_service(remittance, concession):
    scheduled = replace(remittance, payments=(concession,))
    default = generate(scheduled)
    missing_service = generate(scheduled, concession_profile="unimed_lavras_2023")
    service_without_profile = generate(scheduled, concession_service="22")

    assert default.content is None and default.errors[0].field == "payments"
    assert missing_service.content is None and missing_service.errors[0].field == "concession_service"
    assert service_without_profile.content is None and service_without_profile.errors[0].field == "concession_profile"


@pytest.mark.parametrize("profile,service,field", [
    ("outro", "22", "concession_profile"),
    ("", "22", "concession_profile"),
    ("unimed_lavras_2023", "", "concession_service"),
    ("unimed_lavras_2023", "21", "concession_service"),
    ("unimed_lavras_2023", None, "concession_service"),
    ("unimed_lavras_2023", [], "concession_service"),
    ("unimed_lavras_2023", {}, "concession_service"),
])
def test_unicred_unimed_lavras_rejects_unknown_profile_or_service(remittance, concession, profile, service, field):
    result = generate(
        replace(remittance, payments=(concession,)), concession_profile=profile, concession_service=service,
    )

    assert result.content is None
    assert result.errors[0].field == field


def test_unicred_serializes_layout_and_physical_totals(remittance):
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

    file_header, batch_header, a, b, a2, b2, subtotal, trailer = records
    assert file_header[:17] == "13600000" + " " * 9
    assert batch_header[:17] == "13600011C2001042 "
    for header in (file_header, batch_header):
        assert header[17:52] == "212345678000195" + "Conv-94".ljust(20)
        assert header[52:72] == "02143 " + "000000008912" + "3 "
        assert header[72:102] == "COMERCIO EXEMPLO".ljust(30)
    assert file_header[102:142] == "UNICRED COOPERATIVA".ljust(40)
    assert file_header[142:] == "11012202609050300007810301600" + " " * 69
    assert batch_header[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20

    assert a[:43] == "1360001300001A0000001360432110000000001238X"
    assert a[43:93] == "JOSE".ljust(30) + "Ref-123456789012" + " " * 4
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert a2[8:14] == "00003A"
    assert a2[119:134] == "000000000000007"
    b_reserved = " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0" + " " * 14
    assert b == "1360001300002B   100001234567890" + b_reserved
    assert b2 == "1360001300004B   201234567000189" + b_reserved
    assert subtotal == "13600015" + " " * 9 + "000006000000000000002002" + "0" * 24 + " " * 175
    assert trailer == "13699999" + " " * 9 + "000001000008" + "0" * 6 + " " * 205


def external(payment, method, chamber, purpose):
    account = replace(payment.beneficiary.bank_account, bank_code="341", branch_digit=" ")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code=chamber, transfer_code=purpose,
    )


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "03"}, "account_type"),
    ({"account_type": "02"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
@pytest.mark.parametrize("wrapped", [False, True])
def test_unicred_account_rejects_unrepresented_destination(remittance, changes, field, wrapped):
    first, = remittance.payments
    account = replace(first.beneficiary.bank_account, **changes)
    invalid = replace(first, beneficiary=replace(first.beneficiary, bank_account=account), reference="NF-2")
    if wrapped:
        invalid = pagfor.AcbrSupplierSegmentCPayment(invalid, (pagfor.Cnab240Retention(),))
    batch = replace(remittance, payments=(first, invalid))

    for result in (generate(batch), pagfor.UnicredCooperativaPagForGenerator().generate_batches((batch,))):
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == (field, "NF-2")


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "03"}, "account_type"),
    ({"account_type": "02"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_unicred_rejects_unrepresented_origin(remittance, changes, field):
    origin = replace(remittance.company.bank_account, **changes)
    batch = replace(remittance, company=replace(remittance.company, bank_account=origin))
    for result in (generate(batch), pagfor.UnicredCooperativaPagForGenerator().generate_batches((batch,))):
        assert result.content is None
        assert result.errors[0].field == field


@pytest.mark.parametrize("external_account", [False, True])
def test_unicred_accepts_explicit_checking_account(remittance, external_account):
    payment, = remittance.payments
    if external_account:
        payment = external(payment, "TED", "018", "00010")
    account = replace(payment.beneficiary.bank_account, account_type="01")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    origin = replace(remittance.company.bank_account, account_type="01")
    company = replace(remittance.company, bank_account=origin)
    assert generate(replace(remittance, company=company, payments=(payment,))).errors == ()


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="1369" + "1" * 40, beneficiary_name="João", due_date=date(2026, 12, 18),
        title_amount=Decimal("50"), discount=Decimal("2.50"), addition=Decimal("1"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("48.50"),
        payer_reference="Título-1", our_number="bAnco-02",
        payer=IdentifiedParty("Empresa", "12345678000195"), beneficiary=IdentifiedParty("João", "01234567890"),
    )


@pytest.mark.parametrize("issuer,form", [("136", "30"), ("001", "31")])
def test_unicred_boleto_layout(remittance, boleto, issuer, form):
    first = replace(boleto, barcode=issuer + boleto.barcode[3:])
    second = replace(first, payer_reference="", our_number="",
                     sacador_avalista=IdentifiedParty("Avalista", "01234567000189"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, j, j52, j2, j52_2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(r) == 240 for r in (header, batch, j, j52, j2, j52_2, subtotal, trailer))
    assert header[163:166] == "103" and batch[:17] == "13600011C20" + form + "042 "
    assert j[:99] == "1360001300001J000" + first.barcode + "JOAO".ljust(30) + "18122026"
    assert j[99:182] == "00000000000500000000000000025000000000000010015122026000000000004850" + "0" * 15
    assert j[182:] == "TITULO-1".ljust(20) + "bAnco-02".ljust(20) + "09" + " " * 16
    parties = "2012345678000195" + "EMPRESA".ljust(40) + "1000001234567890" + "JOAO".ljust(40)
    assert j52 == "1360001300002J 0152" + parties + "0" * 16 + " " * 93
    assert j2[8:14] == "00003J" and j2[182:222] == " " * 40
    assert j52_2 == "1360001300004J 0152" + parties + "2001234567000189" + "AVALISTA".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000009700" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "0019" + "0" * 40}, "barcode"),
    ({"barcode": "1368" + "0" * 40}, "barcode"),
    ({"pix_key": "contato@example.com"}, "pix_key"),
    ({"pix_txid": "tx"}, "pix_txid"),
    ({"sacador_avalista": IdentifiedParty("Avalista", "1")}, "sacador_avalista.tax_id"),
    ({"our_number": "X" * 21}, "our_number"),
])
def test_unicred_invalid_second_boleto_rejects_lot(remittance, boleto, changes, field):
    second = replace(boleto, payer_reference="Ref-2", **changes)
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "Ref-2")


@pytest.mark.parametrize("dda", [False, True])
def test_unicred_dda_after_0152(remittance, boleto, dda):
    linked = replace(boleto, dda_linked=True, payer=IdentifiedParty("Agregador", "01234567890"))
    result = generate(replace(remittance, payments=(linked, boleto)), dda=dda)
    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "13600011C2030042 "
    codes = ["J000", "J 0152", "J 0053", "J000", "J 0152"] + (["J 0053"] if dda else [])
    assert len(details) == len(codes)
    for seq, (detail, code) in enumerate(zip(details, codes), 1):
        assert len(detail) == 240 and detail.startswith(f"13600013{seq:05d}{code}")
    company = "2012345678000195" + "COMERCIO EXEMPLO".ljust(40)
    aggregator = "1000001234567890" + "AGREGADOR".ljust(40)
    assert details[2][19:] == company + aggregator + " " * 109
    assert details[1][19:] == aggregator + "1000001234567890" + "JOAO".ljust(40) + "0" * 16 + " " * 93
    if dda:
        assert details[5][19:] == company + "2012345678000195" + "EMPRESA".ljust(40) + " " * 109
    assert subtotal[17:41] == f"{len(codes) + 2:06d}000000000000009700"
    assert trailer[17:29] == f"000001{len(codes) + 4:06d}"


def test_unicred_dda_physical_limit(remittance, boleto):
    result = generate(replace(remittance, payments=(boleto,) * 33334), dda=True)
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_unicred_rejects_mixed_types_in_either_order(remittance, boleto):
    account, = remittance.payments
    for payments, ref in [((account, boleto), boleto.payer_reference), ((boleto, account), account.reference)]:
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("payments", ref)


def test_unicred_accepts_more_than_10000_boletos(remittance, boleto):
    result = generate(replace(remittance, payments=(boleto,) * 10001))
    assert result.errors == ()
    assert result.content.splitlines()[-1][17:29] == b"000001020006"


@pytest.mark.parametrize("method,chamber,purpose,amount,form,expected", [
    ("TED", "018", "00010", Decimal("5000"), "41", "  00010"),
    ("DOC", "700", "07", Decimal("4999.99"), "03", "07     "),
])
def test_unicred_uses_form_chamber_and_purpose_for_external_transfer(
    remittance, method, chamber, purpose, amount, form, expected,
):
    payment = replace(external(remittance.payments[0], method, chamber, purpose), amount=amount)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert batch[11:16] == form + "042"
    assert a[17:43] == chamber + "34104321 0000000001238X"
    assert a[217:224] == expected


@pytest.mark.parametrize("method,changes,field", [
    (None, {"reference": "X" * 17}, "reference"),
    (None, {"reference": "São-2"}, "reference"),
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"amount": Decimal("2.001")}, "amount"),
    (None, {"transfer_code": "07"}, "transfer_code"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("TED", {"transfer_code": "01"}, "transfer_code"),
    ("DOC", {"transfer_code": "00010"}, "transfer_code"),
    ("DOC", {"amount": Decimal("5000")}, "amount"),
])
def test_unicred_rejects_invalid_second_payment_without_writing_partial_file(remittance, method, changes, field):
    first, = remittance.payments
    if method == "TED":
        first = external(first, method, "018", "00010")
    elif method == "DOC":
        first = external(first, method, "700", "07")
    invalid = replace(first, **{"reference": "NF-2", **changes})
    result = generate(replace(remittance, payments=(first, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_unicred_rejects_mixed_transfer_types_in_one_batch(remittance):
    first, = remittance.payments
    ted = replace(external(first, "TED", "018", "00010"), reference="NF-2")
    result = generate(replace(remittance, payments=(first, ted)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", "NF-2")


@pytest.mark.parametrize("document", ["12345678000195", "12345678901"])
def test_unicred_rejects_same_holder_ted_without_returning_a_partial_file(remittance, document):
    company = replace(remittance.company, tax_id=document)
    first = external(remittance.payments[0], "TED", "018", "00010")
    same_holder = replace(first, beneficiary=replace(first.beneficiary, tax_id=document), reference="NF-2")
    result = generate(replace(remittance, company=company, payments=(first, same_holder)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", "NF-2")
    assert "mesma titularidade" in error.message


def test_unicred_rejects_invalid_beneficiary_document(remittance):
    first, = remittance.payments
    first = replace(first, beneficiary=replace(first.beneficiary, tax_id="12"))
    result = generate(replace(remittance, payments=(first,)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "tax_id", first.reference)


@pytest.mark.parametrize("changes,field", [
    ({"test_mode": True}, "test_mode"),
    ({"sequence": 1000000}, "sequence"),
    ({"generated_at": None}, "generated_at"),
    ({"payments": ()}, "payments"),
    ({"payments": (None,)}, "payments"),
])
def test_unicred_rejects_invalid_remittance_fields(remittance, changes, field):
    result = generate(replace(remittance, **changes))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", field)


@pytest.mark.parametrize("agreement_code,account_changes,field", [
    ("Convênio", {}, "agreement_code"),
    ("X" * 21, {}, "agreement_code"),
    ("Conv-94", {"bank_code": "756"}, "bank_code"),
    ("Conv-94", {"branch_account_digit": "X"}, "branch_account_digit"),
])
def test_unicred_rejects_invalid_origin_fields(remittance, agreement_code, account_changes, field):
    company = replace(
        remittance.company, agreement_code=agreement_code,
        bank_account=replace(remittance.company.bank_account, **account_changes),
    )
    result = generate(replace(remittance, company=company))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", field)


@pytest.mark.parametrize("kind", ["account", "boleto"])
def test_unicred_unimed_lavras_accepts_only_o_records(remittance, boleto, concession, kind):
    other = remittance.payments[0] if kind == "account" else boleto
    options = {"concession_profile": "unimed_lavras_2023", "concession_service": "22"}

    for payments in ((other,), (concession, other), (other, concession)):
        result = generate(replace(remittance, payments=payments), **options)

        assert result.content is None
        assert result.errors[0].field == "payments"


def test_unicred_unimed_lavras_rejects_dda(remittance, concession):
    result = generate(
        replace(remittance, payments=(concession,)), dda=True,
        concession_profile="unimed_lavras_2023", concession_service="22",
    )

    assert result.content is None
    assert result.errors[0].field == "payments"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1" * 44}, "barcode"),
    ({"barcode": "8" * 43}, "barcode"),
    ({"concessionaire_name": ""}, "concessionaire_name"),
    ({"payer_reference": "a" * 21}, "payer_reference"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payment_amount": Decimal("1.001")}, "payment_amount"),
    ({"our_number": "123"}, "our_number"),
])
def test_unicred_unimed_lavras_invalid_o_is_atomic(remittance, concession, changes, field):
    invalid = replace(concession, **{"payer_reference": "guia-2", **changes})
    result = generate(
        replace(remittance, payments=(concession, invalid)),
        concession_profile="unimed_lavras_2023", concession_service="20",
    )

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.payer_reference)


def test_unicred_unimed_lavras_concession_limit(remittance, concession):
    options = {"concession_profile": "unimed_lavras_2023", "concession_service": "22"}
    allowed = generate(replace(remittance, payments=(concession,) * 99999), **options)

    assert allowed.errors == ()
    assert allowed.content.split(b"\r\n")[-2][17:29] == b"000001100003"

    excess = generate(replace(remittance, payments=(concession,) * 100000), **options)
    assert excess.content is None
    assert (excess.errors[0].field, excess.errors[0].reference) == ("payments", None)
