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


def generate(remittance, **options):
    return pagfor.SicrediPagForGenerator().generate(remittance, **options)


def pix_transfer(key="Contato@Example.com", document="01234567890"):
    return pagfor.PixTransferPayment(IdentifiedParty("José", document), date(2026, 12, 15),
                                     Decimal("19.95"), "ref-123456789012", key)


@pytest.mark.parametrize("key,doc,code,encoded", [
    ("+5511991234567", "01234567890", "01", "+5511991234567"),
    ("Contato@Example.com", "01234567890", "02", "contato@example.com"),
    ("01234567890", "01234567890", "03", ""),
    ("98765432000101", "98765432000101", "03", ""),
    ("6ABCBDE0-1234-5678-90AB-112233445566", "01234567890", "04", "6abcbde0-1234-5678-90ab-112233445566"),
])
def test_pix_transfer_layout_sicredi(remittance, key, doc, code, encoded):
    item = pix_transfer(key, doc)
    second = replace(item, pix_txid="Ref123", message="Lote 2", amount=Decimal("0.05"))
    result = generate(replace(remittance, payments=(item, second)))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in lines)
    header, batch, a1, b1, a2, b2, subtotal, trailer = lines
    assert header[163:166] == "082" and batch[:17] == "74800011C2045042 "
    expected_a = (
        "7480001300001A000009" + "0" * 8 + " " + "0" * 13 + " " + "JOSE".ljust(30)
        + item.reference.ljust(20) + "15122026BRL" + "0" * 15 + "000000000001995"
        + " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    )
    registration = ("1" if len(doc) == 11 else "2") + doc.zfill(14)
    expected_b = "7480001300002B" + code + " " + registration + " " * 95 + encoded.ljust(99) + " " * 14
    assert a1 == expected_a
    assert b1 == expected_b
    assert a2 == "7480001300003" + expected_a[13:119] + "000000000000005" + expected_a[134:]
    assert b2 == ("7480001300004" + expected_b[13:32] + "Ref123".ljust(30) + "Lote 2".ljust(65) + expected_b[127:])
    assert subtotal[17:41] == "000006000000000000002000" and trailer[17:29] == "000001000008"


def test_pix_transfer_sicredi_accepts_optional_account(remittance):
    item = replace(pix_transfer(), beneficiary=remittance.payments[0].beneficiary)
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode().splitlines()[2][20:43] == "7480432150000000001238X"


@pytest.mark.parametrize("layout", ["legacy_082_042", "current_089_045"])
@pytest.mark.parametrize("banking", [False, True])
def test_pix_rejects_unrepresented_payment_account_number(remittance, pix_banking_transfer, layout, banking):
    account = replace(pix_banking_transfer.beneficiary.bank_account, account_type="02",
                      payment_account_number="12345678901234567890")
    invalid = replace(pix_banking_transfer, beneficiary=replace(pix_banking_transfer.beneficiary, bank_account=account),
                      pix_key=None if banking else "Contato@Example.com", ispb="01234567" if banking else None)
    valid_account = replace(account, payment_account_number=None, account_type="02" if banking else None)
    valid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=valid_account))
    assert not generate(replace(remittance, payments=(valid,)), account_layout=layout).errors
    result = generate(replace(remittance, payments=(valid, invalid)), account_layout=layout)
    assert result.content is None
    assert result.errors[0].field == "payment_account_number"


def test_pix_transfer_sicredi_supplied_account_with_missing_dv(remittance):
    payee = remittance.payments[0].beneficiary
    account = replace(payee.bank_account, account_digit=" ")
    item = replace(pix_transfer(), beneficiary=replace(payee, bank_account=account))
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode().splitlines()[2][20:43] == "7480432150000000001230X"


def test_pix_current_rejects_missing_dv_when_account_is_supplied(remittance):
    payee = remittance.payments[0].beneficiary
    account = replace(payee.bank_account, account_digit=" ")
    item = replace(pix_transfer(), beneficiary=replace(payee, bank_account=account))

    result = generate(replace(remittance, payments=(item,)), account_layout="current_089_045")

    assert result.content is None
    assert result.errors[0].field == "account_digit"
    assert result.errors[0].reference == item.reference


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "pix.example.com/cob/a"}, "pix_key"),
    ({"pix_key": "+12"}, "pix_key"),
    ({"pix_key": "+551199123456"}, "pix_key"),
    ({"pix_key": "+5501991234567"}, "pix_key"),
    ({"pix_key": "contato@empresa"}, "pix_key"),
    ({"pix_key": "contato@empresa.123"}, "pix_key"),
    ({"pix_key": "98765432100"}, "pix_key"),
    ({"message": "x" * 66}, "message"),
    ({"pix_txid": "x" * 31}, "pix_txid"),
    ({"reference": "x" * 17}, "reference"),
    ({"beneficiary": None}, "beneficiary"),
])
def test_pix_transfer_sicredi_invalid_second_guide_is_atomic(remittance, changes, field):
    first = pix_transfer()
    second = replace(first, **{"reference": "item-2", **changes})
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, second.reference)]



@pytest.fixture
def pix_banking_transfer():
    account = BankAccount("341", "4321", "5", "123", "8", "X", "01")
    beneficiary = Beneficiary("José", "01234567890", account)
    return replace(pix_transfer(), beneficiary=beneficiary, pix_key=None, ispb="01234567")


