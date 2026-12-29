from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, localcontext

import pytest

import pagfor

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, CaixaPagForConfig, CaixaPagForGenerator,
    CaixaLinkedFundsPayment, CaixaOrderPayment, CaixaRetentionPayment, Cnab240Retention, Company, ConcessionPayment,
    DarfPayment, DarfSimplesPayment, DarjPayment, FGTSPayment, GpsPayment, IdentifiedParty, DpvatPayment, IpvaPayment,
    LicensingPayment, PaymentRemittance,
)


@pytest.fixture
def remittance():
    company = Company(
        "Serviços Ceará", "01234567000189",
        BankAccount("104", "123", "4", "000300000133", "5"), "001234010098",
    )
    beneficiary = Beneficiary("João", "01234567890", BankAccount("104", "12", "3", "000100000456", "7"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), "28", "000")
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,), True)


def generate(remittance, parameter="07", environment="T", *, tax_profile=None, darj_profile=None):
    config = CaixaPagForConfig(transmission_parameter=parameter, environment=environment)
    return CaixaPagForGenerator(config).generate(
        remittance, tax_profile=tax_profile, darj_profile=darj_profile,
    )


@pytest.fixture
def retention():
    return Cnab240Retention(
        income_tax=Decimal("1.23"),
        service_tax=Decimal("4.56"),
        financial_operations_tax=Decimal("7.89"),
        other_deductions=Decimal("10.11"),
        other_additions=Decimal("12.13"),
        substitute_account=BankAccount("237", "321", "Z", "654", "Y", "X"),
        social_security=Decimal("14.15"),
        payment_account="CRED-001",
    )


def test_caixa_retention_writes_a_b_c_and_physical_trailers(remittance, retention):
    """Cobre o C genérico do ACBr após A/B e fora do total financeiro."""
    payment, = remittance.payments

    result = generate(replace(remittance, payments=(CaixaRetentionPayment(payment, (retention,)),)))

    assert result.errors == ()
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "10400011C2001041 "
    assert [record[8:14] for record in (a, b, c)] == ["00001A", "00002B", "00003C"]
    assert c == (
        "1040001300003C" + " " * 3
        + "000000000000123"
        + "000000000000456"
        + "000000000000789"
        + "000000000001011"
        + "000000000001213"
        + "00321Z000000000654YX"
        + "000000000001415"
        + "CRED-001".ljust(20)
        + " " * 93
    )
    assert subtotal[17:41] == "000005000000000000012345"
    assert trailer[17:29] == "000001000007"


def test_caixa_retention_keeps_physical_sequences_across_multiple_c_and_next_payment(remittance, retention):
    """Catches a second C shifting the next A or inflating the financial total."""
    payment, = remittance.payments
    second_retention = replace(retention, income_tax=Decimal("2.00"), payment_account="CRED-002")
    next_payment = replace(payment, reference="29", amount=Decimal("1.00"))

    result = generate(replace(
        remittance,
        payments=(CaixaRetentionPayment(payment, (retention, second_retention)), next_payment),
    ))

    assert result.errors == ()
    _, _batch, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [detail[8:14] for detail in details] == ["00001A", "00002B", "00003C", "00004C", "00005A", "00006B"]
    assert subtotal[17:41] == "000008000000000000012445"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize(("route", "account_type", "form"), [
    (None, None, "01"), ("DOC", None, "03"), (None, "03", "05"), ("TED", None, "41"),
])
def test_caixa_retention_uses_each_account_form_supported_by_c20(remittance, retention, route, account_type, form):
    """Catches the retention wrapper blocking a C/20 account form supported by Caixa."""
    payment, = remittance.payments
    if route is not None:
        payment = external(payment, route)
    if account_type is not None:
        payment = replace(payment, beneficiary=replace(
            payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, account_type=account_type),
        ))

    result = generate(replace(remittance, payments=(CaixaRetentionPayment(payment, (retention,)),)))

    assert result.errors == ()
    _header, batch, _a, _b, c, *_trailer = result.content.decode("ascii").splitlines()
    assert batch[11:13] == form and c[13] == "C"