@pytest.mark.parametrize("document,account_type,account_digit,txid,registration,banking_block,destination", [
    ("01234567890", "01", "8", None, "100001234567890", "000012345678900123456701", "3410432150000000001238X"),
    ("98765432000101", "02", " ", "", "298765432000101", "987654320001010123456702", "3410432150000000001230X"),
    ("01234567890", "03", "8", "TX1234567890123456789012345678",
     "100001234567890", "000012345678900123456703", "3410432150000000001238X"),
])
def test_pix_banking_data_sicredi_layout(
    remittance, pix_banking_transfer, document, account_type, account_digit, txid, registration, banking_block, destination,
):
    payee = pix_banking_transfer.beneficiary
    account = replace(payee.bank_account, account_type=account_type, account_digit=account_digit)
    item = replace(pix_banking_transfer, beneficiary=replace(payee, tax_id=document, bank_account=account), pix_txid=txid)
    result = generate(replace(remittance, payments=(item,)))

    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in records] == [240] * 6
    _, batch, a, b, subtotal, trailer = records
    assert batch[:17] == "74800011C2045042 "
    assert a == (
        "7480001300001A000009" + destination + "JOSE".ljust(30) + "ref-123456789012".ljust(20)
        + "15122026BRL" + "0" * 15 + "000000000001995" + " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    )
    assert b[:17] == "7480001300002B05 "
    assert b[17:32] == registration
    assert b[32:62] == (txid or "").ljust(30)
    assert b[62:67] == " " * 5
    assert b[67:91] == banking_block
    assert b[91:] == " " * 149
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


def test_pix_banking_data_sicredi_preserves_banco_do_brasil_ispb(remittance, pix_banking_transfer):
    payee = pix_banking_transfer.beneficiary
    account = replace(payee.bank_account, bank_code="001")
    payment = replace(pix_banking_transfer, beneficiary=replace(payee, bank_account=account), ispb="00000000")
    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, _, a, b, _, _ = result.content.decode("ascii").splitlines()
    assert len(a) == len(b) == 240
    assert a[13:23] == "A000009001"
    assert b[13:16] == "B05"
    assert b[81:89] == "00000000"


def test_pix_banking_data_sicredi_can_share_batch_with_keys(remittance, pix_banking_transfer):
    first = pix_transfer("+5511991234567")
    middle = replace(pix_banking_transfer, amount=Decimal("0.07"))
    last = replace(pix_transfer("6ABCBDE0-1234-5678-90AB-112233445566"), amount=Decimal("0.03"))
    result = generate(replace(remittance, payments=(first, middle, last)))

    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert [len(line) for line in lines] == [240] * 10
    assert lines[1][:17] == "74800011C2045042 "
    assert [line[8:17] for line in lines[2:8]] == [
        "00001A000", "00002B01 ", "00003A000", "00004B05 ", "00005A000", "00006B04 ",
    ]
    assert lines[8][17:41] == "000008000000000000002005"
    assert lines[9][17:29] == "000001000010"


@pytest.mark.parametrize("payment_changes,account_changes,field", [
    ({"beneficiary": IdentifiedParty("José", "01234567890")}, {}, "beneficiary"),
    ({"beneficiary": Beneficiary("José", "01234567890", None)}, {}, "bank_account"),
    ({}, {"account_number": "ABC"}, "account_number"),
    ({}, {"account_digit": ""}, "account_digit"),
    ({}, {"account_type": None}, "account_type"),
    ({}, {"account_type": "04"}, "account_type"),
    ({"ispb": None}, {}, "ispb"),
    ({"ispb": "ABCDEFGH"}, {}, "ispb"),
    ({"ispb": "1234567"}, {}, "ispb"),
    ({"ispb": "012345678"}, {}, "ispb"),
    ({"message": "Motivo"}, {}, "message"),
    ({"pix_txid": "X" * 31}, {}, "pix_txid"),
    ({"pix_key": "", "ispb": None}, {}, "pix_key"),
])
def test_pix_banking_data_sicredi_invalid_second_item_is_atomic(
    remittance, pix_banking_transfer, payment_changes, account_changes, field,
):
    payee = pix_banking_transfer.beneficiary
    account = replace(payee.bank_account, **account_changes)
    changes = {"reference": "item-2", "beneficiary": replace(payee, bank_account=account), **payment_changes}
    second = replace(pix_banking_transfer, **changes)
    result = generate(replace(remittance, payments=(pix_transfer(), second)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "item-2")


def test_pix_transfer_sicredi_batch_restrictions(remittance, boleto):
    pix = pix_transfer()
    for other in (boleto, remittance.payments[0]):
        for pair in ((pix, other), (other, pix)):
            result = generate(replace(remittance, payments=pair))
            assert result.content is None and result.errors[0].field == "payments"
    excess = generate(replace(remittance, payments=(pix,) * 10001))
    assert excess.content is None and excess.errors[0].field == "payments"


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


def test_sicredi_current_arrecadacao_writes_089_012_and_current_trailers(remittance, concession):
    second = replace(concession, barcode="82600000000000500010000000000000000000000001",
                     payer_reference="", payment_amount=Decimal("0.05"))
    result = generate(
        replace(remittance, payments=(concession, second)), concession_layout="current_089_012",
    )

    assert result.errors == ()
    header, batch, first, other, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, first, other, subtotal, trailer))
    assert header[32:52] == batch[32:52] == "0a42" + " " * 16
    assert header[163:171] == "08901600"
    assert batch[:17] == "74800011C2211012 "
    assert batch[220:222] == " " * 2 and batch[222:224] == "01" and batch[224:] == " " * 16
    assert first == (
        "7480001300001O000" + concession.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + " " * 98
    )
    assert other[8:17] == "00002O000"
    assert other[107:] == "000000000000005" + " " * 118
    assert subtotal == "74800015" + " " * 9 + "000004000000000000001812" + "0" * 18 + " " * 181
    assert trailer == "74899999" + " " * 9 + "000001000006" + "0" * 6 + " " * 205


def test_sicredi_legacy_arrecadacao_remains_default_and_explicit(remittance, concession):
    scheduled = replace(remittance, payments=(concession,))

    default = generate(scheduled)
    explicit = generate(scheduled, concession_layout="legacy_082_042")

    assert default.errors == explicit.errors == ()
    assert default.content == explicit.content
    header, batch, _, subtotal, trailer = default.content.decode("ascii").splitlines()
    assert header[32:52] == batch[32:52] == "0a42".ljust(20)
    assert header[163:171] == "08201600" and batch[:17] == "74800011C2211042 "
    assert batch[220:] == " " * 20
    assert subtotal[41:] == "0" * 24 + " " * 175
    assert trailer == "74899999" + " " * 9 + "000001000005" + "0" * 6 + " " * 205


def _non_concession_current_profile_payment(kind, remittance, boleto):
    if kind == "account":
        return remittance.payments[0]
    if kind == "boleto":
        return boleto
    if kind == "pix":
        return pix_transfer()
    if kind == "gps":
        return pagfor.GpsPayment(
            "2100", "CNPJ", remittance.company.tax_id, "Empresa", "112026", Decimal("1"), Decimal("0"),
            Decimal("0"), date(2026, 12, 15), "gps-1", "",
        )
    if kind == "darf":
        return pagfor.DarfPayment(
            "0561", remittance.company.tax_id, "Empresa", date(2026, 11, 30), "0", Decimal("1"), Decimal("0"),
            Decimal("0"), date(2026, 12, 15), date(2026, 12, 15), "darf-1", "",
        )
    if kind == "simples":
        return pagfor.DarfSimplesPayment(
            remittance.company.tax_id, "Empresa", date(2026, 11, 30), Decimal("1"), Decimal("1"), Decimal("1"),
            Decimal("0"), Decimal("0"), date(2026, 12, 15), "simples-1", "",
        )
    return pagfor.DarjPayment(
        "59", remittance.company.tax_id, "Empresa", "12345678", "ABC123", Decimal("1"), Decimal("0"),
        Decimal("0"), Decimal("0"), date(2026, 12, 15), "112026", date(2026, 12, 15), "darj-1", "",
    )


@pytest.mark.parametrize("kind", ["account", "boleto", "pix", "darj"])
def test_sicredi_current_012_rejects_modes_other_than_o_or_documented_n(remittance, concession, boleto, kind):
    other = _non_concession_current_profile_payment(kind, remittance, boleto)
    for payments in ((concession, other), (other, concession), (other,)):
        result = generate(replace(remittance, payments=payments), concession_layout="current_089_012")

        assert result.content is None
        assert result.errors[0].field == "payments"


@pytest.mark.parametrize("layout", ["unknown", "", None, True])
def test_sicredi_current_arrecadacao_rejects_unknown_layout(remittance, concession, layout):
    result = generate(replace(remittance, payments=(concession,)), concession_layout=layout)

    assert result.content is None
    assert result.errors[0].field == "concession_layout"


def test_sicredi_current_arrecadacao_rejects_historical_taxes_and_long_agreement(remittance, concession):
    current = replace(remittance, payments=(concession,))
    historical = generate(current, concession_layout="current_089_012", historical_taxes=True)
    long_agreement = generate(
        replace(current, company=replace(current.company, agreement_code="abcde")),
        concession_layout="current_089_012",
    )

    assert historical.content is None and historical.errors[0].field == "historical_taxes"
    assert long_agreement.content is None and long_agreement.errors[0].field == "agreement_code"


def _incompatible_current_origin_company(remittance, kind):
    company = remittance.company
    account = company.bank_account
    if kind == "tax_id":
        return replace(company, tax_id="0" * 14)
    if kind == "agreement_code":
        return replace(company, agreement_code="0000")
    if kind == "branch_number":
        return replace(company, bank_account=replace(account, branch_number="0"))
    if kind == "account_number":
        return replace(company, bank_account=replace(account, account_number="0"))
    if kind == "account_digit":
        return replace(company, bank_account=replace(account, account_digit="X"))
    return replace(company, name="0000")


@pytest.mark.parametrize("kind", ["tax_id", "agreement_code", "branch_number", "account_number", "account_digit", "name"])
def test_sicredi_current_arrecadacao_rejects_origin_fields_incompatible_with_return_and_cancellation(
    remittance, concession, kind,
):
    current = replace(remittance, company=_incompatible_current_origin_company(remittance, kind), payments=(concession,))

    result = generate(current, concession_layout="current_089_012")

    assert result.content is None
    assert result.errors[0].field == kind


@pytest.mark.parametrize("changes,field", [
    ({"concessionaire_name": " Águas"}, "concessionaire_name"),
    ({"concessionaire_name": "0000"}, "concessionaire_name"),
    ({"payer_reference": " guia-2"}, "payer_reference"),
    ({"payer_reference": "0000"}, "payer_reference"),
])
def test_sicredi_current_arrecadacao_rejects_items_that_would_block_cancellation(
    remittance, concession, changes, field,
):
    invalid = replace(concession, **({"payer_reference": "guia-2"} | changes))

    result = generate(
        replace(remittance, payments=(concession, invalid)), concession_layout="current_089_012",
    )

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, invalid.payer_reference)


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1" * 44}, "barcode"), ({"barcode": "8" * 48}, "barcode"),
    ({"payer_reference": "a" * 21}, "payer_reference"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
])
def test_sicredi_invalid_arrecadacao_is_atomic(remittance, concession, changes, field):
    invalid = replace(concession, **{"payer_reference": "guia-2", **changes})
    result = generate(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, invalid.payer_reference)


@pytest.mark.parametrize("payer_reference", ["", "guia-2"])
@pytest.mark.parametrize("historical_taxes", [False, True])
def test_sicredi_arrecadacao_rejects_historical_cancellation_reference(
    remittance, concession, payer_reference, historical_taxes,
):
    scheduled = replace(concession, payer_reference=payer_reference, our_number="12345678901234567890")
    result = pagfor.SicrediPagForGenerator().generate(
        replace(remittance, payments=(concession, scheduled)), historical_taxes=historical_taxes,
    )

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("our_number", payer_reference)