@pytest.mark.parametrize(("entry", "field", "reference"), [
    (lambda payment, retention: CaixaRetentionPayment(payment, ()), "retentions", "28"),
    (lambda _payment, retention: CaixaRetentionPayment(None, (retention,)), "payment", None),
    (lambda payment, _retention: CaixaRetentionPayment(payment, (object(),)), "retentions", "28"),
    (lambda payment, retention: CaixaRetentionPayment(
        payment, (replace(retention, income_tax=Decimal("0.001")),),
    ), "retention.income_tax", "28"),
])
def test_caixa_retention_rejects_invalid_wrapper_and_retention_atomically(remittance, retention, entry, field, reference):
    """Catches malformed C data yielding a partial Caixa A/B file."""
    payment, = remittance.payments

    result = generate(replace(remittance, payments=(entry(payment, retention),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "02"}, "account_type"),
    ({"payment_account_number": "123456789"}, "payment_account_number"),
])
def test_caixa_retention_rejects_account_profiles_outside_c20(changes, field, remittance, retention):
    """Catches unsupported account profiles being silently serialized with segment C."""
    payment, = remittance.payments
    invalid = replace(payment, beneficiary=replace(
        payment.beneficiary, bank_account=replace(payment.beneficiary.bank_account, **changes),
    ))

    result = generate(replace(remittance, payments=(CaixaRetentionPayment(invalid, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "28")]


def test_caixa_retention_preflights_its_physical_detail_limit(remittance, retention, monkeypatch):
    """Catches A/B/C counting as only two details before the file is emitted."""
    import pagfor.caixa as caixa

    payment, = remittance.payments
    monkeypatch.setattr(caixa, "_MAX_ACCOUNT_DETAIL_RECORDS", 2)

    result = generate(replace(remittance, payments=(CaixaRetentionPayment(payment, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "28")]


def test_caixa_retention_is_refused_by_account_cancellation(remittance, retention):
    """Catches C omission when an account-payment cancellation is requested."""
    payment, = remittance.payments

    result = cancel_account(replace(remittance, payments=(CaixaRetentionPayment(payment, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "28")]


def vehicle_tax(kind):
    if kind == "ipva":
        return IpvaPayment(
            "123456", "12345678000195", "Comércio Sul", "2026", "123456789", "CE", "12345", "ABC1234", "3",
            "012345678901", Decimal("102.50"), date(2026, 12, 15), "28", "",
        )
    if kind == "dpvat":
        return DpvatPayment(
            "654321", "52998224725", "Comércio Sul", "2026", "987654321", "SP", "54321", "XYZ9876", "001234567890",
            Decimal("59.75"), date(2026, 12, 15), "28", "",
        )
    return LicensingPayment(
        "123456", "12345678000195", "Comércio Sul", "2026", "123456789", "CE", "12345", "ABC1234", "2",
        "012345678901", Decimal("60.25"), date(2026, 12, 15), "28", "",
    )


def darj(payer_reference="", our_number=""):
    return DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15),
        payer_reference, our_number,
    )


def test_caixa_acbr_darj_profile_writes_n8(remittance):
    result = generate(
        replace(remittance, payments=(darj("DARJ-100", "NOSSO-100"),)), darj_profile="acbr_compatibility",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "080"
    assert batch[:17] == "10400011C2221041 "
    assert detail[:57] == "1040001300001N000" + "DARJ-100".ljust(20) + "NOSSO-100".ljust(20)
    assert detail[57:87] == "JOSE".ljust(30)
    assert detail[87:110] == "15122026" + "000000000001234"
    assert detail[110:240] == (
        "0059  02" + "01234567890".zfill(14) + "12345678" + "0000000000ABC123"
        + "00000000000107500000000000002200000000000010300000000000003420122026000003" + " " * 10
    )
    assert subtotal[17:41] == "000003000000000000001234"
    assert trailer[17:29] == "000001000005"


def test_caixa_acbr_darj_profile_sequences_guides_and_totals(remittance):
    first = darj()
    second = replace(
        first, taxpayer_tax_id="12345678000195", principal_amount=Decimal("1.00"), monetary_update_amount=Decimal("0"),
        mora_amount=Decimal("0"), penalty_amount=Decimal("0"), payer_reference="DARJ-200",
    )

    result = generate(
        replace(remittance, payments=(first, second)), darj_profile="acbr_compatibility",
    )

    assert result.errors == ()
    _header, _batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and (n1[8:17], n2[8:17]) == ("00001N000", "00002N000")
    assert n1[17:57] == " " * 40 and n2[17:57] == "DARJ-200".ljust(20) + " " * 20
    assert n2[116:132] == "01" + "12345678000195"
    assert subtotal[17:41] == "000004000000000000001334"
    assert trailer[17:29] == "000001000006"


def test_caixa_acbr_darj_profile_is_explicit_and_cannot_mix_with_vehicle_profile(remittance):
    payment = darj()
    missing = generate(replace(remittance, payments=(payment,)))
    invalid = generate(replace(remittance, payments=(payment,)), darj_profile="manual")
    mixed_profiles = generate(
        replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility", darj_profile="acbr_compatibility",
    )

    assert missing.content is None and missing.errors[0].field == "payments"
    assert invalid.content is None and invalid.errors[0].field == "darj_profile"
    assert mixed_profiles.content is None and mixed_profiles.errors[0].field == "tax_profile"


def test_caixa_acbr_darj_profile_rejects_mixed_late_invalid_and_large_batches(remittance):
    valid = darj()
    other = DarfPayment(
        "561", "01234567890", "José", date(2026, 11, 30), "23", Decimal("10"), Decimal("0"), Decimal("0"),
        date(2026, 12, 18), date(2026, 12, 15), "DARF-200", "",
    )
    invalid = replace(valid, payer_reference="DARJ-200", origin_document="X" * 17)
    mixed = generate(
        replace(remittance, payments=(valid, other)), darj_profile="acbr_compatibility",
    )
    atomic = generate(
        replace(remittance, payments=(valid, invalid)), darj_profile="acbr_compatibility",
    )
    too_many = generate(
        replace(remittance, payments=(valid,) * 100000), darj_profile="acbr_compatibility",
    )

    assert mixed.content is None and [(error.field, error.reference) for error in mixed.errors] == [("payments", "DARF-200")]
    assert atomic.content is None and [(error.field, error.reference) for error in atomic.errors] == [("origin_document", "DARJ-200")]
    assert too_many.content is None and [(error.field, error.reference) for error in too_many.errors] == [("payments", None)]


def test_caixa_acbr_darj_is_not_accepted_by_tax_cancellation(remittance):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    result = generator.generate_tax_cancellation(
        replace(remittance, payments=(darj("DARJ-100"),)), original_agreement_code="001234010098", last_file_sequence=6,
    )

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


@pytest.mark.parametrize(("kind", "form", "total", "complement"), [
    (
        "ipva", "25", 10250,
        "1234560112345678000195252026123456789CE12345ABC12343012345678901" + " " * 56,
    ),
    (
        "dpvat", "27", 5975,
        "65432102" + "52998224725".zfill(14) + "272026987654321SP54321XYZ98765001234567890" + " " * 56,
    ),
    (
        "licensing", "26", 6025,
        "1234560112345678000195262026123456789CE12345ABC123452012345678901" + " " * 55,
    ),
])
def test_caixa_acbr_vehicle_tax_profile_writes_240_byte_n567_records(remittance, kind, form, total, complement):
    """Catches a missing opt-in N5/N6/N7 route or a shifted structural ACBr record."""
    payment = vehicle_tax(kind)

    result = generate(
        replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "080"
    assert batch[:17] == f"10400011C22{form}041 "
    assert detail[:17] == "1040001300001N000"
    assert detail[17:57] == "28".ljust(20) + " " * 20
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:230] == complement and detail[230:] == " " * 10
    assert subtotal[17:41] == f"000003{total:018d}"
    assert trailer[17:29] == "000001000005"


def test_caixa_acbr_vehicle_tax_profile_is_explicit_and_only_accepts_vehicle_guides(remittance):
    """Catches a vehicle guide leaking into Caixa's documented N1/N2 path."""
    vehicle = vehicle_tax("ipva")
    missing = generate(replace(remittance, payments=(vehicle,)))
    invalid = generate(replace(remittance, payments=(vehicle,)), tax_profile="manual")
    regular = generate(remittance, tax_profile="acbr_compatibility")

    assert missing.content is None and missing.errors[0].field == "payments"
    assert invalid.content is None and invalid.errors[0].field == "tax_profile"
    assert regular.content is None
    assert [(error.field, error.reference) for error in regular.errors] == [("payments", "28")]


def test_caixa_acbr_vehicle_tax_profile_sequences_homogeneous_guides_and_totals_them(remittance):
    """Catches a second N5 without its own sequence or with a trailer that omits its value."""
    first = vehicle_tax("ipva")
    second = replace(first, payer_reference="29", amount=Decimal("1.01"))

    result = generate(
        replace(remittance, payments=(first, second)), tax_profile="acbr_compatibility",
    )

    assert result.errors == ()
    _header, _batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [row[8:17] for row in (n1, n2)] == ["00001N000", "00002N000"]
    assert n2[17:37] == "29".ljust(20) and n2[95:110] == "000000000000101"
    assert subtotal[17:41] == "000004000000000000010351"
    assert trailer[17:29] == "000001000006"


def test_caixa_acbr_vehicle_tax_profile_is_atomic_for_a_late_invalid_guide(remittance):
    """Catches a malformed second guide producing a partial N5 batch."""
    first = vehicle_tax("ipva")
    invalid = replace(first, payer_reference="29", payment_option="0")

    result = generate(
        replace(remittance, payments=(first, invalid)), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payment_option", "29")]


@pytest.mark.parametrize(("second", "field"), [
    (lambda: replace(vehicle_tax("dpvat"), payer_reference="29"), "payments"),
    (lambda: replace(vehicle_tax("ipva"), payer_reference="29", our_number="BANCO-29"), "our_number"),
    (lambda: replace(vehicle_tax("ipva"), payer_reference="30"), "payer_reference"),
])
def test_caixa_acbr_vehicle_tax_profile_preserves_caixa_batch_constraints(remittance, second, field):
    """Catches a mixed form, Nosso Número, or nonconsecutive Seu Número accepted by the opt-in path."""
    first = vehicle_tax("ipva")
    result = generate(
        replace(remittance, payments=(first, second())), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "29" if field != "payer_reference" else "30")]


def test_caixa_acbr_vehicle_tax_profile_rejects_a_nonvehicle_guide_with_its_reference(remittance):
    """Catches an account payment mixed after N5 losing its scheduling reference in diagnostics."""
    vehicle = vehicle_tax("ipva")
    account, = remittance.payments
    account = replace(account, reference="29")

    result = generate(
        replace(remittance, payments=(vehicle, account)), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "29")]


@pytest.mark.parametrize("reference", ["0", "abc", "1" * 21])
def test_caixa_acbr_vehicle_tax_profile_rejects_invalid_scheduling_references(remittance, reference):
    """Catches N5 accepting a zero, textual, or oversized Seu Número."""
    payment = replace(vehicle_tax("ipva"), payer_reference=reference)

    result = generate(
        replace(remittance, payments=(payment,)), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payer_reference", reference)]


def test_caixa_acbr_vehicle_tax_profile_accepts_50000_single_detail_guides(remittance):
    """Catches N5 incorrectly inheriting the 49,999-guide limit used by A/B or O/W1 batches."""
    payment = vehicle_tax("ipva")
    payments = tuple(replace(payment, payer_reference=str(number)) for number in range(1, 50001))

    result = generate(
        replace(remittance, payments=payments), tax_profile="acbr_compatibility",
    )

    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert len(records) == 50004
    assert records[1][9:16] == "2225041"
    assert records[2][8:17] == "00001N000" and records[-3][8:17] == "50000N000"
    assert records[-2][17:41] == "050002000000000512500000"
    assert records[-1][17:29] == "000001050004"


def test_caixa_acbr_vehicle_tax_profile_preflights_its_99999_guide_limit(remittance):
    """Catches vehicle N batches inheriting the 49,999 two-detail payment limit."""
    payment = vehicle_tax("ipva")

    result = generate(
        replace(remittance, payments=(payment,) * 100000), tax_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]


def test_caixa_vehicle_tax_is_not_accepted_by_the_documented_tax_cancellation(remittance):
    """Catches an N5/N6/N7 opt-in silently becoming a cancellation contract."""
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))

    result = generator.generate_tax_cancellation(
        replace(remittance, payments=(vehicle_tax("ipva"),)),
        original_agreement_code="001234010098", last_file_sequence=6,
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "28")]


def cancel_account(remittance, *, agreement="001234010098", last_sequence=6):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    return generator.generate_account_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def external(payment, method):
    account = replace(payment.beneficiary.bank_account, bank_code="001")
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        transfer_method=method, clearing_house_code="018" if method == "TED" else "700",
        transfer_code=None if method == "TED" else "07",
    )


@pytest.fixture
def order_payment(remittance):
    payment, = remittance.payments
    return CaixaOrderPayment(
        replace(payment, transfer_method="OP", clearing_house_code="700"), "CODIGO-FAV-0001", "0",
    )


@pytest.fixture
def judicial_deposit():
    return pagfor.CaixaJudicialDepositPayment(
        beneficiary=IdentifiedParty("Juizo Federal", "01234567890"),
        address=pagfor.PostalAddress(
            street="Rua do Foro", number="123", complement="Sala 5", neighborhood="Asa Sul",
            city="Brasilia", postal_code="70000000", state="DF",
        ),
        payment_date=date(2026, 12, 15),
        amount=Decimal("123.45"),
        reference="28",
        judicial_identifier="031234567890123456",
    )


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="1049" + "1" * 40, beneficiary_name="Água", due_date=date(2026, 12, 16),
        title_amount=Decimal("123.00"), discount=Decimal("1.00"), addition=Decimal("0.25"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("122.25"),
        payer_reference="28", our_number="", payer=IdentifiedParty("Serviços Ceará", "01234567000189"),
        beneficiary=IdentifiedParty("José", "01234567890"),
    )


@pytest.mark.parametrize("bank,form", [("104", "30"), ("341", "31")])
def test_boleto_caixa_layout(remittance, boleto, bank, form):
    first = replace(boleto, barcode=bank + boleto.barcode[3:])
    second = replace(first, payer_reference="29", our_number="xY-2",
                     sacador_avalista=IdentifiedParty("João", "01234567890"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    header, batch, j, j52, j2, j52b, subtotal, trailer = records
    assert end == "" and all(len(record) == 240 for record in records)
    assert header[40] == "T" and header[163:166] == "080" and header[171:174] == "   "
    assert batch[:17] == "10400011C20" + form + "041 "
    assert j[:61] == "1040001300001J000" + first.barcode
    assert j[61:99] == "AGUA".ljust(30) + "16122026"
    assert j[99:152] == "00000000001230000000000000010000000000000002515122026"
    assert j[152:182] == "000000000012225" + "0" * 15
    assert j[182:] == "000028" + " " * 34 + "09" + " " * 16
    assert j2[8:14] == "00003J"
    assert j2[182:222] == "000029" + " " * 14 + "xY-2".ljust(20)
    assert j52[:19] == "1040001300002J   52"
    assert j52[19:131] == ("2001234567000189" + "SERVICOS CEARA".ljust(40)
                            + "1000001234567890" + "JOSE".ljust(40))
    assert j52[131:] == "0" * 16 + " " * 93
    assert j52b[:19] == "1040001300004J   52"
    assert j52b[131:] == "1000001234567890" + "JOAO".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000024450"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "3419" + "1" * 40}, "barcode"),
    ({"barcode": "123"}, "barcode"),
    ({"barcode": "1042" + "1" * 40}, "barcode"),
    ({"payer_reference": "1000000"}, "payer_reference"),
    ({"payer_reference": "x"}, "payer_reference"),
    ({"our_number": "1234567890"}, "our_number"),
    ({"pix_key": "chave"}, "pix_key"),
    ({"pix_txid": "txid"}, "pix_txid"),
    ({"sacador_avalista": IdentifiedParty("Empresa", "123")}, "sacador_avalista.tax_id"),
    ({"payment_amount": Decimal("0.001")}, "payment_amount"),
])
def test_invalid_second_boleto_is_atomic(remittance, boleto, changes, field):
    invalid = replace(boleto, **{"payer_reference": "29", **changes})
    result = generate(replace(remittance, payments=(boleto, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.payer_reference)


@pytest.mark.parametrize("bank", ["104", "341"])
@pytest.mark.parametrize("key", ["chave", "empresa@example.com", "pix.example.com/cob/ABC"])
def test_caixa_conventional_boleto_preserves_diagnostic_for_unsupported_pix_key(remittance, boleto, bank, key):
    invalid = replace(boleto, barcode=bank + boleto.barcode[3:], pix_key=key)
    result = generate(replace(remittance, payments=(invalid,)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "pix_key", "28")
    assert error.message == "O J52 convencional não aceita dados PIX."


@pytest.mark.parametrize("first_boleto", [True, False])
def test_mixed_account_and_boleto_is_atomic(remittance, boleto, first_boleto):
    account, = remittance.payments
    payments = (boleto, account) if first_boleto else (account, boleto)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", "28")


@pytest.mark.parametrize("references", [
    ("000000",), ("28", "000028"), ("28", "30"), ("28", "27"), ("999999", "000000"),
])
def test_boleto_requires_positive_consecutive_scheduling_numbers(remittance, boleto, references):
    payments = tuple(replace(boleto, payer_reference=reference) for reference in references)
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payer_reference", references[-1])


@pytest.fixture
def qr_boleto(boleto):
    return replace(boleto, barcode="", pix_key="Pix.Example.com/api/cobv/Ab9",
                   payer=IdentifiedParty("servicos ceará", "01234567000189"))


@pytest.mark.parametrize("barcode,txid", [
    ("", "Tx-ABC123"), (" " * 44, None), ("0" * 44, "A" * 30),
])
def test_caixa_dynamic_qr_layout(remittance, qr_boleto, barcode, txid):
    payment = replace(qr_boleto, barcode=barcode, pix_txid=txid)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(record) for record in records] == [240] * 6
    header, batch, j, j52, subtotal, trailer = records
    assert header[163:166] == "080"
    assert header[170:175] == "0PIX "
    assert batch[:17] == "10400011C2047041 "
    assert j[:61] == "1040001300001J000" + "0" * 44
    assert j[61:99] == "AGUA".ljust(30) + "16122026"
    assert j[99:152] == "00000000001230000000000000010000000000000002515122026"
    assert j[152:182] == "000000000012225" + "0" * 15
    assert j[182:] == "000028" + " " * 34 + "09" + " " * 16
    assert j52[:19] == "1040001300002J   52"
    assert j52[19:131] == ("2001234567000189" + "SERVICOS CEARA".ljust(40)
                           + "1000001234567890" + "JOSE".ljust(40))
    assert j52[131:210] == "Pix.Example.com/api/cobv/Ab9".ljust(79)
    assert j52[210:] == (txid or "").ljust(30)
    assert subtotal[17:41] == "000004000000000000012225"
    assert trailer[17:29] == "000001000006"


def test_caixa_dynamic_qr_cnpj_alphanumeric_inclusion_and_cancellation(remittance, qr_boleto):
    document = "12ABC34501DE35"
    company = replace(remittance.company, tax_id=document)
    payer = replace(qr_boleto.payer, tax_id=document)
    beneficiary = replace(qr_boleto.beneficiary, tax_id="12DEF34501AB35")
    remittance = replace(remittance, company=company, payments=(replace(qr_boleto, payer=payer, beneficiary=beneficiary),))

    inclusion = generate(remittance)
    cancellation = cancel_boleto(remittance)

    assert inclusion.errors == cancellation.errors == ()
    header, batch, j, j52, *_ = inclusion.content.decode("ascii").splitlines()
    cancel_j, cancel_j52 = cancellation.content.decode("ascii").splitlines()[2:4]
    assert header[17:32] == batch[17:32] == "2" + document
    assert j52[19:35] == "20" + document
    assert j52[75:91] == "2012DEF34501AB35"
    assert cancel_j[14:17] == "999" and cancel_j[17:] == j[17:]
    assert cancel_j52 == j52


@pytest.mark.parametrize("document", ["01234567890", "12ABC34501DE3A"])
def test_caixa_dynamic_qr_still_requires_valid_cnpj_format_for_company(remittance, qr_boleto, document):
    company = replace(remittance.company, tax_id=document)
    payer = replace(qr_boleto.payer, tax_id=document)
    result = generate(replace(remittance, company=company, payments=(replace(qr_boleto, payer=payer),)))
    assert result.content is None
    assert result.errors[0].field == "tax_id"


def test_caixa_dynamic_qr_leaves_txid_blank_for_br_code_placeholder(remittance, qr_boleto):
    payment = replace(qr_boleto, pix_txid="***")
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    j52 = result.content.decode("ascii").split("\r\n")[3]
    assert j52[210:] == " " * 30


def test_caixa_dynamic_qr_accepts_at_sign_in_the_cobv_token(remittance, qr_boleto):
    location = "pix.example.com/cobv/beneficiario@psp"
    result = generate(replace(remittance, payments=(replace(qr_boleto, pix_key=location),)))
    assert result.errors == ()
    j52 = result.content.decode("ascii").split("\r\n")[3]
    assert j52[131:210] == location.ljust(79)


def test_caixa_dynamic_qr_sequences_physical_records_and_sums_each_payment_once(remittance, qr_boleto):
    location = "pix.example.com/cobv/" + "Z" * 56
    assert len(location) == 77
    second = replace(qr_boleto, payer_reference="29", pix_key=location, payment_amount=Decimal("1.01"))
    result = generate(replace(remittance, payments=(qr_boleto, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(record) for record in records] == [240] * 8
    _, _, j1, j52_1, j2, j52_2, subtotal, trailer = records
    assert [record[8:19] for record in (j1, j52_1, j2, j52_2)] == [
        "00001J00000", "00002J   52", "00003J00000", "00004J   52",
    ]
    assert j2[152:167] == "000000000000101"
    assert j2[182:188] == "000029"
    assert j52_2[131:] == location + " " * 32
    assert subtotal[17:41] == "000006000000000000012326"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "pix.example.com/cobv/" + "Z" * 57}, "pix_key"),
    ({"pix_key": "empresa@example.com"}, "pix_key"),
    ({"pix_key": "https://pix.example.com/cobv/ABC"}, "pix_key"),
    ({"pix_key": "pix.example.com/cob/ABC"}, "pix_key"),
    ({"pix_key": "pix.example.com/cobv/cob/ABC"}, "pix_key"),
    ({"pix_key": "pix.example.com/cobv/"}, "pix_key"),
    pytest.param({"pix_key": "pix.example.com/cobv/."}, "pix_key", id="dot-token"),
    pytest.param({"pix_key": "pix.example.com/cobv/.."}, "pix_key", id="dot-dot-token"),
    ({"pix_txid": "A" * 31}, "pix_txid"),
    ({"due_date": None}, "due_date"),
    ({"payment_date": None}, "payment_date"),
    ({"title_amount": None}, "title_amount"),
    ({"title_amount": Decimal("0.00")}, "title_amount"),
    ({"payment_amount": None}, "payment_amount"),
    ({"payment_amount": Decimal("0.00")}, "payment_amount"),
    ({"barcode": "1049" + "1" * 40}, "barcode"),
    ({"barcode": " "}, "barcode"),
    ({"barcode": "0" * 43}, "barcode"),
    ({"our_number": "123"}, "our_number"),
    ({"payer": IdentifiedParty("Serviços Ceará", "12345678000195")}, "payer.tax_id"),
    ({"payer": IdentifiedParty("Outra empresa", "01234567000189")}, "payer.name"),
    ({"sacador_avalista": IdentifiedParty("João", "01234567890")}, "sacador_avalista"),
])
def test_caixa_dynamic_qr_rejects_invalid_second_payment_atomically(remittance, qr_boleto, changes, field):
    invalid = replace(qr_boleto, payer_reference="29", **changes)
    result = generate(replace(remittance, payments=(qr_boleto, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "29")


def test_caixa_dynamic_qr_requires_a_cnpj_for_the_company(remittance, qr_boleto):
    company = replace(remittance.company, tax_id="01234567890")
    payment = replace(qr_boleto, payer=IdentifiedParty(company.name, company.tax_id))
    result = generate(replace(remittance, company=company, payments=(payment,)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "tax_id", "28")


@pytest.mark.parametrize("other_type,field", [
    ("caixa_boleto", "barcode"), ("external_boleto", "barcode"),
    ("account", "payments"), ("concession", "payments"), ("gps", "payments"), ("darf", "payments"),
])
@pytest.mark.parametrize("qr_first", [True, False])
def test_caixa_dynamic_qr_requires_an_exclusive_batch(remittance, qr_boleto, boleto, concession, gps, darf,
                                                     other_type, field, qr_first):
    other = {
        "caixa_boleto": boleto, "external_boleto": replace(boleto, barcode="341" + boleto.barcode[3:]),
        "account": remittance.payments[0], "concession": concession, "gps": gps, "darf": darf,
    }[other_type]
    other_reference = "reference" if other_type == "account" else "payer_reference"
    other = replace(other, **{other_reference: "29" if qr_first else "28"})
    payments = (qr_boleto, other) if qr_first else (other, replace(qr_boleto, payer_reference="29"))
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "29")


def test_internal_credit_generates_caixa_headers_details_and_totals(remittance):
    first = remittance.payments[0]
    second = replace(first, reference="29", amount=Decimal("1.01"),
                     beneficiary=replace(first.beneficiary, tax_id="12345678000195"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, a1, b1, a2, b2, subtotal, trailer))
    assert header[:17] == "10400000" + " " * 9
    assert batch[:17] == "10400011C2001041 "
    for line in (header, batch):
        assert line[17:38] == "201234567000189001234"
        assert line[52:72] == "0012340003000001335 "
        assert line[72:102] == "SERVICOS CEARA".ljust(30)
    assert header[38:52] == "07T    0000   "
    assert header[102:142] == "CAIXA".ljust(40)
    assert header[142:171] == "11012202609030200000708001600"
    assert header[171:] == " " * 54 + "000" + " " * 12
    assert batch[38:52] == "01009807      "
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a1[:43] == "1040001300001A0000001040001230001000004567 "
    assert a1[43:73] == "JOAO".ljust(30)
    assert a1[73:93] == "000028" + " " * 13 + "1"
    assert a1[93:134] == "15122026BRL" + "0" * 15 + "000000000012345"
    assert a1[134:146] == " " * 12
    assert a1[146:177] == "01N11500" + "0" * 23
    assert a1[177:] == " " * 40 + "00" + " " * 10 + "0" + " " * 10
    assert a2[:14] == "1040001300003A"
    assert a2[73:79] == "000029"
    assert b1[:32] == "1040001300002B   100001234567890"
    assert b2[:32] == "1040001300004B   212345678000195"
    assert b1[32:] == " " * 30 + "00000" + " " * 50 + "0" * 8 + "  15122026" + "0" * 75 + " " * 30
    assert subtotal == "10400015" + " " * 9 + "000006000000000000012446" + "0" * 24 + " " * 175
    assert trailer == "10499999" + " " * 9 + "000001000008000000" + " " * 205


def test_caixa_savings_credit_uses_form_05_and_account_type_2(remittance):
    """Catches a savings account emitted as form 01 or A.18 current account."""
    original, = remittance.payments
    first = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    second = replace(first, reference="29", amount=Decimal("1.01"), beneficiary=replace(
        first.beneficiary, tax_id="12345678000195",
    ))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, a1, b1, a2, b2, subtotal, trailer))
    assert batch[:17] == "10400011C2005041 "
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert a1[73:93] == "000028" + " " * 13 + "2" and a2[92] == "2"
    assert subtotal[17:41] == "000006000000000000012446"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("route", ["external", "ted", "doc"])
def test_caixa_savings_credit_rejects_external_and_transfer_routes(remittance, route):
    """Catches savings leaking into an external, TED or DOC Caixa layout."""
    original, = remittance.payments
    if route == "external":
        routed = replace(original, beneficiary=replace(
            original.beneficiary, bank_account=replace(original.beneficiary.bank_account, bank_code="001"),
        ))
    else:
        routed = external(original, route.upper())
    savings = replace(routed, beneficiary=replace(
        routed.beneficiary, bank_account=replace(routed.beneficiary.bank_account, account_type="03"),
    ))

    result = generate(replace(remittance, payments=(savings,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("account_type", original.reference)]


def test_caixa_savings_credit_rejects_mixed_forms(remittance):
    """Corrente e poupança continuam exigindo lotes próprios."""
    current, = remittance.payments
    savings = replace(current, reference="29", beneficiary=replace(
        current.beneficiary, bank_account=replace(current.beneficiary.bank_account, account_type="03"),
    ))

    mixed = generate(replace(remittance, payments=(current, savings)))
    assert mixed.content is None
    assert [(error.field, error.reference) for error in mixed.errors] == [("transfer_method", savings.reference)]


def test_caixa_savings_cancellation_preserves_account_and_reference(remittance):
    """A exclusão conserva os dados da inclusão e zera somente o total do lote."""
    original, = remittance.payments
    savings = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    lot = replace(remittance, payments=(savings,))
    included = generate(lot)
    cancelled = cancel_account(lot)
    assert not included.errors and not cancelled.errors
    before, after = included.content.splitlines(), cancelled.content.splitlines()
    assert after[1][7:16] == b"1C2005041"
    assert after[2][14:17] == b"900" and after[2][92:93] == b"2"
    assert after[2] == before[2][:14] + b"900" + before[2][17:]
    assert after[3] == before[3]
    assert after[-2][17:41] == b"000004" + b"0" * 18


@pytest.mark.parametrize("account_type", [None, "01"])
def test_caixa_current_account_bytes_are_unchanged_by_savings_support(remittance, account_type):
    """Catches form 05 selection affecting default or explicit current accounts."""
    original, = remittance.payments
    explicit = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type=account_type),
    ))

    baseline = generate(remittance)
    result = generate(replace(remittance, payments=(explicit,)))

    assert baseline.errors == result.errors == ()
    assert result.content == baseline.content