def test_sicredi_arrecadacao_requires_separate_batch(remittance, concession, boleto):
    gps = pagfor.GpsPayment("2100", "CNPJ", remittance.company.tax_id, "Empresa", "112026", Decimal("1"),
                            Decimal("0"), Decimal("0"), date(2026, 12, 15), "gps-1", "")
    for other in (boleto, remittance.payments[0], gps):
        for payments in ((other, concession), (concession, other)):
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            assert result.errors[0].field == "payments"


@pytest.mark.parametrize("options", [{}, {"concession_layout": "current_089_012"}])
def test_sicredi_arrecadacao_limit(remittance, concession, options):
    allowed = generate(replace(remittance, payments=(concession,) * 10000), **options)
    assert allowed.errors == ()
    assert allowed.content.split(b"\r\n")[-3][17:23] == b"010002"
    result = generate(replace(remittance, payments=(concession,) * 10001), **options)
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", None)


@pytest.fixture
def boleto():
    return BoletoPayment(
        "7489" + "1" * 40, "Beneficiário", date(2026, 12, 17), Decimal("12.34"), Decimal("0.10"),
        Decimal("0.01"), date(2026, 12, 16), Decimal("12.25"), "ref-a", "",
        IdentifiedParty("Pagadora", "12345678000195"), IdentifiedParty("José", "01234567890"),
    )


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "02"}, "account_type"),
    ({"account_type": "03"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_sicredi_rejects_unrepresented_origin_across_profiles(remittance, boleto, concession, changes, field):
    generator = pagfor.SicrediPagForGenerator()
    account = remittance.payments[0]
    gps = _non_concession_current_profile_payment("gps", remittance, boleto)
    scenarios = (
        (account, {}), (pix_transfer(), {}), (boleto, {}), (concession, {}), (gps, {}),
        (account, {"account_layout": "current_089_045"}),
        (pix_transfer(), {"account_layout": "current_089_045"}),
        (boleto, {"boleto_layout": "current_089_040"}),
        (concession, {"concession_layout": "current_089_012"}),
        (gps, {"concession_layout": "current_089_012"}),
    )
    for payment, options in scenarios:
        batch = replace(remittance, payments=(payment,))
        assert not generator.generate(batch, **options).errors
        origin = replace(batch.company.bank_account, **changes)
        invalid = replace(batch, company=replace(batch.company, bank_account=origin))
        result = generator.generate(invalid, **options)
        assert result.content is None and result.errors[0].field == field

    origin = replace(remittance.company.bank_account, **changes)
    invalid = replace(remittance, company=replace(remittance.company, bank_account=origin))
    results = (
        generator.generate_payroll(invalid),
        generator.generate_payroll_cancellation(invalid),
        generator.generate_payroll_batches((invalid,)),
        generator.generate_batches((invalid,), layout="current_089", channel="internet"),
    )
    assert all(result.content is None and result.errors[0].field == field for result in results)


def test_sicredi_accepts_explicit_checking_origin(remittance):
    generator = pagfor.SicrediPagForGenerator()
    origin = replace(remittance.company.bank_account, account_type="01")
    batch = replace(remittance, company=replace(remittance.company, bank_account=origin))
    assert not generator.generate(batch).errors
    assert not generator.generate(batch, account_layout="current_089_045").errors
    assert not generator.generate_payroll(batch).errors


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


@pytest.mark.parametrize("dda", [False, True])
def test_sicredi_dda_after_0152(remittance, boleto, dda):
    linked = replace(boleto, dda_linked=True, payer=IdentifiedParty("Agregador", "01234567890"))
    result = generate(replace(remittance, payments=(linked, boleto)), dda=dda)
    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "74800011C0330042 "
    codes = ["J000", "J 0152", "J 0053", "J000", "J 0152"] + (["J 0053"] if dda else [])
    assert len(details) == len(codes)
    for seq, (detail, code) in enumerate(zip(details, codes), 1):
        assert len(detail) == 240 and detail.startswith(f"74800013{seq:05d}{code}")
    company = "2012345678000195" + "COMERCIO SUL".ljust(40)
    aggregator = "1000001234567890" + "AGREGADOR".ljust(40)
    assert details[2][19:] == company + aggregator + " " * 109
    assert details[1][19:] == aggregator + "1000001234567890" + "JOSE".ljust(40) + "0" * 16 + " " * 93
    if dda:
        assert details[5][19:] == company + "2012345678000195" + "PAGADORA".ljust(40) + " " * 109
    assert subtotal[17:41] == f"{len(codes) + 2:06d}000000000000002450"
    assert trailer[17:29] == f"000001{len(codes) + 4:06d}"


@pytest.mark.parametrize("dda,linked,field", [(False, True, "dda_linked"), (True, False, "dda")])
def test_sicredi_qr_rejects_dda(remittance, boleto, dda, linked, field):
    qr = replace(boleto, barcode="", pix_key="pix.exemplo.br/cob/1", dda_linked=linked)
    result = generate(replace(remittance, payments=(qr,)), dda=dda)
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, qr.payer_reference)]


@pytest.mark.parametrize("kind,options", [
    ("pix", {}),
    ("darj", {"historical_taxes": True}),
    ("concession", {"concession_layout": "current_089_012"}),
])
def test_sicredi_non_boleto_routes_reject_dda(remittance, boleto, concession, kind, options):
    item = concession if kind == "concession" else _non_concession_current_profile_payment(kind, remittance, boleto)
    result = generate(replace(remittance, payments=(item,)), dda=True, **options)
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_sicredi_dda_accepts_10000_titles(remittance, boleto):
    result = generate(replace(remittance, payments=(boleto,) * 10000), dda=True)
    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[-3][:19] == b"7480001330000J 0053"
    assert rows[-2][17:41] == b"030002000000000012250000"
    assert rows[-1][23:29] == b"030004"


@pytest.mark.parametrize("dda", [False, True])
def test_sicredi_title_limit_before_serialization(remittance, boleto, dda, monkeypatch):
    def unexpected_record(*fields):
        pytest.fail("O lote com 10001 boletos iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_transfer_042._record", unexpected_record)
    result = generate(replace(remittance, payments=(boleto,) * 10001), dda=dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", None)
    assert error.message == "O lote de cobranças admite até 10000 pagamentos."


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


def ted_by_ispb(payment, ispb="01234567"):
    return replace(external(payment, "TED", "888", "00010"), ispb=ispb)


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


@pytest.fixture
def order_payment(remittance):
    beneficiary = Beneficiary(
        "José da Silva", "01234567890", BankAccount("341", "4321", "5", "123", "8"),
    )
    return AccountPayment(
        beneficiary, date(2026, 12, 15), Decimal("10000.00"), "OP-12345678901234567", "000", "OP",
    )


@pytest.mark.parametrize("route", ["internal", "ted", "op"])
@pytest.mark.parametrize("change,field", [
    ({"account_type": "02"}, "account_type"),
    ({"account_type": "03"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
    ({"bb_conventional_b": True}, "bb_conventional_b"),
])
def test_current_account_rejects_unsupported_data(remittance, order_payment, route, change, field):
    payment = remittance.payments[0] if route == "internal" else (
        external(remittance.payments[0], "TED", "018", "00010") if route == "ted" else order_payment
    )
    if field == "bb_conventional_b":
        payment = replace(payment, **change)
    else:
        payee = payment.beneficiary
        payment = replace(payment, beneficiary=replace(payee, bank_account=replace(payee.bank_account, **change)))
    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")
    assert result.content is None
    assert result.errors[0].field == field
    assert result.errors[0].reference == payment.reference


@pytest.mark.parametrize(("kind", "form", "chamber", "destination", "purpose"), [
    ("internal", "01", "000", "7480432150000000001238X", " " * 5),
    ("ted", "41", "018", "34104321 0000000001238 ", "00010"),
])
def test_sicredi_current_account_writes_089_045_a_b_and_current_trailers(
    remittance, kind, form, chamber, destination, purpose,
):
    """Catches current credit/TED falling back to 082/042 or the OP-only form 10."""
    payment = remittance.payments[0] if kind == "internal" else external(remittance.payments[0], "TED", "018", "00010")

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, subtotal, trailer)] == [240] * 6
    assert header[:17] == "74800000" + " " * 9
    assert header[17:52] == "212345678000195" + "0a42" + " " * 16
    assert header[163:171] == "08901600"
    assert batch[:17] == f"74800011C20{form}045 "
    assert batch[17:52] == "212345678000195" + "0a42" + " " * 16
    assert batch[220:] == " " * 20
    assert a[:43] == "7480001300001A000" + chamber + destination
    assert a[43:73] == "JOSE".ljust(30)
    assert a[73:93] == "ref-123456789012".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:154] == " " * 20
    assert a[154:177] == "0" * 23
    assert a[177:219] == " " * 42
    assert a[219:224] == purpose
    assert a[224:] == " " * 5 + "0" + " " * 10
    assert b[:32] == "7480001300002B   100001234567890"
    assert b[32:] == " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0" + " " * 14
    assert subtotal == "74800015" + " " * 9 + "000004000000000000001995" + "0" * 18 + " " * 181
    assert trailer == "74899999" + " " * 9 + "000001000006" + "0" * 6 + " " * 205


def test_sicredi_current_ted_by_ispb_writes_888_and_segment_b_tail(remittance):
    payment = ted_by_ispb(remittance.payments[0])

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "74800011C2041045 "
    assert a[17:43] == "88834104321 0000000001238 "
    assert a[219:224] == "00010"
    assert b[:32] == "7480001300002B   100001234567890"
    assert b[32:226] == " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0"
    assert b[226:232] == " " * 6 and b[232:240] == "01234567"
    assert subtotal[17:41] == "000004000000000000001995" and trailer[17:29] == "000001000006"


def test_sicredi_current_ted_by_ispb_can_share_form_41_with_compe(remittance):
    compe = external(remittance.payments[0], "TED", "018", "00010")
    ispb = replace(ted_by_ispb(remittance.payments[0]), reference="TED-ISPB-02", amount=Decimal("0.07"))

    result = generate(replace(remittance, payments=(compe, ispb)), account_layout="current_089_045")

    assert result.errors == ()
    _, batch, first_a, first_b, second_a, second_b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "74800011C2041045 "
    assert first_a[17:20] == "018" and first_b[232:240] == " " * 8
    assert second_a[17:20] == "888" and second_b[232:240] == "01234567"
    assert subtotal[17:41] == "000006000000000000002002" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"clearing_house_code": "018"}, "clearing_house_code"),
    ({"ispb": None}, "ispb"),
    ({"ispb": "1234567"}, "ispb"),
    ({"ispb": "0123456A"}, "ispb"),
    ({"ispb": "00000000"}, "ispb"),
])
def test_sicredi_current_ted_by_ispb_rejects_invalid_route_atomically(remittance, changes, field):
    valid = external(remittance.payments[0], "TED", "018", "00010")
    invalid = replace(ted_by_ispb(remittance.payments[0]), reference="TED-ISPB-INVALID", **changes)

    result = generate(replace(remittance, payments=(valid, invalid)), account_layout="current_089_045")

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