def test_caixa_order_payment_writes_form_10_a_b_and_beneficiary_document(remittance, order_payment):
    second_inner = replace(order_payment.payment, reference="29", amount=Decimal("1.01"))
    second = CaixaOrderPayment(second_inner, "CODIGO-FAV-0002", "2")

    result = generate(replace(remittance, payments=(order_payment, second)))

    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, a1, b1, a2, b2, subtotal, trailer))
    assert header[163:166] == "080"
    assert batch[:17] == "10400011C2010041 "
    assert a1[:43] == "1040001300001A0007001040001230001000004567 "
    assert a1[73:93] == "000028" + " " * 13 + "0"
    assert a1[217:229] == " " * 12
    assert b1[:32] == "1040001300002B   100001234567890"
    assert b1[127:135] == "15122026"
    assert b1[210:225] == "CODIGO-FAV-0001"
    assert b1[225:] == " " * 15
    assert a2[:14] == "1040001300003A" and a2[73:93] == "000029" + " " * 13 + "2"
    assert b2[:14] == "1040001300004B" and b2[210:225] == "CODIGO-FAV-0002"
    assert subtotal[17:41] == "000006000000000000012446"
    assert trailer[17:29] == "000001000008"


def test_caixa_order_payment_leaves_legacy_account_form_and_b23_unchanged(remittance):
    result = generate(remittance)

    assert result.errors == ()
    _, batch, _a, b, *_ = result.content.decode("ascii").split("\r\n")
    assert batch[:17] == "10400011C2001041 "
    assert b[210:] == " " * 30


@pytest.mark.parametrize("change,field", [
    ("method", "transfer_method"),
    ("chamber", "clearing_house_code"),
    ("transfer_code", "transfer_code"),
    ("ispb", "ispb"),
    ("beneficiary_document", "beneficiary_document"),
    ("beneficiary_document_leading_space", "beneficiary_document"),
    ("beneficiary_document_non_ascii", "beneficiary_document"),
    ("beneficiary_document_too_long", "beneficiary_document"),
    ("account_type", "destination_account_type"),
    ("beneficiary_savings", "account_type"),
    ("beneficiary_missing_account", "bank_account"),
    ("reference", "reference"),
])
def test_caixa_order_payment_rejects_invalid_second_item_atomically(remittance, order_payment, change, field):
    payment = order_payment.payment
    kwargs = {"beneficiary_document": "FAV-43", "destination_account_type": "0"}
    if change == "method":
        payment = replace(payment, transfer_method="TED", clearing_house_code="018")
    elif change == "chamber":
        payment = replace(payment, clearing_house_code="000")
    elif change == "transfer_code":
        payment = replace(payment, transfer_code="07")
    elif change == "ispb":
        payment = replace(payment, ispb="12345678")
    elif change == "beneficiary_document":
        kwargs["beneficiary_document"] = " "
    elif change == "beneficiary_document_leading_space":
        kwargs["beneficiary_document"] = " FAV-43"
    elif change == "beneficiary_document_non_ascii":
        kwargs["beneficiary_document"] = "FAVORECIDÓ"
    elif change == "beneficiary_document_too_long":
        kwargs["beneficiary_document"] = "FAVORECIDO-00001"
    elif change == "account_type":
        kwargs["destination_account_type"] = "3"
    elif change == "beneficiary_savings":
        payment = replace(payment, beneficiary=replace(
            payment.beneficiary,
            bank_account=replace(payment.beneficiary.bank_account, account_type="03"),
        ))
    elif change == "beneficiary_missing_account":
        payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=None))
    else:
        payment = replace(payment, reference="000000")
    invalid = CaixaOrderPayment(replace(payment, reference="29") if change != "reference" else payment, **kwargs)

    result = generate(replace(remittance, payments=(order_payment, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.payment.reference)


def test_caixa_order_payment_requires_an_exclusive_inclusion_batch_and_rejects_cancellation(remittance, order_payment):
    account, = remittance.payments
    mixed = generate(replace(remittance, payments=(order_payment, replace(account, reference="29"))))
    cancelled = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_account_cancellation(
        replace(remittance, payments=(order_payment,)), original_agreement_code="001234010098", last_file_sequence=6,
    )

    assert mixed.content is None and mixed.errors[0].field == "payments"
    assert cancelled.content is None and cancelled.errors[0].field == "payments"


def test_caixa_order_cancellation_preserves_original_payment(remittance, order_payment):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    original = replace(remittance, payments=(order_payment,))
    inclusion = generator.generate(original)
    cancellation = generator.generate_order_cancellation(
        original, original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert inclusion.errors == cancellation.errors == ()
    sent = inclusion.content.decode("ascii").splitlines()
    cancelled = cancellation.content.decode("ascii").splitlines()
    assert cancelled[1][7:16] == "1C2010041"
    assert cancelled[2] == sent[2][:14] + "900" + sent[2][17:]
    assert cancelled[3] == sent[3]
    assert cancelled[-2][23:41] == "0" * 18
    assert cancelled[-1][17:29] == "000001000006"


def test_caixa_order_cancellation_rejects_duplicate_and_wrong_sequence(remittance, order_payment):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    other = replace(order_payment, payment=replace(order_payment.payment, payment_date=date(2026, 12, 16)))
    duplicated = replace(remittance, payments=(order_payment, other))
    result = generator.generate_order_cancellation(
        duplicated, original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None and result.errors[0].field == "reference"
    wrong_nsa = generator.generate_order_cancellation(
        replace(remittance, payments=(order_payment,)),
        original_agreement_code="001234010098", last_file_sequence=5,
    )
    assert wrong_nsa.content is None and wrong_nsa.errors[0].field == "sequence"


@pytest.mark.parametrize("cancellation_method", [
    "generate_account_cancellation",
    "generate_boleto_cancellation",
    "generate_concession_cancellation",
    "generate_tax_cancellation",
])
def test_caixa_order_payment_is_rejected_by_every_cancellation(remittance, order_payment, cancellation_method):
    generator = CaixaPagForGenerator(CaixaPagForConfig("07", "T"))
    result = getattr(generator, cancellation_method)(
        replace(remittance, payments=(order_payment,)), original_agreement_code="001234010098", last_file_sequence=6,
    )

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


def test_caixa_order_payment_rejects_a_non_account_wrapper_without_partial_content(remittance, boleto):
    invalid = CaixaOrderPayment(boleto, "CODIGO-FAV-0001", "0")

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payment", None)


def test_caixa_order_payment_still_rejects_unwrapped_op(remittance, order_payment):
    result = generate(replace(remittance, payments=(order_payment.payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "transfer_method", "28")


@pytest.mark.parametrize("method,form,chamber,purpose", [("TED", "41", "018", "00"), ("DOC", "03", "700", "07")])
def test_external_transfer_in_production(remittance, method, form, chamber, purpose):
    payment = external(remittance.payments[0], method)
    result = generate(replace(remittance, payments=(payment,), test_mode=False), environment="P")
    assert result.errors == ()
    header, batch, a, *_ = result.content.decode("ascii").splitlines()
    assert header[40] == "P"
    assert batch[11:16] == form + "041"
    assert a[17:23] == chamber + "001"
    assert a[217:229] == purpose + " " * 10


@pytest.mark.parametrize("method,form", [(None, "01"), ("TED", "41"), ("DOC", "03")])
def test_cancel_account_preserves_sparse_original_selection_and_clears_financial_total(remittance, method, form):
    original = remittance.payments[0]
    if method:
        original = external(original, method)
    later = replace(original, reference="000037", amount=Decimal("54.32"), payment_date=date(2026, 12, 17))
    result = cancel_account(replace(remittance, payments=(later, original)))

    assert result.errors == ()
    header, batch, first, first_b, second, second_b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, first, first_b, second, second_b, subtotal, trailer))
    assert header[157:163] == "000007"
    assert batch[9:16] == "20" + form + "041" and batch[32:44] == "001234010098"
    for position, a, b, payment in ((1, first, first_b, later), (3, second, second_b, original)):
        original_a, original_b = generate(replace(remittance, payments=(payment,))).content.decode("ascii").splitlines()[2:4]
        assert a[:17] == f"10400013{position:05d}A900"
        assert a[17:] == original_a[17:]
        assert b[:14] == f"10400013{position + 1:05d}B" and b[14:] == original_b[14:]
    assert (first[73:79], first[93:101], first[119:134]) == ("000037", "17122026", "000000000005432")
    assert (second[73:79], second[93:101], second[119:134]) == ("000028", "15122026", "000000000012345")
    assert subtotal[17:41] == "000006" + "0" * 18
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("agreement,last_sequence,field", [
    ("001234010099", 6, "original_agreement_code"), ("001234020098", 6, "original_agreement_code"),
    ("001234", 6, "original_agreement_code"), ("00123401 098", 6, "original_agreement_code"),
    ("001234010098", 7, "sequence"), ("001234010098", 5, "sequence"),
    ("001234010098", 999999, "last_file_sequence"), ("001234010098", True, "last_file_sequence"),
])
def test_cancel_account_requires_original_agreement_and_successor_nsa(remittance, agreement, last_sequence, field):
    result = cancel_account(remittance, agreement=agreement, last_sequence=last_sequence)
    assert result.content is None and [error.field for error in result.errors] == [field]


@pytest.mark.parametrize("change,field", [
    ({"reference": "000000"}, "reference"), ({"reference": "NF-1"}, "reference"),
    ({"reference": "1000000"}, "reference"), ({"payment_date": None}, "payment_date"),
    ({"amount": Decimal("0")}, "amount"), ({"amount": Decimal("123.451")}, "amount"),
])
def test_cancel_account_rejects_invalid_original_identifiers(remittance, change, field):
    original = replace(remittance.payments[0], **change)
    result = cancel_account(replace(remittance, payments=(original,)))
    assert result.content is None and [error.field for error in result.errors] == [field]


def test_cancel_account_rejects_duplicate_reference_for_the_original_date(remittance):
    original = remittance.payments[0]
    repeated = replace(original, reference="000028", amount=Decimal("54.32"))
    result = cancel_account(replace(remittance, payments=(original, repeated)))
    assert result.content is None and [error.field for error in result.errors] == ["reference"]
    other_day = replace(repeated, payment_date=date(2026, 12, 17))
    assert cancel_account(replace(remittance, payments=(original, other_day))).errors == ()


def test_cancel_account_rejects_other_segments_and_mixed_account_forms(remittance, boleto):
    original = remittance.payments[0]
    for payments in ((boleto,), (original, boleto), ()):
        result = cancel_account(replace(remittance, payments=payments))
        assert result.content is None and [error.field for error in result.errors] == ["payments"]
    ted = replace(external(original, "TED"), reference="33")
    result = cancel_account(replace(remittance, payments=(original, ted)))
    assert result.content is None and [error.field for error in result.errors] == ["transfer_method"]


def cancel_boleto(remittance, *, agreement="001234010098", last_sequence=6):
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_boleto_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


@pytest.mark.parametrize("bank,form", [("104", "30"), ("341", "31")])
def test_caixa_boleto_cancellation_preserves_originals_and_repeats_only_selected_pairs(remittance, boleto, bank, form):
    first = replace(boleto, barcode=bank + boleto.barcode[3:], sacador_avalista=IdentifiedParty("João", "01234567890"))
    later = replace(first, payer_reference="000043", payment_date=date(2026, 12, 16), payment_amount=Decimal("119.12"))
    result = cancel_boleto(replace(remittance, payments=(later, first)))
    assert not result.errors
    header, batch, j1, aux1, j2, aux2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, j1, aux1, j2, aux2, subtotal, trailer))
    assert header[157:166] == "000007080" and batch[9:16] == "20" + form + "041"
    assert batch[32:44] == "001234010098"
    for sequence, item, j, j52 in ((1, later, j1, aux1), (3, first, j2, aux2)):
        source_j, source_j52 = generate(replace(remittance, payments=(item,))).content.decode("ascii").splitlines()[2:4]
        assert j[:17] == f"10400013{sequence:05d}J999" and j[17:] == source_j[17:]
        assert j[182:188] == item.payer_reference.zfill(6) and j[188:222] == " " * 34
        assert j52[:19] == f"10400013{sequence+1:05d}J   52" and j52[19:] == source_j52[19:]
    assert (j1[144:152], j1[152:167]) == ("16122026", f"{11912:015d}")
    assert subtotal[17:65] == "000006" + "0" * 42 and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("field,value", [
    ("payer_reference", "0"), ("payer_reference", "1000000"), ("payment_date", None),
    ("payment_amount", Decimal("0.00")), ("our_number", "123456789"), ("pix_key", "x@e.com"),
])
def test_caixa_boleto_cancellation_rejects_invalid_identity_and_qr(remittance, boleto, field, value):
    result = cancel_boleto(replace(remittance, payments=(replace(boleto, **{field: value}),)))
    assert result.content is None and result.errors[0].field == field


def test_caixa_pix_qr_cancellation_preserves_original_details_and_clears_total(remittance, qr_boleto):
    """Detecta alteração indevida da identidade do Pix ou totalização financeira na exclusão."""
    first = replace(qr_boleto, pix_txid="Tx-123")
    second = replace(first, payer_reference="29", payment_date=date(2026, 12, 16),
                     payment_amount=Decimal("1.01"), pix_key="pix.example.com/cobv/Outra")
    result = cancel_boleto(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, batch, j1, j52_1, j2, j52_2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, j1, j52_1, j2, j52_2, subtotal, trailer))
    assert header[157:166] == "000007080" and header[171:174] == "PIX"
    assert batch[:17] == "10400011C2047041 " and batch[32:44] == "001234010098"
    for sequence, item, j, complement in ((1, first, j1, j52_1), (3, second, j2, j52_2)):
        original_j, original_j52 = generate(replace(remittance, payments=(item,))).content.decode("ascii").splitlines()[2:4]
        assert j[:17] == f"10400013{sequence:05d}J999"
        assert j[17:] == original_j[17:]
        assert complement[:19] == f"10400013{sequence + 1:05d}J   52"
        assert complement[19:] == original_j52[19:]
        assert j[144:152] == item.payment_date.strftime("%d%m%Y")
        assert j[152:167] == f"{int(item.payment_amount * 100):015d}"
    assert subtotal[17:65] == "000006" + "0" * 42 and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("second,field", [
    ("duplicate", "payer_reference"), ("boleto", "barcode"), ("invalid", "pix_key"),
])
def test_caixa_pix_qr_cancellation_rejects_unsafe_batches_atomically(remittance, qr_boleto, boleto, second, field):
    """Detecta exclusões duplicadas, mistura de modalidades e dados inválidos em item posterior."""
    if second == "duplicate":
        item = replace(qr_boleto, payer_reference="000028", pix_key="pix.example.com/cobv/Outra")
    elif second == "boleto":
        item = replace(boleto, payer_reference="29")
    else:
        item = replace(qr_boleto, payer_reference="29", pix_key="pix.example.com/cob/Errado")
    result = cancel_boleto(replace(remittance, payments=(qr_boleto, item)))
    assert result.content is None and result.errors[0].field == field


def test_caixa_pix_qr_cancellation_checks_agreement_and_sequence(remittance, qr_boleto):
    source = replace(remittance, payments=(qr_boleto,))
    assert cancel_boleto(source, agreement="001234010097").errors[0].field == "original_agreement_code"
    assert cancel_boleto(source, last_sequence=7).errors[0].field == "sequence"


def test_caixa_pix_qr_cancellation_rejects_reverse_mixed_batch(remittance, qr_boleto, boleto):
    mixed = (boleto, replace(qr_boleto, payer_reference="29"))
    result = cancel_boleto(replace(remittance, payments=mixed))
    assert result.content is None and result.errors[0].field == "barcode"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1049" + "1" * 40}, "barcode"),
    ({"pix_key": None, "pix_txid": "TX-1"}, "pix_txid"),
    ({"pix_txid": "X" * 31}, "pix_txid"),
    ({"our_number": "1234"}, "our_number"),
])
def test_caixa_pix_qr_cancellation_rejects_invalid_second_record(remittance, qr_boleto, changes, field):
    invalid = replace(qr_boleto, payer_reference="29", **changes)
    result = cancel_boleto(replace(remittance, payments=(qr_boleto, invalid)))
    assert result.content is None and result.errors[0].field == field
    assert result.errors[0].reference == "29"