@pytest.mark.parametrize(("key", "code", "encoded"), [
    ("+5511991234567", "01", "+5511991234567"),
    ("Contato@Example.com", "02", "contato@example.com"),
    ("01234567890", "03", ""),
    ("6ABCBDE0-1234-5678-90AB-112233445566", "04", "6abcbde0-1234-5678-90ab-112233445566"),
])
def test_sicredi_current_pix_key_writes_089_045_with_twenty_character_reference(remittance, key, code, encoded):
    """Catches current Pix reusing the legacy A serializer, which limits the reference to 16 positions."""
    payment = replace(pix_transfer(key), reference="PIX-CURRENT-REF-1234")

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, subtotal, trailer)] == [240] * 6
    assert header[163:171] == "08901600"
    assert batch[:17] == "74800011C2045045 "
    assert a[:43] == "7480001300001A000009" + "0" * 8 + " " + "0" * 13 + " "
    assert a[43:73] == "JOSE".ljust(30)
    assert a[73:93] == payment.reference
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:17] == "7480001300002B" + code + " "
    assert b[32:62] == " " * 30
    assert b[62:127] == " " * 65
    assert b[127:226] == encoded.ljust(99)
    assert b[226:] == " " * 14
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


def test_sicredi_current_pix_banking_data_writes_destination_and_b05(remittance, pix_banking_transfer):
    """Catches Pix 05 using the key-only A destination or legacy file and batch versions."""
    payment = replace(pix_banking_transfer, reference="PIX-CURRENT-REF-1234", pix_txid="TXID-CURRENT-05")

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, subtotal, trailer)] == [240] * 6
    assert header[163:171] == "08901600"
    assert batch[:17] == "74800011C2045045 "
    assert a[:43] == "7480001300001A0000093410432150000000001238X"
    assert a[43:73] == "JOSE".ljust(30)
    assert a[73:93] == payment.reference
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:17] == "7480001300002B05 "
    assert b[17:32] == "100001234567890"
    assert b[32:62] == "TXID-CURRENT-05".ljust(30)
    assert b[62:67] == " " * 5
    assert b[67:91] == "000012345678900123456701"
    assert b[91:] == " " * 149
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


def test_sicredi_current_pix_key_preserves_destination_when_account_is_supplied(remittance):
    payment = replace(
        pix_transfer(), beneficiary=remittance.payments[0].beneficiary, reference="pix-current-1",
    )

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][20:43] == "7480432150000000001238X"


def test_sicredi_current_pix_rejects_reference_over_twenty_characters_atomically(remittance):
    valid = replace(pix_transfer(), reference="pix-current-1")
    invalid = replace(valid, reference="X" * 21)

    result = generate(replace(remittance, payments=(valid, invalid)), account_layout="current_089_045")

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("reference", invalid.reference)


def test_sicredi_current_pix_can_mix_keys_and_banking_data(remittance, pix_banking_transfer):
    first = replace(pix_transfer("+5511991234567"), reference="pix-current-1")
    middle = replace(pix_banking_transfer, reference="pix-current-2", amount=Decimal("0.07"))
    last = replace(pix_transfer("6ABCBDE0-1234-5678-90AB-112233445566"), reference="pix-current-3", amount=Decimal("0.03"))

    result = generate(replace(remittance, payments=(first, middle, last)), account_layout="current_089_045")

    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert [len(line) for line in lines] == [240] * 10
    assert lines[0][163:171] == "08901600"
    assert lines[1][:17] == "74800011C2045045 "
    assert [line[8:17] for line in lines[2:8]] == [
        "00001A000", "00002B01 ", "00003A000", "00004B05 ", "00005A000", "00006B04 ",
    ]
    assert lines[2][20:43] == "0" * 8 + " " + "0" * 13 + " "
    assert lines[4][20:43] == "3410432150000000001238X"
    assert lines[8][17:41] == "000008000000000000002005"
    assert lines[9][17:29] == "000001000010"


def test_sicredi_current_pix_rejects_mixed_account_payment_atomically(remittance):
    pix = replace(pix_transfer(), reference="pix-current-1")
    account, = remittance.payments

    for payments in ((pix, account), (account, pix)):
        result = generate(replace(remittance, payments=payments), account_layout="current_089_045")
        assert result.content is None
        assert result.errors[0].field == "payments"


@pytest.mark.parametrize("key", [
    "+5511991234567", "contato@exemplo.com.br", "01234567890", "6ABCBDE0-1234-5678-90AB-112233445566", None,
])
def test_sicredi_current_pix_cancellation_reissues_a_and_preserves_b(remittance, pix_banking_transfer, key):
    payment = pix_banking_transfer if key is None else pix_transfer(key)
    payment = replace(payment, reference="pix-current-1")
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(payment.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert cancelled.errors == ()
    before = original.content.decode("ascii").splitlines()
    output = cancelled.content.decode("ascii").splitlines()
    assert output[1] == before[1]
    assert output[2] == before[2][:14] + "999" + before[2][17:]
    assert output[3] == before[3]
    assert output[-2][17:41] == before[-2][17:41]


@pytest.mark.parametrize("key,row,index,value", [
    ("+5511991234567", 2, 20, "3410432150000000001238X"),
    ("contato@exemplo.com.br", 2, 20, "3410432150000000001238X"),
    ("6ABCBDE0-1234-5678-90AB-112233445566", 2, 20, "3410432150000000001238X"),
    (None, 3, 62, "LIVRE"),
])
def test_sicredi_current_pix_cancellation_preserves_valid_external_fields(
    remittance, pix_banking_transfer, key, row, index, value,
):
    payment = pix_banking_transfer if key is None else pix_transfer(key)
    payment = replace(payment, reference="pix-current-1")
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")
    lines = original.content.decode("ascii").splitlines()
    lines[row] = lines[row][:index] + value + lines[row][index + len(value):]

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        ("\r\n".join(lines) + "\r\n").encode("ascii"), payer_references=(payment.reference,),
        last_file_sequence=78, generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == cancelled.errors == ()
    before = lines
    output = cancelled.content.decode("ascii").splitlines()
    assert output[2] == before[2][:14] + "999" + before[2][17:]
    assert output[3] == before[3]


@pytest.mark.parametrize("key,row,index,value", [
    ("+5511991234567", 2, 17, "000"),
    ("contato@exemplo.com.br", 3, 14, "06"),
    (None, 3, 89, "04"),
    (None, 2, 20, "00000000 0000000000000 "),
    ("contato@exemplo.com.br", 3, 127, "CONTATO@EXEMPLO.COM.BR"),
])
def test_sicredi_current_pix_cancellation_rejects_invalid_a_or_b(
    remittance, pix_banking_transfer, key, row, index, value,
):
    payment = pix_banking_transfer if key is None else pix_transfer(key)
    payment = replace(payment, reference="pix-current-1")
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")
    lines = original.content.decode("ascii").splitlines()
    lines[row] = lines[row][:index] + value + lines[row][index + len(value):]

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        ("\r\n".join(lines) + "\r\n").encode("ascii"), payer_references=(payment.reference,),
        last_file_sequence=78, generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert cancelled.content is None
    assert cancelled.errors[0].field == "original_content"


@pytest.mark.parametrize("account_changes,field", [
    ({"bank_code": "000"}, "bank_code"),
    ({"branch_number": "00000"}, "branch_number"),
    ({"account_number": "0"}, "account_number"),
    ({"account_digit": " "}, "account_digit"),
])
def test_sicredi_current_pix_banking_data_rejects_unidentified_destination_atomically(
    remittance, pix_banking_transfer, account_changes, field,
):
    payee = pix_banking_transfer.beneficiary
    account = replace(payee.bank_account, **account_changes)
    invalid = replace(
        pix_banking_transfer, reference="pix-invalid", beneficiary=replace(payee, bank_account=account),
    )

    result = generate(
        replace(remittance, payments=(pix_banking_transfer, invalid)), account_layout="current_089_045",
    )

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_sicredi_current_pix_banking_data_preserves_explicit_zero_digit(remittance, pix_banking_transfer):
    payee = pix_banking_transfer.beneficiary
    account = replace(payee.bank_account, account_digit="0")
    payment = replace(pix_banking_transfer, beneficiary=replace(payee, bank_account=account))

    result = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][41] == "0"


@pytest.mark.parametrize("kind", ["internal", "ted", "ted_ispb"])
def test_sicredi_current_account_round_trips_through_cancellation(remittance, kind):
    """Catches an A/B generated in the current profile being rejected by the existing exclusion route."""
    payment = (
        remittance.payments[0] if kind == "internal" else external(remittance.payments[0], "TED", "018", "00010")
        if kind == "ted" else ted_by_ispb(remittance.payments[0])
    )
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(payment.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == cancelled.errors == ()
    before = original.content.decode("ascii").splitlines()
    output = cancelled.content.decode("ascii").splitlines()
    assert output[1] == before[1]
    assert output[2] == before[2][:14] + "999" + before[2][17:]
    assert output[3:] == before[3:]


def test_sicredi_current_ted_by_ispb_cancellation_rejects_invalid_segment_b_tail(remittance):
    payment = ted_by_ispb(remittance.payments[0])
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")
    rows = original.content.decode("ascii").splitlines()
    rows[3] = rows[3][:232] + "00000000"

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        ("\r\n".join(rows) + "\r\n").encode("ascii"), payer_references=(payment.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )

    assert original.errors == ()
    assert cancelled.content is None
    assert [(error.field, error.reference) for error in cancelled.errors] == [("original_content", None)]


@pytest.mark.parametrize("chamber,ispb", [("018", None), ("888", "01234567")])
@pytest.mark.parametrize(("purpose", "accepted"), [
    ("00001", True), ("00011", True), ("00101", True), ("99999", False),
])
def test_sicredi_current_ted_accepts_only_official_purposes(remittance, chamber, ispb, purpose, accepted):
    """Catches a TED generated with a purpose the Sicredi return/cancellation rejects."""
    payment = replace(external(remittance.payments[0], "TED", chamber, purpose), ispb=ispb)
    original = generate(replace(remittance, payments=(payment,)), account_layout="current_089_045")

    if not accepted:
        assert original.content is None
        assert [(error.field, error.reference) for error in original.errors] == [("transfer_code", payment.reference)]
        return

    cancelled = pagfor.SicrediPagForGenerator().generate_cancellation(
        original.content, payer_references=(payment.reference,), last_file_sequence=78,
        generated_at=datetime(2026, 12, 10, 9, 5, 4),
    )
    assert original.errors == cancelled.errors == ()
    assert original.content.decode("ascii").splitlines()[2][219:224] == purpose


@pytest.mark.parametrize(("kind", "changes", "field"), [
    ("internal", {"transfer_method": "DOC", "clearing_house_code": "700", "transfer_code": "07"}, "transfer_method"),
    ("internal", {"ispb": "12345678"}, "ispb"),
    ("internal", {"reference": " ref-123456789012"}, "reference"),
    ("internal", {"reference": "0" * 20}, "reference"),
    ("internal", {"reference": "X" * 21}, "reference"),
    ("internal", {"beneficiary": Beneficiary("000", "01234567890", BankAccount("748", "4321", "5", "123", "8"))}, "name"),
    ("internal", {"beneficiary": Beneficiary("José", "01234567890", BankAccount("748", "4321", "5", "1234567", "8"))}, "account_number"),
    ("ted", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("ted", {"transfer_code": "10"}, "transfer_code"),
    ("ted", {"ispb": "12345678"}, "clearing_house_code"),
    ("ted", {"beneficiary": Beneficiary("José", "01234567890", BankAccount("748", "4321", "5", "123", "8"))}, "transfer_method"),
])
def test_sicredi_current_account_rejects_unsupported_or_non_cancelable_input(remittance, kind, changes, field):
    """Catches current A/B silently discarding unsupported data or generating an invalid cancellation source."""
    payment = remittance.payments[0] if kind == "internal" else external(remittance.payments[0], "TED", "018", "00010")
    invalid = replace(payment, **changes)

    result = generate(replace(remittance, payments=(payment, invalid)), account_layout="current_089_045")

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_sicredi_current_account_rejects_mixed_forms_atomically(remittance):
    internal, = remittance.payments
    ted = external(internal, "TED", "018", "00010")

    result = generate(replace(remittance, payments=(internal, ted)), account_layout="current_089_045")

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("transfer_method", ted.reference)]


def test_sicredi_current_order_payment_writes_089_045_a_b_and_current_trailers(remittance, order_payment):
    result = generate(
        replace(remittance, payments=(order_payment,)), account_layout="current_089_045",
    )

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in (header, batch, a, b, subtotal, trailer)] == [240] * 6
    assert header[:17] == "74800000" + " " * 9
    assert header[17:52] == "212345678000195" + "0a42" + " " * 16
    assert header[163:171] == "08901600"
    assert batch[:17] == "74800011C2010045 "
    assert batch[17:52] == "212345678000195" + "0a42" + " " * 16
    assert batch[220:] == " " * 20
    assert a[:43] == "7480001300001A0000003410432150000000001238 "
    assert a[43:73] == "JOSE DA SILVA".ljust(30)
    assert a[73:93] == "OP-12345678901234567"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000001000000"
    assert a[134:154] == " " * 20
    assert a[154:177] == "0" * 23
    assert a[177:229] == " " * 52
    assert a[229:] == "0" + " " * 10
    assert b[:32] == "7480001300002B   100001234567890"
    assert b[32:] == (
        " " * 30 + "00000" + " " * 50 + "00000000  " + "0" * 83 + " " * 15 + "0" + " " * 14
    )
    assert subtotal == "74800015" + " " * 9 + "000004000000000001000000" + "0" * 18 + " " * 181
    assert trailer == "74899999" + " " * 9 + "000001000006" + "0" * 6 + " " * 205