def test_caixa_pix_qr_cancellation_treats_placeholder_txid_as_empty(remittance, qr_boleto):
    payment = replace(qr_boleto, pix_txid="***")
    result = cancel_boleto(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    j52 = result.content.decode("ascii").splitlines()[3]
    assert j52[210:240] == " " * 30


def test_caixa_pix_qr_cancellation_rejects_more_than_49999_pairs_before_writing(remittance, qr_boleto):
    result = cancel_boleto(replace(remittance, payments=(qr_boleto,) * 50000))
    assert result.content is None and result.errors[0].field == "payments"


def test_caixa_boleto_cancellation_validates_duplicate_keys_and_mixed_forms(remittance, boleto):
    for second, field in [(replace(boleto, payer_reference="000028"), "payer_reference"),
                          (replace(boleto, payer_reference="29", barcode="341" + boleto.barcode[3:]), "barcode"),
                          (remittance.payments[0], "payments")]:
        result = cancel_boleto(replace(remittance, payments=(boleto, second)))
        assert result.content is None and result.errors[0].field == field
    assert not cancel_boleto(replace(remittance, payments=(boleto, replace(boleto, payment_date=date(2026, 12, 16))))).errors
    assert cancel_boleto(remittance).errors[0].field == "payments"


def test_caixa_boleto_cancellation_requires_original_agreement_and_new_nsa(remittance, boleto):
    source = replace(remittance, payments=(boleto,))
    assert cancel_boleto(source, agreement="001234010097").errors[0].field == "original_agreement_code"
    assert cancel_boleto(source, last_sequence=7).errors[0].field == "sequence"


def test_external_beneficiary_can_have_no_account_check_digit(remittance):
    payment = external(remittance.payments[0], "TED")
    beneficiary = payment.beneficiary
    account = replace(beneficiary.bank_account, account_digit=" ")
    payment = replace(payment, beneficiary=replace(beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][41:43] == "  "


def test_batch_total_cannot_overflow_18_digits(remittance):
    first = replace(remittance.payments[0], amount=Decimal("9999999999999.99"))
    payments = tuple(replace(first, reference=str(i + 1)) for i in range(1001))
    result = generate(replace(remittance, payments=payments))
    assert result.content is None
    assert result.errors[0].field == "total"


@pytest.mark.parametrize("method,changes,field", [
    (None, {"clearing_house_code": "018"}, "clearing_house_code"),
    (None, {"transfer_method": "TED"}, "transfer_method"),
    ("TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    ("TED", {"transfer_code": "00010"}, "transfer_code"),
    ("DOC", {"transfer_code": "99"}, "transfer_code"),
    (None, {"amount": Decimal("0.001")}, "amount"),
    (None, {"reference": "1000000"}, "reference"),
    (None, {"reference": "0"}, "reference"),
    (None, {"reference": "NF-1"}, "reference"),
])
def test_invalid_detail_rejects_whole_remittance(remittance, method, changes, field):
    first = remittance.payments[0]
    if method:
        first = external(first, method)
    invalid = replace(replace(first, reference="29"), **changes)
    result = generate(replace(remittance, payments=(first, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.reference)


def test_mixed_modalities_or_nonconsecutive_numbers_reject_whole_remittance(remittance):
    payment = remittance.payments[0]
    for first, second, field in [
        (payment, replace(external(payment, "DOC"), reference="29"), "transfer_method"),
        (external(payment, "DOC"), replace(external(payment, "TED"), reference="29"), "transfer_method"),
        (payment, replace(payment, reference="31"), "reference"),
        (payment, payment, "reference"),
    ]:
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == (field, second.reference)


def test_invalid_envelope_and_bank_configuration(remittance):
    company = remittance.company
    for invalid, parameter, environment, field in [
        (None, "07", "T", "remittance"),
        (remittance, "7", "T", "transmission_parameter"),
        (remittance, "07", "X", "environment"),
        (remittance, "07", "P", "test_mode"),
        (replace(remittance, test_mode=False), "07", "T", "test_mode"),
        (replace(remittance, test_mode=1), "07", "T", "test_mode"),
        (replace(remittance, sequence=0), "07", "T", "sequence"),
        (replace(remittance, payments=()), "07", "T", "payments"),
        (replace(remittance, payments=(None,)), "07", "T", "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "07", "T", "payments"),
        (replace(remittance, company=replace(company, agreement_code="12345")), "07", "T", "agreement_code"),
        (replace(remittance, company=replace(company, agreement_code="001234020001")), "07", "T", "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="237"))),
         "07", "T", "bank_code"),
    ]:
        result = generate(invalid, parameter, environment)
        assert result.content is None
        assert result.errors[0].field == field


@pytest.fixture
def concession():
    return ConcessionPayment("84610000000362700060002000102000000457986596", "Água e Esgoto",
                             date(2026, 12, 18), date(2026, 12, 15), Decimal("36.27"), "00000000000001234567")


def test_concession_layout_and_totals(remittance, concession):
    second = replace(concession, payer_reference="1234568", payment_amount=Decimal("0.03"))
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    *records, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(line) for line in records] == [240] * 6
    header, batch, first_o, second_o, subtotal, trailer = records
    assert header[40] == "T" and header[163:166] == "080"
    assert batch[:17] == "10400011C2211041 "
    assert batch[38:44] == "010098"
    assert first_o == ("1040001300001O000" + concession.barcode + "AGUA E ESGOTO".ljust(30)
                       + "1812202615122026000000000003627" + concession.payer_reference + " " * 98)
    assert second_o[:17] == "1040001300002O000"
    assert second_o[122:142] == "1234568".ljust(20)
    assert subtotal[17:41] == "000004000000000000003630"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "8" * 48}, "barcode"), ({"barcode": "1" * 44}, "barcode"),
    ({"payer_reference": "0"}, "payer_reference"), ({"payer_reference": "1234567"}, "payer_reference"),
    ({"payer_reference": "1234569"}, "payer_reference"), ({"payer_reference": "x"}, "payer_reference"),
    ({"payer_reference": "1" * 21}, "payer_reference"), ({"our_number": "123"}, "our_number"),
    ({"payment_amount": Decimal("1.001")}, "payment_amount"), ({"due_date": None}, "due_date"),
])
def test_invalid_second_concession_is_atomic(remittance, concession, changes, field):
    invalid = replace(concession, **{"payer_reference": "1234568", **changes})
    result = generate(replace(remittance, payments=(concession, invalid)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, invalid.payer_reference)


@pytest.fixture
def gps():
    return GpsPayment(
        "2100", "CNPJ", "12345678000195", "João Previdência", "112026", Decimal("120.00"), Decimal("2.00"),
        Decimal("1.45"), date(2026, 12, 18), "000028", "",
    )


@pytest.fixture
def darf():
    return DarfPayment(
        "0211", "52998224725", "João Receita", date(2026, 11, 30), "0042", Decimal("99.01"), Decimal("2.03"),
        Decimal("0.04"), date(2026, 12, 20), date(2026, 12, 18), "9" * 20, "",
    )


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        "52998224725", "João Receita", date(2026, 11, 30), Decimal("100"), Decimal("1"),
        Decimal("1"), Decimal("0"), Decimal("0"), date(2026, 12, 18), "29", "",
    )


@pytest.mark.parametrize("fixture,form,reference,name,total,environment", [
    ("gps", "17", "000028", "JOAO PREVIDENCIA", "000000000012345", "T"),
    ("darf", "16", "9" * 20, "JOAO RECEITA", "000000000010108", "P"),
    ("darf_simples", "18", "29", "JOAO RECEITA", "000000000000100", "T"),
])
def test_federal_tax_has_caixa_headers_and_one_detail_per_guide(
    remittance, request, fixture, form, reference, name, total, environment,
):
    payment = request.getfixturevalue(fixture)
    remittance = replace(remittance, payments=(payment,), test_mode=environment == "T")
    result = generate(remittance, environment=environment)
    assert result.errors == ()
    file_header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (file_header, batch, detail, subtotal, trailer))
    assert file_header[:8] == "10400000" and file_header[38:41] == "07" + environment
    assert file_header[142] == "1" and file_header[163:166] == "080"
    assert batch[:17] == "10400011C22" + form + "041 " and batch[32:46] == "00123401009807"
    assert detail[:17] == "1040001300001N000" and detail[17:37] == reference.ljust(20)
    assert detail[37:57] == " " * 20 and detail[57:87] == name.ljust(30)
    assert detail[87:110] == "18122026" + total
    assert detail[230:] == " " * 10
    assert subtotal[:41] == "10400015" + " " * 9 + "000003000" + total
    assert subtotal[41:65] == "0" * 24 and subtotal[65:] == " " * 175
    assert trailer[:35] == "10499999" + " " * 9 + "000001000005000000"


def test_gps_writes_competence_and_counts_consecutive_references(remittance, gps):
    second = replace(gps, payer_reference="29", contributor_type="CPF", contributor_id="52998224725",
                     competence="122026", tax_amount=Decimal("1.010"), other_entities_amount=Decimal("0"),
                     monetary_update_amount=Decimal("0"))
    with localcontext() as context:
        context.prec = 3
        result = generate(replace(remittance, payments=(gps, second)))
    assert result.errors == ()
    _, _, n1, n2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert n1[110:140] == "  2100011234567800019517112026"
    assert n1[140:155] == "000000000012000"
    assert n1[155:170] == "000000000000200"
    assert n1[170:185] == "000000000000145"
    assert n1[185:230] == " " * 45
    assert n2[8:17] == "00002N000" and n2[17:37] == "29".ljust(20)
    assert n2[116:140] == "020005299822472517122026"
    assert n2[140:185] == "000000000000101" + "0" * 30
    assert subtotal[17:41] == "000004000000000000012446"
    assert trailer[17:29] == "000001000006"


def test_darf_writes_period_reference_and_amounts_in_order(remittance, darf):
    result = generate(replace(remittance, payments=(darf,)))
    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[110:134] == "  0211020005299822472516"
    assert detail[134:142] == "30112026"
    assert detail[142:159] == "00000000000000042"
    assert detail[159:174] == "000000000009901"
    assert detail[174:189] == "000000000000203"
    assert detail[189:204] == "000000000000004"
    assert detail[204:212] == "20122026" and detail[212:230] == " " * 18


@pytest.mark.parametrize("fixture,form,total", [
    ("gps", "17", "000000000000012345"),
    ("darf", "16", "000000000000010108"),
])
def test_caixa_tax_print_segment_follows_the_guide_and_preserves_total(remittance, request, fixture, form, total):
    """Catches incorrect B positions, physical sequence, or double-counting the guide."""
    guide = request.getfixturevalue(fixture)
    address = pagfor.PostalAddress("Rua da Paz", "123", "Brasilia", "70040900", "DF", "Sala 2", "Centro")
    payment = pagfor.CaixaTaxPrintPayment(guide, address, "6133334444")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, n, b, subtotal, trailer))
    assert batch[:17] == "10400011C22" + form + "041 "
    assert n[:17] == "1040001300001N000"
    assert b == ("1040001300002B" + " " * 18 + "RUA DA PAZ".ljust(30) + "00123" + "SALA 2".ljust(15)
                 + "CENTRO".ljust(15) + "BRASILIA".ljust(20) + "70040900" + "DF"
                 + "6133334444".ljust(11) + " " * 102)
    assert subtotal[17:41] == "000004" + total
    assert trailer[17:29] == "000001000006"


def test_caixa_tax_print_accepts_uncritical_blank_address_fields(remittance, gps):
    """Catches imposing address completeness although the manual does not require it."""
    address = pagfor.PostalAddress("", "0", "", "00000000", "", "", "")
    result = generate(replace(remittance, payments=(pagfor.CaixaTaxPrintPayment(gps, address, ""),)))
    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[32:62] == " " * 30 and b[62:67] == "00000" and b[117:125] == "00000000"


@pytest.mark.parametrize("number,postal_code,expected_number,expected_postal", [
    ("", "", "00000", "00000000"),
    ("12", "12345", "00012", "00012345"),
])
def test_caixa_tax_print_normalizes_blank_and_short_numeric_fields(
    remittance, gps, number, postal_code, expected_number, expected_postal,
):
    address = pagfor.PostalAddress("", number, "", postal_code, "")
    result = generate(replace(remittance, payments=(pagfor.CaixaTaxPrintPayment(gps, address),)))
    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[62:67] == expected_number and b[117:125] == expected_postal