def test_sicredi_current_order_payment_leaves_legacy_default_byte_identical(remittance):
    default = generate(remittance)
    explicit = generate(remittance, account_layout="legacy_082_042")

    assert default.errors == explicit.errors == ()
    assert default.content == explicit.content


@pytest.mark.parametrize("changes,field", [
    ({"transfer_method": None}, "transfer_method"),
    ({"transfer_method": "TED", "transfer_code": "00010"}, "transfer_method"),
    ({"clearing_house_code": "018"}, "clearing_house_code"),
    ({"transfer_code": "00010"}, "transfer_code"),
    ({"ispb": "12345678"}, "ispb"),
    ({"reference": " OP-1234567890123456"}, "reference"),
    ({"reference": "0" * 20}, "reference"),
    ({"reference": "X" * 21}, "reference"),
    ({"amount": Decimal("10000.01")}, "amount"),
    ({"beneficiary": IdentifiedParty("José", "01234567890")}, "beneficiary"),
])
def test_sicredi_current_order_payment_rejects_invalid_second_item_atomically(
    remittance, order_payment, changes, field,
):
    invalid = replace(order_payment, **{"reference": "op-invalid", **changes})
    result = generate(
        replace(remittance, payments=(order_payment, invalid)), account_layout="current_089_045",
    )

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


@pytest.mark.parametrize("account_changes,field", [
    ({"bank_code": "000"}, "bank_code"),
    ({"branch_number": "00000"}, "branch_number"),
    ({"account_number": "0"}, "account_number"),
])
def test_sicredi_current_order_payment_rejects_unidentified_destination_atomically(
    remittance, order_payment, account_changes, field,
):
    account = replace(order_payment.beneficiary.bank_account, **account_changes)
    invalid = replace(
        order_payment, reference="op-invalid", beneficiary=replace(order_payment.beneficiary, bank_account=account),
    )
    result = generate(
        replace(remittance, payments=(order_payment, invalid)), account_layout="current_089_045",
    )

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


@pytest.mark.parametrize("kind", ["ted", "doc", "pix", "concession"])
def test_sicredi_current_order_payment_rejects_other_modalities(remittance, order_payment, concession, kind):
    if kind == "ted":
        other = external(order_payment, "TED", "018", "00010")
    elif kind == "doc":
        other = external(order_payment, "DOC", "700", "07")
    elif kind == "pix":
        other = pix_transfer()
    else:
        other = concession

    result = generate(replace(remittance, payments=(order_payment, other)), account_layout="current_089_045")

    assert result.content is None
    assert result.errors[0].field == ("transfer_method" if kind in ("ted", "doc") else "payments")


def test_sicredi_current_order_payment_limit_and_unknown_layout(remittance, order_payment):
    allowed = generate(
        replace(remittance, payments=(order_payment,) * 10000), account_layout="current_089_045",
    )
    assert allowed.errors == ()
    assert allowed.content.split(b"\r\n")[-3][17:23] == b"020002"

    excess = generate(
        replace(remittance, payments=(order_payment,) * 10001), account_layout="current_089_045",
    )
    unknown = generate(replace(remittance, payments=(order_payment,)), account_layout="other")
    assert excess.content is None and excess.errors[0].field == "payments"
    assert unknown.content is None and unknown.errors[0].field == "account_layout"


def test_sicredi_current_order_payment_rejects_historical_taxes_and_legacy_op(remittance, order_payment):
    current = generate(
        replace(remittance, payments=(order_payment,)), account_layout="current_089_045", historical_taxes=True,
    )
    legacy = generate(replace(remittance, payments=(order_payment,)))

    assert current.content is None and current.errors[0].field == "historical_taxes"
    assert legacy.content is None and legacy.errors[0].field == "transfer_method"