@pytest.mark.parametrize("field,value", [("number", None), ("number", 0), ("postal_code", None), ("postal_code", 0)])
def test_caixa_tax_print_rejects_non_string_numeric_fields(remittance, gps, field, value):
    """Catches falsy non-string values silently becoming zeros in the bank file."""
    address = replace(pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF"), **{field: value})
    result = generate(replace(remittance, payments=(pagfor.CaixaTaxPrintPayment(gps, address),)))
    assert result.content is None and result.errors[0].field == field


def test_caixa_tax_print_mixes_plain_and_print_guides_in_one_homogeneous_batch(remittance, gps):
    """Catches physical sequence and totals being confused with fiscal references."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    second = replace(gps, payer_reference="29")
    third = replace(gps, payer_reference="30")
    payments = (pagfor.CaixaTaxPrintPayment(gps, address, ""), second,
                pagfor.CaixaTaxPrintPayment(third, address, ""))
    result = generate(replace(remittance, payments=payments))
    assert result.errors == ()
    _, _, n1, b1, n2, n3, b3, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in (n1, b1, n2, n3, b3)] == ["00001N", "00002B", "00003N", "00004N", "00005B"]
    assert subtotal[17:41] == "000007000000000000037035"
    assert trailer[17:29] == "000001000009"


def test_caixa_tax_print_preserves_linked_fund_document_and_exclusivity(remittance, darf):
    """Catches the print wrapper discarding the beneficiary or bypassing linked-funds validation."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    linked = CaixaLinkedFundsPayment(replace(darf, payer_reference="28"), "52998224725")
    ordinary_n = generate(replace(remittance, payments=(linked,))).content.decode("ascii").splitlines()[2]
    printed = pagfor.CaixaTaxPrintPayment(linked, address, "")
    result = generate(replace(remittance, payments=(printed,)))
    assert result.errors == ()
    _, _, n, b, *_ = result.content.decode("ascii").splitlines()
    assert n == ordinary_n and n[216:230] == "00052998224725"
    assert b[13] == "B"
    second = replace(darf, payer_reference="29")
    mixed = generate(replace(remittance, payments=(printed, second)))
    assert mixed.content is None and mixed.errors[0].field == "payments"
    reverse = generate(replace(remittance, payments=(replace(darf, payer_reference="28"),
        pagfor.CaixaTaxPrintPayment(CaixaLinkedFundsPayment(second, "52998224725"), address))))
    assert reverse.content is None and reverse.errors[0].field == "payments"


def test_caixa_tax_print_allows_linked_funds_with_and_without_print_complement(remittance, darf):
    """Catches rejecting valid linked guides or losing their beneficiary when only one has B."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    first = CaixaLinkedFundsPayment(replace(darf, payer_reference="28"), "52998224725")
    second = CaixaLinkedFundsPayment(replace(darf, payer_reference="29"), "52998224725")
    result = generate(replace(remittance, payments=(first, pagfor.CaixaTaxPrintPayment(second, address))))
    assert result.errors == ()
    _, _, n1, n2, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in (n1, n2, b)] == ["00001N", "00002N", "00003B"]
    assert n1[216:230] == n2[216:230] == "00052998224725"
    assert subtotal[17:41] == "000005000000000000020216" and trailer[17:29] == "000001000007"


def test_caixa_tax_print_rejects_unsupported_guides_and_cancellation(remittance, gps, darf_simples):
    """Catches emission of an unsupported B for non-N1/N2 payments or cancellation."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    for guide in (darf_simples, remittance.payments[0]):
        result = generate(replace(remittance, payments=(pagfor.CaixaTaxPrintPayment(guide, address, ""),)))
        assert result.content is None and result.errors
    wrapped = pagfor.CaixaTaxPrintPayment(gps, address, "")
    cancellation = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_tax_cancellation(
        replace(remittance, payments=(wrapped,)), original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert cancellation.content is None and cancellation.errors


@pytest.mark.parametrize("changes", [
    {"street": "A" * 31}, {"number": "12A"}, {"number": "123456"},
    {"postal_code": "7004A900"}, {"postal_code": "123456789"}, {"state": "DFX"},
])
def test_caixa_tax_print_rejects_late_invalid_address_atomically(remittance, gps, changes):
    """Catches writing a partial file when a later print complement is invalid."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    first = pagfor.CaixaTaxPrintPayment(gps, address, "")
    second = pagfor.CaixaTaxPrintPayment(replace(gps, payer_reference="29"), replace(address, **changes), "")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None and result.errors
    assert result.errors[0].reference == "29"


@pytest.mark.parametrize("phone", ["123456789012", "61\n33334444"])
def test_caixa_tax_print_rejects_phone_that_does_not_fit_cnab(remittance, gps, phone):
    """Catches silently truncating the phone or writing control characters into a CNAB record."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    result = generate(replace(remittance, payments=(pagfor.CaixaTaxPrintPayment(gps, address, phone),)))
    assert result.content is None and result.errors


def test_caixa_tax_print_rejects_too_many_physical_details_before_serializing(remittance, gps):
    """Catches exceeding 99,999 details when every guide has a B complement."""
    address = pagfor.PostalAddress("Rua", "1", "Brasilia", "70040900", "DF")
    payment = pagfor.CaixaTaxPrintPayment(gps, address, "")
    result = generate(replace(remittance, payments=(payment,) * 50000))
    assert result.content is None and result.errors[0].field == "payments"


def test_darf_simples_writes_n3_with_fixed_revenue_and_no_due_date(remittance, darf_simples):
    result = generate(replace(remittance, payments=(darf_simples,)))

    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[110:142] == "  6106" + "02" + "00052998224725" + "18" + "30112026"
    assert detail[142:179] == "0000000000100000000100" + "000000000000100"
    assert detail[179:209] == "0" * 30 and detail[209:230] == " " * 21


@pytest.mark.parametrize(("changes", "field"), [
    ({"due_date": date(2026, 12, 20)}, "due_date"),
    ({"taxpayer_tax_id": "52998224726"}, "taxpayer_tax_id"),
    ({"gross_revenue": Decimal("0.001")}, "gross_revenue"),
    ({"percentage": Decimal("1.001")}, "percentage"),
    ({"our_number": "BANCO"}, "our_number"),
])
def test_darf_simples_validates_n3_specific_fields(remittance, darf_simples, changes, field):
    invalid = replace(darf_simples, **changes)

    result = generate(replace(remittance, payments=(invalid,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_caixa_linked_funds_writes_cnpj_in_concession_use_febraban(remittance, concession):
    """Catches shifting the documented O.217--230 beneficiary registration."""
    wrapped = CaixaLinkedFundsPayment(concession, "12345678000195")
    ordinary = generate(replace(remittance, payments=(concession,))).content.decode("ascii").splitlines()[2]
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[:216] == ordinary[:216]
    assert detail[216:230] == "12345678000195"
    assert detail[230:] == ordinary[230:] == " " * 10


def test_caixa_linked_funds_writes_zero_padded_cpf_in_darf_n2(remittance, darf):
    """Catches leaving a CPF short of the 14 positions reserved by the Caixa."""
    wrapped = CaixaLinkedFundsPayment(darf, "52998224725")
    ordinary = generate(replace(remittance, payments=(darf,))).content.decode("ascii").splitlines()[2]
    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    detail = result.content.decode("ascii").splitlines()[2]
    assert detail[:216] == ordinary[:216]
    assert detail[216:230] == "00052998224725"
    assert detail[230:] == ordinary[230:] == " " * 10


@pytest.mark.parametrize("payment,document,field", [
    (AccountPayment(Beneficiary("João", "01234567890", BankAccount("104", "12", "3", "000100000456", "7")),
                    date(2026, 12, 15), Decimal("123.45"), "28", "000"), "12345678000195", "payment"),
    (ConcessionPayment("84610000000362700060002000102000000457986596", "Água e Esgoto",
                       date(2026, 12, 18), date(2026, 12, 15), Decimal("36.27"), "00000000000001234567"), "123", "beneficiary_tax_id"),
    (ConcessionPayment("84610000000362700060002000102000000457986596", "Água e Esgoto",
                       date(2026, 12, 18), date(2026, 12, 15), Decimal("36.27"), "00000000000001234567"), "12345678000196", "beneficiary_tax_id"),
])
def test_caixa_linked_funds_rejects_unsupported_payment_or_document(remittance, payment, document, field):
    result = generate(replace(remittance, payments=(CaixaLinkedFundsPayment(payment, document),)))

    assert result.content is None
    reference = payment.reference if isinstance(payment, AccountPayment) else payment.payer_reference
    assert (result.errors[0].field, result.errors[0].reference) == (field, reference)


def test_caixa_linked_funds_rejects_mixed_internal_forms_and_cancellation(remittance, concession, darf):
    cnpj = "12345678000195"
    mixed = (CaixaLinkedFundsPayment(concession, cnpj), CaixaLinkedFundsPayment(darf, cnpj))
    result = generate(replace(remittance, payments=mixed))
    cancellation = cancel_concession(
        replace(remittance, payments=(CaixaLinkedFundsPayment(concession, cnpj),)),
    )

    assert result.content is None and result.errors[0].field == "payments"
    assert cancellation.content is None and cancellation.errors[0].field == "payments"


def test_caixa_linked_funds_requires_an_exclusive_batch_and_keeps_the_reference(remittance, concession):
    second = replace(concession, payer_reference="1234568")
    wrapped = CaixaLinkedFundsPayment(second, "12345678000195")
    result = generate(replace(remittance, payments=(concession, wrapped)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", second.payer_reference)]


def test_caixa_linked_funds_keeps_sequences_and_trailers_for_homogeneous_batch(remittance, concession):
    second = replace(concession, payer_reference="1234568", payment_amount=Decimal("0.03"))
    payments = (
        CaixaLinkedFundsPayment(concession, "12345678000195"),
        CaixaLinkedFundsPayment(second, "52998224725"),
    )
    result = generate(replace(remittance, payments=payments))

    assert result.errors == ()
    header, batch, first_o, second_o, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert (header[163:166], batch[:17]) == ("080", "10400011C2211041 ")
    assert (first_o[:17], second_o[:17]) == ("1040001300001O000", "1040001300002O000")
    assert (first_o[216:230], second_o[216:230]) == ("12345678000195", "00052998224725")
    assert subtotal[17:41] == "000004000000000000003630"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("fixture,field,value", [
    ("gps", "payer_reference", "0"), ("gps", "payer_reference", "000028"), ("gps", "payer_reference", "30"),
    ("gps", "payer_reference", "REF029"), ("gps", "payer_reference", "1" * 21), ("gps", "our_number", "29"),
    ("gps", "revenue_code", "0000"), ("gps", "revenue_code", "21A0"), ("gps", "revenue_code", "211"),
    ("gps", "contributor_id", "12345678000194"), ("gps", "contributor_id", "52998224725"),
    ("gps", "contributor_type", "DESCONHECIDO"), ("gps", "competence", "132026"), ("gps", "competence", "110000"),
    ("gps", "payment_date", "18122026"), ("gps", "tax_amount", Decimal("0")),
    ("gps", "other_entities_amount", Decimal("1.001")), ("gps", "monetary_update_amount", Decimal("NaN")),
    ("darf", "revenue_code", "6106"), ("darf", "taxpayer_tax_id", "52998224726"), ("darf", "period", None),
    ("darf", "due_date", None), ("darf", "reference", "1" * 18), ("darf", "reference", "42A"),
    ("darf", "penalty_amount", Decimal("-0.01")),
])
def test_invalid_second_federal_tax_is_atomic(remittance, request, fixture, field, value):
    first = replace(request.getfixturevalue(fixture), payer_reference="28")
    second = replace(first, **{"payer_reference": "29", field: value})
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, second.payer_reference)]


def test_darf_accepts_zero_tax_reference_but_rejects_amount_overflow(remittance, darf):
    zero_reference = replace(darf, reference="0")
    result = generate(replace(remittance, payments=(zero_reference,)))
    assert result.errors == () and result.content.splitlines()[2][142:159] == b"0" * 17
    oversized = replace(darf, principal_amount=Decimal("9999999999999.99"))
    result = generate(replace(remittance, payments=(oversized,)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("total", darf.payer_reference)]


def test_federal_tax_rejects_mixed_batches(remittance, gps, darf, darf_simples, boleto, concession):
    account, = remittance.payments
    for other in (darf, darf_simples, account, boleto, concession):
        for first, second in ((gps, other), (other, gps)):
            reference = second.reference if isinstance(second, AccountPayment) else second.payer_reference
            result = generate(replace(remittance, payments=(first, second)))
            assert result.content is None
            assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_federal_tax_batch_limit_counts_one_detail_per_guide(remittance, gps):
    payments = (replace(gps, revenue_code=""),) + (gps,) * 99998
    result = generate(replace(remittance, payments=payments))
    assert result.content is None and result.errors[0].field == "revenue_code"
    result = generate(replace(remittance, payments=payments + (gps,)))
    assert result.content is None and result.errors[0].field == "payments"


def cancel_tax(remittance, *, agreement="001234010098", last_sequence=6):
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_tax_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def test_caixa_tax_cancellation_preserves_darf_simples(remittance, darf_simples):
    remittance = replace(remittance, payments=(darf_simples,))
    inclusion, result = generate(remittance), cancel_tax(remittance)
    assert not inclusion.errors and not result.errors
    original, cancelled = inclusion.content.splitlines(), result.content.splitlines()
    assert cancelled[1][9:16] == b"2218041"
    assert cancelled[2][:14] + b"000" + cancelled[2][17:] == original[2]
    assert cancelled[3][23:41] == b"0" * 18


def test_caixa_tax_cancellation_rejects_duplicate_darf_simples(remittance, darf_simples):
    result = cancel_tax(replace(remittance, payments=(darf_simples, darf_simples)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payer_reference", "29")]


def test_caixa_tax_cancellation_preserves_original_gps_identity_and_zeros_financial_total(remittance, gps):
    later = replace(
        gps, payer_reference="99123456789012345678", payment_date=date(2026, 12, 19),
        tax_amount=Decimal("12.34"), other_entities_amount=Decimal("0"), monetary_update_amount=Decimal("0"),
    )

    result = cancel_tax(replace(remittance, payments=(later, gps)))

    assert result.errors == ()
    header, batch, first, second, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, first, second, subtotal, trailer))
    assert header[157:166] == "000007080"
    assert batch[:17] == "10400011C2217041 " and batch[32:44] == "001234010098"
    for sequence, row, original in ((1, first, later), (2, second, gps)):
        inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()[2]
        assert row[:17] == f"10400013{sequence:05d}N900"
        assert row[17:] == inclusion[17:]
    assert first[17:37] == later.payer_reference
    assert (first[87:110], second[87:110]) == ("19122026" + f"{1234:015d}", "18122026" + f"{12345:015d}")
    assert subtotal[17:65] == "000004" + "0" * 42
    assert trailer[17:29] == "000001000006"


def test_caixa_tax_cancellation_preserves_the_darf_original_detail(remittance, darf):
    result = cancel_tax(replace(remittance, sequence=8, payments=(darf,)), last_sequence=7)

    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    inclusion = generate(replace(remittance, payments=(darf,))).content.decode("ascii").splitlines()[2]
    assert header[157:163] == "000008" and batch[:17] == "10400011C2216041 "
    assert detail[:17] == "1040001300001N900" and detail[17:] == inclusion[17:]
    assert detail[17:37] == darf.payer_reference and detail[37:57] == " " * 20
    assert subtotal[17:41] == "000003" + "0" * 18 and trailer[17:29] == "000001000005"


def test_caixa_tax_cancellation_uses_document_date_and_value_as_the_identity(remittance, gps):
    first = replace(gps, payer_reference="42", tax_amount=Decimal("12.34"), other_entities_amount=Decimal("0"),
                    monetary_update_amount=Decimal("0"))
    different_value = replace(first, tax_amount=Decimal("12.35"))
    duplicate = replace(first)

    assert cancel_tax(replace(remittance, payments=(first, different_value))).errors == ()
    result = cancel_tax(replace(remittance, payments=(first, duplicate)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payer_reference", "42")]


@pytest.mark.parametrize("payments,field,reference", [
    (("gps", "darf"), "payments", "9" * 20),
    (("gps", "account"), "payments", "28"),
])
def test_caixa_tax_cancellation_rejects_mixed_forms_atomically(remittance, gps, darf, payments, field, reference):
    account, = remittance.payments
    choices = {"gps": gps, "darf": darf, "account": account}
    result = cancel_tax(replace(remittance, payments=tuple(choices[item] for item in payments)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [
        (field, reference if payments[-1] != "account" else None)
    ]


@pytest.mark.parametrize("changes,field", [
    ({"payer_reference": "0"}, "payer_reference"), ({"our_number": "99"}, "our_number"),
    ({"payment_date": None}, "payment_date"), ({"tax_amount": Decimal("0")}, "tax_amount"),
])
def test_caixa_tax_cancellation_requires_the_original_n_identity(remittance, gps, changes, field):
    invalid = replace(gps, **changes)
    result = cancel_tax(replace(remittance, payments=(invalid,)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_concession_rejects_mixed_batches(remittance, boleto, concession):
    for other in (remittance.payments[0], boleto):
        for payments, reference in (((other, concession), concession.payer_reference), ((concession, other), "28")):
            result = generate(replace(remittance, payments=payments))
            assert result.content is None
            error, = result.errors
            assert (error.field, error.reference) == ("payments", reference)


def test_concession_limit_uses_one_detail_per_payment(remittance, concession):
    # This second payment has a repeated reference; inspection should reach it even in a 99,999-item lot.
    at_limit = generate(replace(remittance, payments=(concession,) * 99999))
    assert at_limit.errors[0].field == "payer_reference"
    over_limit = generate(replace(remittance, payments=(concession,) * 100000))
    assert over_limit.errors[0].field == "payments"


def cancel_concession(remittance, *, agreement="001234010098", last_sequence=6):
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_concession_cancellation(
        remittance, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def test_caixa_cancels_only_selected_concessions_with_original_twenty_position_reference(remittance, concession):
    later = replace(concession, payer_reference="99123456789012345678", payment_date=date(2026, 12, 19),
                    payment_amount=Decimal("12.34"))
    short = replace(concession, payer_reference="00012")
    result = cancel_concession(replace(remittance, payments=(later, short)))
    assert not result.errors
    header, batch, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in (header, batch, first, second, subtotal, trailer))
    assert header[157:166] == "000007080" and batch[:17] == "10400011C2211041 " and batch[32:44] == "001234010098"
    for index, row, original in ((1, first, later), (2, second, short)):
        inclusion = generate(replace(remittance, payments=(original,))).content.decode("ascii").splitlines()[2]
        assert row[:17] == f"10400013{index:05d}O900" and row[17:] == inclusion[17:]
    assert first[99:142] == "19122026" + f"{1234:015d}" + "99123456789012345678"
    assert second[122:142] == "00012".ljust(20) and second[142:] == " " * 98
    assert subtotal[17:65] == "000004" + "0" * 42 and trailer[17:29] == "000001000006"


@pytest.mark.parametrize("field,value", [
    ("our_number", "112"), ("payer_reference", "0"), ("payer_reference", "1" * 21), ("payer_reference", "A01"),
    ("payment_date", None), ("payment_amount", Decimal("0")), ("barcode", "8" * 48),
])
def test_caixa_concession_cancellation_requires_original_fields(remittance, concession, field, value):
    invalid = replace(concession, **{field: value})
    result = cancel_concession(replace(remittance, payments=(invalid,)))
    assert result.content is None and (result.errors[0].field, result.errors[0].reference) == (field, invalid.payer_reference)


def test_caixa_concession_cancellation_reuses_agreement_sequence_and_date_identity(remittance, concession, boleto):
    base = replace(remittance, payments=(concession,))
    assert cancel_concession(base, agreement="001234010097").errors[0].field == "original_agreement_code"
    assert cancel_concession(base, last_sequence=7).errors[0].field == "sequence"
    repeated = replace(concession, payer_reference="1234567", payment_amount=Decimal("74"))
    result = cancel_concession(replace(base, payments=(concession, repeated)))
    assert result.content is None and result.errors[0].field == "payer_reference"
    assert not cancel_concession(replace(base, payments=(concession, replace(repeated, payment_date=date(2026, 12, 16))))).errors
    for other in (remittance.payments[0], boleto):
        for entries in ((other,), (concession, other), (other, concession)):
            assert cancel_concession(replace(base, payments=entries)).errors[0].field == "payments"


def _fgts_barcode(amount, *, segment="5", agreement="0181", indicator="6"):
    cents = int(amount * 100)
    raw = f"8{segment}{indicator}0{cents:011d}{agreement}" + "0" * 25
    digits = raw[:3] + raw[4:]
    if indicator == "6":
        products = (int(digit) * (2 - index % 2) for index, digit in enumerate(reversed(digits)))
        dac = -sum(product if product < 10 else product - 9 for product in products) % 10
    elif indicator == "8":
        remainder = sum(int(digit) * (2 + index % 8) for index, digit in enumerate(reversed(digits))) % 11
        dac = 0 if remainder < 2 else 11 - remainder
    else:
        dac = 0
    return raw[:3] + str(dac) + raw[4:]


@pytest.fixture
def fgts():
    return FGTSPayment(
        revenue_code="418", contributor_type="CNPJ", contributor_id="12345678000195",
        contributor_name="Empresa Contribuinte", barcode="85650000000362701810002000102000000457986596",
        fgts_identifier="0000000187963460", seal_number="LACRE-001", seal_digit="D1",
        payment_date=date(2026, 12, 15), payment_amount=Decimal("36.27"), payer_reference="1",
        our_number="", due_date=date(2026, 12, 18), concessionaire_name="FGTS",
    )


def test_caixa_fgts_cancellation_preserves_guide_and_w1(remittance, fgts):
    original = replace(remittance, payments=(fgts,))
    generator = CaixaPagForGenerator(CaixaPagForConfig(transmission_parameter="07", environment="T"))
    inclusion = generator.generate(original)
    result = generator.generate_fgts_cancellation(
        original, original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert inclusion.errors == result.errors == ()
    _, _, source_o, source_w, _, _ = inclusion.content.decode("ascii").splitlines()
    _, _, output_o, output_w, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert output_o == source_o[:14] + "900" + source_o[17:]
    assert output_w == source_w
    assert subtotal[17:41] == "000004" + "0" * 18
    assert trailer[17:29] == "000001000006"


def test_caixa_fgts_cancellation_rejects_duplicate_originals_atomically(remittance, fgts):
    generator = CaixaPagForGenerator(CaixaPagForConfig(transmission_parameter="07", environment="T"))
    result = generator.generate_fgts_cancellation(
        replace(remittance, payments=(fgts, fgts)), original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None
    assert result.errors and result.errors[0].field == "payer_reference"


def test_caixa_fgts_writes_local_o_w1_pairs_offsets_and_totals(remittance, fgts):
    cei = replace(
        fgts, revenue_code="0604", contributor_type="CEI", contributor_id="123456789012",
        barcode=_fgts_barcode(Decimal("0.03"), indicator="8"), payment_amount=Decimal("0.03"),
        payer_reference="2", fgts_identifier="0000000000028100", seal_number="", seal_digit="",
    )

    result = generate(replace(remittance, payments=(fgts, cei)))

    assert result.errors == ()
    header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer))
    assert header[163:166] == "080" and batch[:17] == "10400011C2211041 " and batch[220:] == " " * 20
    assert (first_o[:17], first_w1[:16], second_o[:17], second_w1[:16]) == (
        "1040001300001O000", "1040001300002W19", "1040001300003O000", "1040001300004W19",
    )
    assert first_o[17:61] == fgts.barcode and second_o[17:61] == cei.barcode
    assert first_w1[16:176] == " " * 160 and second_w1[16:176] == " " * 160
    assert first_w1[176:184] == "01" + " " * 6 and second_w1[176:184] == "01" + " " * 6
    assert first_w1[184:200] == "1 " + fgts.contributor_id
    assert second_w1[184:200] == "4 " + cei.contributor_id + " " * 2
    assert first_w1[200:227] == fgts.fgts_identifier + fgts.seal_number + fgts.seal_digit
    assert second_w1[200:227] == cei.fgts_identifier + " " * 11
    assert first_w1[227:] == second_w1[227:] == " " * 13
    assert subtotal[17:41] == "000006000000000000003630"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("short,complete", [("418", "0418"), ("604", "0604")])
def test_caixa_fgts_normalizes_only_documented_revenue_codes(remittance, fgts, short, complete):
    short_result = generate(replace(remittance, payments=(replace(fgts, revenue_code=short),)))
    complete_result = generate(replace(remittance, payments=(replace(fgts, revenue_code=complete),)))

    assert short_result.errors == complete_result.errors == ()
    assert short_result.content.decode("ascii").splitlines()[3][178:184] == " " * 6
    assert complete_result.content.decode("ascii").splitlines()[3][178:184] == " " * 6


@pytest.mark.parametrize("revenue_code", ["0417", "4180", "0000", "0605", "0181", "327", "337", "345", "418A"])
def test_caixa_fgts_rejects_other_revenue_codes_atomically(remittance, fgts, revenue_code):
    invalid = replace(fgts, revenue_code=revenue_code, payer_reference="2")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", "2")]


@pytest.mark.parametrize("changes,field", [
    ({"barcode": _fgts_barcode(Decimal("36.27")) + "0000"}, "barcode"),
    ({"barcode": _fgts_barcode(Decimal("36.27"), segment="4")}, "barcode"),
    ({"barcode": _fgts_barcode(Decimal("36.27"), agreement="0182")}, "barcode"),
    ({"barcode": _fgts_barcode(Decimal("36.27"), indicator="7")}, "barcode"),
    ({"barcode": "8560" + _fgts_barcode(Decimal("36.27"))[4:]}, "barcode"),
    ({"barcode": _fgts_barcode(Decimal("36.28"))}, "barcode"),
    ({"payer_reference": "0"}, "payer_reference"),
    ({"payer_reference": "A"}, "payer_reference"),
    ({"payer_reference": "1" * 21}, "payer_reference"),
    ({"our_number": "BANCO"}, "our_number"),
    ({"due_date": None}, "due_date"),
    ({"payment_date": None}, "payment_date"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payment_amount": Decimal("36.271")}, "payment_amount"),
])
def test_caixa_fgts_validates_barcode_o_fields_and_is_atomic(remittance, fgts, changes, field):
    invalid = replace(fgts, **{"payer_reference": "2", **changes})

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"contributor_type": "CPF"}, "contributor_type"),
    ({"contributor_id": "12345678000194"}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": "1" * 11}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": "1" * 13}, "contributor_id"),
    ({"contributor_type": "", "contributor_id": "123456789012"}, "contributor_type"),
    ({"contributor_type": "CNPJ", "contributor_id": ""}, "contributor_id"),
    ({"fgts_identifier": "0000000187963400"}, "fgts_identifier"),
    ({"fgts_identifier": "0000000187963461"}, "fgts_identifier"),
    ({"seal_number": "X" * 10}, "seal_number"),
    ({"seal_digit": "X" * 3}, "seal_digit"),
])
def test_caixa_fgts_validates_contributor_identifier_and_optional_seals_atomically(remittance, fgts, changes, field):
    invalid = replace(fgts, payer_reference="2", **changes)

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "2")]


def test_caixa_fgts_allows_only_the_empty_contributor_pair(remittance, fgts):
    empty = replace(fgts, contributor_type="", contributor_id="")

    result = generate(replace(remittance, payments=(empty,)))

    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[3][184:200] == " " * 16


def test_caixa_fgts_requires_consecutive_references_and_exclusive_batch(remittance, fgts, concession):
    account, = remittance.payments
    nonconsecutive = replace(fgts, payer_reference="3")
    result = generate(replace(remittance, payments=(fgts, nonconsecutive)))
    assert [(error.field, error.reference) for error in result.errors] == [("payer_reference", "3")]
    for first, second in ((fgts, account), (account, fgts), (fgts, concession), (concession, fgts)):
        reference = second.reference if isinstance(second, AccountPayment) else second.payer_reference
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_caixa_fgts_limit_accepts_49999_valid_guides_with_physical_trailers(remittance, fgts):
    payments = tuple(replace(fgts, payer_reference=str(number)) for number in range(1, 50000))

    result = generate(replace(remittance, payments=payments))

    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert len(records[2:-2]) == 99998
    assert records[2][122:142] == "1".ljust(20)
    assert records[-4][122:142] == "49999".ljust(20)
    assert records[-3][:16] == "1040001399998W19"
    assert records[-2][17:23] == "100000"
    assert records[-1][17:29] == "000001100002"


def test_caixa_fgts_limit_is_49999_guides_and_cancellation_is_refused(remittance, fgts):
    within_limit = (replace(fgts, barcode="", payer_reference="1"),) + (fgts,) * 49998
    result = generate(replace(remittance, payments=within_limit))
    assert [(error.field, error.reference) for error in result.errors] == [("barcode", "1")]
    result = generate(replace(remittance, payments=within_limit + (fgts,)))
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_concession_cancellation(
        replace(remittance, payments=(fgts,)), original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert [(error.field, error.reference) for error in result.errors] == [("payments", fgts.payer_reference)]


def test_caixa_judicial_deposit_writes_form_71_with_caixa_identifier(remittance, judicial_deposit):
    """Catches a judicial guide emitted as an ordinary bank-account credit."""
    result = generate(replace(remittance, payments=(judicial_deposit,)))

    assert result.errors == ()
    header, batch, detail_a, detail_b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(row) for row in (header, batch, detail_a, detail_b, subtotal, trailer)] == [240] * 6
    assert batch[:17] == "10400011C2071041 "
    assert detail_a[:43] == "1040001300001A000" + "000" + "000" + "00000" + " " + "0" * 12 + "  "
    assert detail_a[43:104] == "JUIZO FEDERAL".ljust(30) + "000028" + " " * 13 + "0" + "15122026BRL"
    assert detail_a[104:177] == "0" * 15 + "000000000012345" + " " * 12 + "01N1" + "15" + "00" + "0" * 23
    assert detail_a[177:217] == " " * 20 + "031234567890123456" + " " * 2
    assert detail_a[217:] == "00" + " " * 10 + "0" + " " * 10
    assert detail_b[:32] == "1040001300002B   100001234567890"
    assert detail_b[32:] == (
        "RUA DO FORO".ljust(30) + "123".ljust(5) + "SALA 5".ljust(15) + "ASA SUL".ljust(15)
        + "BRASILIA".ljust(20) + "70000" + "000" + "DF" + "15122026" + "0" * 75 + " " * 30
    )
    assert subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


def test_caixa_judicial_deposits_keep_physical_sequences_and_financial_total(remittance, judicial_deposit):
    second = replace(
        judicial_deposit, reference="29", amount=Decimal("1.01"), judicial_identifier="041234567890123456",
    )

    result = generate(replace(remittance, payments=(judicial_deposit, second)))

    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(row) for row in (header, batch, a1, b1, a2, b2, subtotal, trailer)] == [240] * 8
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert [row[73:79] for row in (a1, a2)] == ["000028", "000029"]
    assert a2[197:215] == second.judicial_identifier
    assert subtotal[17:41] == "000006000000000000012446"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("prefix", ["03", "04", "05", "07", "12"])
def test_caixa_judicial_deposit_accepts_each_documented_identifier_prefix(remittance, judicial_deposit, prefix):
    payment = replace(judicial_deposit, judicial_identifier=prefix + "1234567890123456")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    assert result.content.decode("ascii").split("\r\n")[2][197:215] == payment.judicial_identifier


def test_caixa_judicial_deposit_limit_is_49999_guides(remittance, judicial_deposit):
    within_limit = (replace(judicial_deposit, amount=Decimal("0")),) + (judicial_deposit,) * 49998
    result = generate(replace(remittance, payments=within_limit))
    assert [(error.field, error.reference) for error in result.errors] == [("amount", judicial_deposit.reference)]

    result = generate(replace(remittance, payments=(judicial_deposit,) * 50000))
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]


@pytest.mark.parametrize("changes,field", [
    ({"judicial_identifier": "03123456789012345"}, "judicial_identifier"),
    ({"judicial_identifier": "0312345678901234567"}, "judicial_identifier"),
    ({"judicial_identifier": "03ABCDEFGHIJKLMNO1"}, "judicial_identifier"),
    ({"judicial_identifier": "991234567890123456"}, "judicial_identifier"),
    ({"beneficiary": object()}, "beneficiary"),
    ({"beneficiary": IdentifiedParty("Juizo Federal", "123")}, "tax_id"),
    ({"address": None}, "address"),
    ({"address": pagfor.PostalAddress("Rua", "1", "Brasilia", "00000000", "DF")}, "postal_code"),
    ({"address": pagfor.PostalAddress("Rua", "1", "Brasilia", "70000000", "D1")}, "state"),
    ({"address": pagfor.PostalAddress("", "1", "Brasilia", "70000000", "DF")}, "street"),
    ({"payment_date": None}, "payment_date"),
    ({"amount": Decimal("0")}, "amount"),
    ({"amount": Decimal("1.001")}, "amount"),
    ({"reference": "0"}, "reference"),
    ({"reference": "1000000"}, "reference"),
    ({"reference": "ABC"}, "reference"),
])
def test_caixa_judicial_deposit_rejects_invalid_data_atomically(remittance, judicial_deposit, changes, field):
    invalid = replace(judicial_deposit, **{"reference": "29", **changes})

    result = generate(replace(remittance, payments=(judicial_deposit, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


def test_caixa_judicial_deposit_requires_an_exclusive_batch_and_refuses_all_cancellations(remittance, judicial_deposit):
    account, = remittance.payments
    judicial = replace(judicial_deposit, reference="29")
    for payments, expected_reference in (((judicial, account), account.reference), ((account, judicial), judicial.reference)):
        result = generate(replace(remittance, payments=payments))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", expected_reference)]

    remittance = replace(remittance, payments=(judicial_deposit,))
    for cancellation in (cancel_account, cancel_boleto, cancel_concession, cancel_tax):
        result = cancellation(remittance)
        assert result.content is None
        assert [error.field for error in result.errors] == ["payments"]
