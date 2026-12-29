from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
import pagfor.santander as santander
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    Cnab240Retention, DarfPayment, DarfSimplesPayment, DpvatPayment, FGTSPayment, GpsPayment, IdentifiedParty,
    IpvaPayment, LicensingPayment, PaymentRemittance, SantanderRetentionPayment,
)
from pagfor._cnab240 import _InvalidField
from pagfor._cnab240_fgts import _fgts_w1_segment


@pytest.fixture
def remittance():
    company = Company("Comércio CE", "01234567000189", BankAccount("033", "1234", "5", "318", "9"),
                      "00331234000000003984")
    beneficiary = Beneficiary("João", "01234567890", BankAccount("033", "123", "4", "4567", "8"))
    payment = AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "NF-a", "000")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,), False)


def generate(remittance):
    return pagfor.SantanderPagForGenerator().generate(remittance)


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


def test_santander_retention_writes_a_b_c_and_physical_trailers(remittance, retention):
    """Cobre o C genérico do ACBr após A/B sem somá-lo ao total financeiro."""
    payment, = remittance.payments

    result = generate(replace(remittance, payments=(SantanderRetentionPayment(payment, (retention,)),)))

    assert result.errors == ()
    _, batch, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2001031 "
    assert [record[8:14] for record in (a, b, c)] == ["00001A", "00002B", "00003C"]
    assert c == (
        "0330001300003C" + " " * 3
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
    assert subtotal[17:41] == "000005000000000000002513"
    assert trailer[17:29] == "000001000007"


def test_santander_retention_keeps_multiple_c_and_following_a_b_in_sequence(remittance, retention):
    """Cobre C repetido, próxima A/B e total financeiro sem as retenções."""
    payment, = remittance.payments
    first = SantanderRetentionPayment(payment, (retention, replace(retention, payment_account="CRED-002")))
    second = replace(payment, amount=Decimal("1.00"), reference="NF-b")

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in details] == [
        "00001A", "00002B", "00003C", "00004C", "00005A", "00006B",
    ]
    assert details[3][127:147] == "CRED-002".ljust(20)
    assert details[4][73:93] == "NF-b".ljust(20)
    assert subtotal[17:41] == "000008000000000000002613"
    assert trailer[17:29] == "000001000010"


def test_santander_retention_accepts_the_existing_configurable_b_before_c(remittance, retention):
    """Cobre a composição explícita B/C sem uma segunda serialização do pagamento."""
    payment, = remittance.payments
    conventional_b = pagfor.SantanderConventionalSegmentB(
        "01234567890", pagfor.PostalAddress("Rua A", "12", "São Paulo", "01310100", "SP"),
    )
    wrapped = SantanderRetentionPayment(
        pagfor.SantanderConventionalSegmentBPayment(payment, (conventional_b,)), (retention,),
    )

    result = generate(replace(remittance, payments=(wrapped,)))

    assert result.errors == ()
    _, _, a, b, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in (a, b, c)] == ["00001A", "00002B", "00003C"]
    assert c[127:147] == "CRED-001".ljust(20)
    assert subtotal[17:41] == "000005000000000000002513"
    assert trailer[17:29] == "000001000007"


@pytest.mark.parametrize(("wrapped", "field", "reference"), [
    (lambda payment, retention: SantanderRetentionPayment(payment, ()), "retentions", "NF-a"),
    (lambda _payment, retention: SantanderRetentionPayment(object(), (retention,)), "payment", None),
    (
        lambda payment, retention: SantanderRetentionPayment(
            payment, (replace(retention, income_tax=Decimal("0.001")),),
        ),
        "retention.income_tax", "NF-a",
    ),
    (lambda payment, _retention: SantanderRetentionPayment(payment, (object(),)), "retentions", "NF-a"),
])
def test_santander_retention_rejects_invalid_wrapper_atomically(remittance, retention, wrapped, field, reference):
    """Cobre validação integral do wrapper sem devolver bytes parciais."""
    payment, = remittance.payments

    result = generate(replace(remittance, payments=(wrapped(payment, retention),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


@pytest.mark.parametrize(("account_changes", "field"), [
    ({"account_type": "02", "payment_account_number": "0" * 20}, "account_type"),
    ({"account_type": "03"}, "account_type"),
    ({"payment_account_number": "0" * 20}, "payment_account_number"),
])
def test_santander_retention_rejects_unsupported_credit_accounts(remittance, retention, account_changes, field):
    """Cobre a separação entre C de retenção e C de conta de pagamento."""
    payment, = remittance.payments
    account = replace(payment.beneficiary.bank_account, **account_changes)
    invalid = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))

    result = generate(replace(remittance, payments=(SantanderRetentionPayment(invalid, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, payment.reference)]


def test_santander_retention_rejects_pix_maintenance_and_mixed_lot(remittance, retention):
    """Cobre modalidades que não têm contrato de retenção C no Santander."""
    payment, = remittance.payments
    wrapped = SantanderRetentionPayment(payment, (retention,))
    pix = pagfor.PixTransferPayment(payment.beneficiary, payment.payment_date, payment.amount, "PIX-C", "chave@empresa.com")
    scheduled = pagfor.SantanderScheduleInstruction(wrapped, "RET-C-001", "block")

    pix_wrapper = generate(replace(remittance, payments=(SantanderRetentionPayment(pix, (retention,)),)))
    maintenance = generate(replace(remittance, payments=(scheduled,)))
    mixed = generate(replace(remittance, payments=(wrapped, pix)))

    assert [(error.field, error.reference) for error in pix_wrapper.errors] == [("payment", pix.reference)]
    assert [(error.field, error.reference) for error in maintenance.errors] == [("original_payment", payment.reference)]
    assert [(error.field, error.reference) for error in mixed.errors] == [("payments", pix.reference)]


def test_santander_retention_checks_physical_limit_before_formatting(remittance, retention, monkeypatch):
    """Cobre o limite A/B/C antes da formatação do cabeçalho Santander."""
    payment, = remittance.payments

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(santander, "_MAX_ACCOUNT_DETAIL_RECORDS", 2)
    monkeypatch.setattr(santander, "_company_fields", unexpected_company_fields)
    result = generate(replace(remittance, payments=(SantanderRetentionPayment(payment, (retention,)),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", payment.reference)]


def generate_payroll(remittance):
    return pagfor.SantanderPagForGenerator().generate_payroll(remittance)


def test_payroll_credit_history_per_employee(remittance):
    first = payroll_payment(remittance, reference="SALARIO")
    second = payroll_payment(remittance, reference="FERIAS")
    third = payroll_payment(remittance, reference="PADRAO")
    batch = replace(remittance, payments=(first, second, third))
    generator = pagfor.SantanderPagForGenerator()
    result = generator.generate_payroll(batch, credit_history_codes={"SALARIO": "2007", "FERIAS": "0087"})
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [rows[index][225:230] for index in (3, 5, 7)] == ["02007", "00087", "00000"]
    assert generator.generate_payroll(batch).content == generator.generate_payroll(batch, credit_history_codes={}).content


@pytest.mark.parametrize("histories", [{"AUSENTE": "2007"}, {"SALARIO": "abc"}, {"SALARIO": "123456"}, []])
def test_payroll_credit_history_rejects_unusable_values(remittance, histories):
    payment = payroll_payment(remittance, reference="SALARIO")
    result = pagfor.SantanderPagForGenerator().generate_payroll(
        replace(remittance, payments=(payment,)), credit_history_codes=histories)
    assert result.errors and not result.content


def test_payroll_credit_history_rejects_ambiguous_reference(remittance):
    first = payroll_payment(remittance, reference="IGUAL")
    second = payroll_payment(remittance, reference="IGUAL ")
    result = pagfor.SantanderPagForGenerator().generate_payroll(
        replace(remittance, payments=(first, second)), credit_history_codes={"IGUAL": "2007"})
    assert result.errors and not result.content


def payroll_payment(remittance, *, account_type=None, reference="FOLHA-01"):
    original, = remittance.payments
    account = replace(original.beneficiary.bank_account, account_type=account_type)
    beneficiary = replace(original.beneficiary, tax_id="52998224725", bank_account=account)
    return replace(original, beneficiary=beneficiary, reference=reference)


@pytest.mark.parametrize(("action", "movement", "account_type"), [
    ("block", "510", None), ("unblock", "511", "03"),
    ("cancel", "999", None), ("cancel", "999", "03"),
])
def test_payroll_schedule_maintenance_preserves_payment_and_history(remittance, action, movement, account_type):
    payment = payroll_payment(remittance, account_type=account_type)
    original = replace(remittance, payments=(payment,))
    instruction = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", action)
    generator = pagfor.SantanderPagForGenerator()
    included = generator.generate_payroll(original, credit_history_codes={payment.reference: "2007"})
    result = generator.generate_payroll_maintenance(
        replace(original, payments=(instruction,)), credit_history_codes={payment.reference: "2007"})
    assert not result.errors
    before, after = included.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert after[1] == before[1]
    assert after[2][14:17] == movement
    assert after[2][134:154] == "BANCO-123".ljust(20)
    assert after[2][:14] == before[2][:14] and after[2][17:134] == before[2][17:134]
    assert after[2][154:] == before[2][154:]
    assert after[3:] == before[3:]


def test_payroll_maintenance_rejects_missing_or_duplicate_bank_number_atomically(remittance):
    payment = payroll_payment(remittance)
    generator = pagfor.SantanderPagForGenerator()
    missing = pagfor.SantanderScheduleInstruction(payment, "", "block")
    duplicate = pagfor.SantanderScheduleInstruction(payment, "BANCO-123", "block")
    for instructions in ((missing,), (duplicate, duplicate), (payment,)):
        result = generator.generate_payroll_maintenance(replace(remittance, payments=instructions))
        assert result.errors and not result.content


def test_payroll_cancellation_multibatch_preserves_value_and_rejects_duplicate_number(remittance):
    generator = pagfor.SantanderPagForGenerator()
    current = payroll_payment(remittance, reference="CORRENTE")
    savings = payroll_payment(remittance, reference="POUPANCA", account_type="03")
    first = replace(remittance, payments=(pagfor.SantanderScheduleInstruction(current, "BANCO-1", "cancel"),))
    second = replace(remittance, payments=(pagfor.SantanderScheduleInstruction(savings, "BANCO-2", "cancel"),))
    result = generator.generate_payroll_maintenance_batches((first, second))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[14:17] for row in rows if row[7] == "3" and row[13] == "A"] == ["999", "999"]
    assert [row[23:41] for row in rows if row[7] == "5"] == [f"{int(current.amount * 100):018d}",
                                                                f"{int(savings.amount * 100):018d}"]
    duplicate = replace(second, payments=(replace(second.payments[0], our_number="BANCO-1"),))
    result = generator.generate_payroll_maintenance_batches((first, duplicate))
    assert result.errors and result.content is None


@pytest.fixture
def gps():
    return GpsPayment(
        "2100", "CNPJ", "11222333000181", "Comércio CE", "122026",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 15),
        "GPS-01", "NOSSO-GPS",
    )


@pytest.fixture
def darf():
    return DarfPayment(
        "0561", "01234567890", "Ana", date(2026, 11, 1), "12345678901234567",
        Decimal("100"), Decimal("2.50"), Decimal("0.75"), date(2026, 12, 15),
        date(2026, 12, 15), "DARF-01", "NOSSO-DARF",
    )


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        "01234567890", "Ana", date(2026, 11, 1), Decimal("1000"), Decimal("6"),
        Decimal("60"), Decimal("0"), Decimal("0"), date(2026, 12, 15), "SIMPLES-01", "NOSSO-SIMPLES",
    )


@pytest.fixture
def ipva():
    return IpvaPayment(
        "", "52998224725", "Ana", "2026", "123456789", "PR", "12345", "ABC1234", "3", "",
        Decimal("102.50"), date(2026, 12, 15), "IPVA-01", "",
    )


@pytest.fixture
def dpvat():
    return DpvatPayment(
        "", "52998224725", "Ana", "2026", "123456789", "SP", "12345", "ABC1234", "",
        Decimal("59.75"), date(2026, 12, 15), "DPVAT-01", "",
    )


@pytest.fixture
def licensing():
    return LicensingPayment(
        "", "52998224725", "Ana", "2026", "123456789", "SP", "12345", "ABC1234", "2", "",
        Decimal("60.25"), date(2026, 12, 15), "LIC-01", "",
    )


@pytest.mark.parametrize("tax_id,kind,document", [
    ("52998224725", "01", "00052998224725"),
    ("11222333000181", "02", "11222333000181"),
])
def test_santander_ipva_writes_n3_form_25_v010(remittance, ipva, tax_id, kind, document):
    payment = replace(ipva, taxpayer_tax_id=tax_id)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == "03300011C2225010 "
    assert n[:17] == "0330001300001N000"
    assert n[17:57] == "IPVA-01".ljust(20) + " " * 20
    assert n[57:110] == "ANA".ljust(30) + "15122026" + "000000000010250"
    assert n[110:230] == (
        "000000" + kind + document + "25" + "2026" + "123456789" + "PR" + "12345" + "ABC1234" + "3"
        + "0" * 12 + " " * 56
    )
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000010250"
    assert trailer[17:29] == "000001000005"


def test_santander_ipva_uses_new_renavam_and_accumulates_the_lot(remittance, ipva):
    first = replace(ipva, renavam="", new_renavam="12345678901")
    second = replace(ipva, payer_reference="IPVA-02", renavam="987654321", amount=Decimal("0.75"))
    third = replace(ipva, payer_reference="IPVA-03", new_renavam="012345678901", amount=Decimal("0.25"))

    result = generate(replace(remittance, payments=(first, second, third)))

    assert result.errors == ()
    _, batch, n1, n2, n3, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, n1, n2, n3, subtotal, trailer))
    assert batch[:17] == "03300011C2225010 "
    assert n1[8:17] == "00001N000" and n1[138:147] == "0" * 9 and n1[162:174] == "012345678901"
    assert n2[8:17] == "00002N000" and n2[138:147] == "987654321" and n2[162:174] == "0" * 12
    assert n3[8:17] == "00003N000" and n3[138:147] == "123456789" and n3[162:174] == "012345678901"
    assert subtotal[17:41] == "000005000000000000010350"
    assert trailer[17:29] == "000001000007"


@pytest.mark.parametrize("changes,field", [
    ({"revenue_code": "1234"}, "revenue_code"),
    ({"taxpayer_tax_id": "52998224724"}, "taxpayer_tax_id"),
    ({"taxpayer_tax_id": "11222333000180"}, "taxpayer_tax_id"),
    ({"renavam": "12345"}, "renavam"),
    ({"renavam": "", "new_renavam": "1234567890"}, "new_renavam"),
    ({"renavam": "", "new_renavam": "123456789012"}, "new_renavam"),
    ({"renavam": "", "new_renavam": ""}, "renavam"),
    ({"renavam": "000000000"}, "renavam"),
    ({"state": "CE"}, "state"),
    ({"municipality": "00000"}, "municipality"),
    ({"plate": "ABC1D23"}, "plate"),
    ({"payment_option": "9"}, "payment_option"),
    ({"amount": Decimal("0")}, "amount"),
    ({"amount": Decimal("1.001")}, "amount"),
    ({"our_number": "RET-IPVA"}, "our_number"),
    ({"due_date": date(2026, 12, 15)}, "due_date"),
    ({"discount": Decimal("0.01")}, "discount"),
])
def test_santander_ipva_rejects_invalid_second_guide_atomically(remittance, ipva, changes, field):
    invalid = replace(ipva, payer_reference="IPVA-INVALID", **changes)

    result = generate(replace(remittance, payments=(ipva, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "IPVA-INVALID")]


def test_santander_ipva_rejects_other_vehicle_guides(remittance, ipva):
    dpvat = DpvatPayment("", "52998224725", "Ana", "2026", "123456789", "SP", "12345", "ABC1234",
                          "", Decimal("1"), date(2026, 12, 15), "DPVAT-01", "")
    licensing = LicensingPayment("", "52998224725", "Ana", "2026", "123456789", "MG", "12345", "ABC1234",
                                 "", "", Decimal("1"), date(2026, 12, 15), "LIC-01", "")
    for entries, field, reference in (
        ((ipva, dpvat), "payments", "DPVAT-01"),
        ((dpvat, ipva), "payments", "IPVA-01"),
        ((ipva, licensing), "payments", "LIC-01"),
    ):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


@pytest.mark.parametrize("state,tax_id,kind,document", [
    ("SP", "52998224725", "01", "00052998224725"),
    ("MG", "11222333000181", "02", "11222333000181"),
])
def test_santander_dpvat_writes_n4_form_27_v010(remittance, dpvat, state, tax_id, kind, document):
    payment = replace(dpvat, state=state, taxpayer_tax_id=tax_id)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == "03300011C2227010 "
    assert n[:17] == "0330001300001N000"
    assert n[17:57] == "DPVAT-01".ljust(20) + " " * 20
    assert n[57:110] == "ANA".ljust(30) + "15122026" + "000000000005975"
    assert n[110:230] == (
        "000000" + kind + document + "27" + "2026" + "123456789" + state + "12345" + "ABC1234" + "5"
        + "0" * 12 + " " * 56
    )
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000005975"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("state,payment_option,withdrawal_option,serialized_option,tax_id,kind,document", [
    ("SP", "", "2", "5", "52998224725", "01", "00052998224725"),
    ("MG", "5", "0", "5", "11222333000181", "02", "11222333000181"),
    ("PR", "2", "0", "2", "52998224725", "01", "00052998224725"),
])
def test_santander_licensing_writes_n5_form_26_v010(
    remittance, licensing, state, payment_option, withdrawal_option, serialized_option, tax_id, kind, document,
):
    payment = replace(
        licensing,
        state=state,
        payment_option=payment_option,
        withdrawal_option=withdrawal_option,
        taxpayer_tax_id=tax_id,
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == "03300011C2226010 "
    assert n[:17] == "0330001300001N000"
    assert n[17:57] == "LIC-01".ljust(20) + " " * 20
    assert n[57:110] == "ANA".ljust(30) + "15122026" + "000000000006025"
    assert n[110:230] == (
        "000000" + kind + document + "26" + "2026" + "123456789" + state + "12345" + "ABC1234"
        + serialized_option + withdrawal_option + "0" * 12 + " " * 55
    )
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003000000000000006025"
    assert trailer[17:29] == "000001000005"


def test_santander_dpvat_uses_new_renavam_and_totalizes_its_lot(remittance, dpvat):
    first = replace(dpvat, renavam="", new_renavam="12345678901")
    second = replace(dpvat, payer_reference="DPVAT-02", amount=Decimal("0.25"))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, batch, n1, n2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, n1, n2, subtotal, trailer))
    assert batch[:17] == "03300011C2227010 "
    assert n1[8:17] == "00001N000" and n1[138:147] == "0" * 9 and n1[162:174] == "012345678901"
    assert n2[8:17] == "00002N000" and n2[138:147] == "123456789" and n2[162:174] == "0" * 12
    assert subtotal[17:41] == "000004000000000000006000"
    assert trailer[17:29] == "000001000006"


def test_santander_licensing_writes_crlv_before_new_renavam(remittance, licensing):
    payment = replace(
        licensing,
        state="PR",
        payment_option="1",
        withdrawal_option="0",
        renavam="",
        new_renavam="12345678901",
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    n = result.content.decode("ascii").split("\r\n")[2]
    assert n[138:147] == "0" * 9
    assert n[161] == "1"
    assert n[162] == "0"
    assert n[163:175] == "012345678901"
    assert n[175:230] == " " * 55


def test_santander_dpvat_rejects_pr_second_guide_atomically(remittance, dpvat):
    invalid = replace(dpvat, state="PR", payer_reference="DPVAT-PR")

    result = generate(replace(remittance, payments=(dpvat, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("state", "DPVAT-PR")]


@pytest.mark.parametrize("option", ["3", "4"])
def test_santander_dpvat_pr_writes_explicit_option(remittance, dpvat, option):
    """A opção contratada deve chegar à posição 162 sem alterar valor ou identificadores."""
    payment = replace(dpvat, state="PR")
    wrapped = pagfor.SantanderDpvatPayment(payment, payment_option=option)
    result = generate(replace(remittance, payments=(wrapped,)))
    assert result.errors == ()
    header, batch, detail, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert batch[:17] == "03300011C2227010 "
    assert detail[:17] == "0330001300001N000"
    assert detail[110:134] == "000000010005299822472527"
    assert detail[134:162] == "2026123456789PR12345ABC1234" + option
    assert detail[162:174] == "0" * 12
    assert subtotal[17:41] == "000003000000000000005975"


@pytest.mark.parametrize("option", ["", "1", "2", "5", "9", None, 3])
def test_santander_dpvat_pr_rejects_invalid_explicit_option_atomically(remittance, dpvat, option):
    first = dpvat
    second = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR", renavam="987654321", payer_reference="PR-2"), option)
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payment_option", "PR-2")


def test_santander_dpvat_pr_plain_still_rejects_missing_option(remittance, dpvat):
    result = generate(replace(remittance, payments=(replace(dpvat, state="PR"),)))
    assert result.content is None and result.errors[0].field in ("state", "payment_option")


@pytest.mark.parametrize("state", ["SP", "MG"])
def test_santander_dpvat_pr_wrapper_does_not_override_other_states(remittance, dpvat, state):
    payment = replace(dpvat, state=state)
    result = generate(replace(remittance, payments=(pagfor.SantanderDpvatPayment(payment, "3"),)))
    assert result.content is None and result.errors[0].field == "payment_option"
    plain = generate(replace(remittance, payments=(payment,)))
    assert plain.errors == () and plain.content.decode("ascii").splitlines()[2][161] == "5"


@pytest.mark.parametrize("reverse", [False, True])
def test_santander_dpvat_pr_and_sp_mix_without_losing_option(remittance, dpvat, reverse):
    sp = replace(dpvat, state="SP")
    pr = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR", renavam="987654321", payer_reference="PR-2"), "3")
    payments = (pr, sp) if reverse else (sp, pr)
    result = generate(replace(remittance, payments=payments))
    assert result.errors == ()
    _, batch, first, second, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2227010 "
    assert [first[161], second[161]] == (["3", "5"] if reverse else ["5", "3"])
    assert subtotal[17:41] == "000004000000000000011950"


def test_santander_dpvat_pr_duplicate_renavam_rejected_across_wrapper(remittance, dpvat):
    sp = replace(dpvat, state="SP")
    pr = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR", payer_reference="PR-DUP"), "4")
    result = generate(replace(remittance, payments=(sp, pr)))
    assert result.content is None and (result.errors[0].field, result.errors[0].reference) == ("payments", "PR-DUP")


@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511")])
def test_santander_dpvat_pr_schedule_preserves_explicit_option(remittance, dpvat, action, movement):
    wrapped = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR"), "4")
    source = generate(replace(remittance, payments=(wrapped,))).content.decode("ascii").splitlines()
    instruction = pagfor.SantanderTaxScheduleInstruction(wrapped, "RET-PR", action)
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][:17] == "03300011C2227010 "
    assert rows[2] == source[2][:14] + movement + source[2][17:37] + "RET-PR".ljust(20) + source[2][57:]
    assert rows[2][161] == "4" and rows[3:] == source[3:]


def test_santander_dpvat_pr_wrapper_rejected_in_other_bank(remittance, dpvat):
    wrapped = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR"), "3")
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, bank_code="104"))
    result = pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T")).generate(
        replace(remittance, company=company, payments=(wrapped,), test_mode=True)
    )
    assert result.content is None and result.errors


def test_santander_dpvat_pr_wrapper_respects_physical_limit(remittance, dpvat):
    wrapped = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR"), "3")
    result = generate(replace(remittance, payments=(wrapped,) * 100000))
    assert result.content is None and result.errors[0].field == "payments"


def test_santander_dpvat_pr_wrapper_supports_multibatch(remittance, dpvat, ipva):
    pr = pagfor.SantanderDpvatPayment(replace(dpvat, state="PR"), "4")
    dpvat_lot = replace(remittance, payments=(pr,))
    ipva_lot = replace(remittance, payments=(ipva,))
    result = pagfor.SantanderPagForGenerator().generate_batches((dpvat_lot, ipva_lot))
    assert result.errors == ()
    records = result.content.decode("ascii").splitlines()
    assert records[1][:17] == "03300011C2227010 "
    assert records[2][8:17] == "00001N000" and records[2][161] == "4"
    assert records[4][:17] == "03300021C2225010 "
    assert records[-1][17:29] == "000002000008"


def test_santander_licensing_rejects_sp_mail_withdrawal_without_fee_data(remittance, licensing):
    payment = replace(licensing, withdrawal_option="1")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("withdrawal_option", "LIC-01")
    assert "taxa de expedição" in error.message


def test_santander_licensing_mail_total_contains_shipping_fee(remittance, licensing):
    wrapper = getattr(pagfor, "SantanderLicensingPayment", None)
    assert wrapper is not None, "O perfil Santander de licenciamento com taxa deve existir."
    payment = wrapper(replace(licensing, withdrawal_option="1"), Decimal("12.50"))
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, batch, n, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2226010 "
    assert n[95:110] == "000000000007275" and n[161:163] == "51"
    assert subtotal[17:41] == "000003000000000000007275"


@pytest.mark.parametrize("fee", [Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("0.001"), "1.00"])
def test_santander_licensing_mail_rejects_invalid_shipping_fee(remittance, licensing, fee):
    payment = pagfor.SantanderLicensingPayment(replace(licensing, withdrawal_option="1"), fee)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("shipping_fee", "LIC-01")


@pytest.mark.parametrize("state,withdrawal", [("SP", "2"), ("MG", "0"), ("PR", "0")])
def test_santander_licensing_shipping_only_applies_to_sp_postal_delivery(remittance, licensing, state, withdrawal):
    guide = replace(licensing, state=state, withdrawal_option=withdrawal, payment_option="1" if state == "PR" else "")
    result = generate(replace(remittance, payments=(pagfor.SantanderLicensingPayment(guide, Decimal("1")),)))
    assert result.content is None
    assert result.errors[0].field == "withdrawal_option"


def test_santander_licensing_mail_rejects_total_overflow(remittance, licensing):
    guide = replace(licensing, withdrawal_option="1", amount=Decimal("9999999999999.99"))
    result = generate(replace(remittance, payments=(pagfor.SantanderLicensingPayment(guide, Decimal("0.01")),)))
    assert result.content is None
    assert result.errors[0].field == "amount"


@pytest.mark.parametrize("action,movement", [("block", "510"), ("unblock", "511")])
def test_santander_licensing_mail_schedule_preserves_total(remittance, licensing, action, movement):
    guide = replace(licensing, withdrawal_option="1")
    payment = pagfor.SantanderLicensingPayment(guide, Decimal("12.50"))
    instruction = pagfor.SantanderTaxScheduleInstruction(payment, "RET-LIC", action)
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.errors == ()
    _, _, n, subtotal, _ = result.content.decode("ascii").splitlines()
    assert n[14:17] == movement and n[37:57] == "RET-LIC".ljust(20)
    assert n[95:110] == "000000000007275" and n[161:163] == "51"
    assert subtotal[17:41] == "000003000000000000007275"


@pytest.mark.parametrize("reverse", [False, True])
def test_santander_licensing_mixed_with_and_without_shipping(remittance, licensing, reverse):
    first = pagfor.SantanderLicensingPayment(replace(licensing, withdrawal_option="1"), Decimal("12.50"))
    second = replace(licensing, renavam="123456780", payer_reference="LIC-02")
    payments = (second, first) if reverse else (first, second)
    result = generate(replace(remittance, payments=payments))
    assert result.errors == ()
    _, _, n1, n2, subtotal, _ = result.content.decode("ascii").splitlines()
    values = (n1[95:110], n2[95:110])
    assert values == (("000000000006025", "000000000007275") if reverse else ("000000000007275", "000000000006025"))
    assert subtotal[17:41] == "000004000000000000013300"


def test_santander_licensing_shipping_duplicate_renavam_is_rejected(remittance, licensing):
    first = pagfor.SantanderLicensingPayment(replace(licensing, withdrawal_option="1"), Decimal("12.50"))
    second = replace(licensing, payer_reference="LIC-02")
    result = generate(replace(remittance, payments=(first, second)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", "LIC-02")


@pytest.mark.parametrize("fixture_name,guide", [
    ("dpvat", "DPVAT"),
    ("licensing", "licenciamento"),
])
def test_santander_vehicle_taxpayer_error_names_its_guide(remittance, request, fixture_name, guide):
    payment = replace(request.getfixturevalue(fixture_name), taxpayer_tax_id="52998224724")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    error, = result.errors
    assert error.field == "taxpayer_tax_id"
    assert guide in error.message


@pytest.mark.parametrize("fixture_name,first_changes,second_changes,reference", [
    (
        "dpvat",
        {"renavam": "", "new_renavam": "12345678901"},
        {"renavam": "", "new_renavam": "012345678901", "payer_reference": "DPVAT-DUP"},
        "DPVAT-DUP",
    ),
    (
        "licensing",
        {"renavam": "123456789", "exercise": "2026"},
        {"renavam": "123456789", "exercise": "2027", "payer_reference": "LIC-DUP"},
        "LIC-DUP",
    ),
])
def test_santander_vehicle_tax_rejects_duplicate_normalized_renavam_before_serializing(
    remittance, request, fixture_name, first_changes, second_changes, reference,
):
    payment = request.getfixturevalue(fixture_name)
    first = replace(payment, **first_changes)
    second = replace(payment, **second_changes)

    result = generate(replace(remittance, payments=(first, second)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


@pytest.mark.parametrize("fixture_name,changes,start,end", [
    ("dpvat", {"renavam": "", "new_renavam": "012345678901"}, 162, 174),
    ("licensing", {"renavam": "", "new_renavam": "012345678901"}, 163, 175),
])
def test_santander_vehicle_accepts_physical_new_renavam_with_leading_zero(
    remittance, request, fixture_name, changes, start, end,
):
    payment = replace(request.getfixturevalue(fixture_name), **changes)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    assert result.content.decode("ascii").split("\r\n")[2][start:end] == "012345678901"


@pytest.mark.parametrize("changes,field", [
    ({"revenue_code": "1234"}, "revenue_code"),
    ({"taxpayer_tax_id": "52998224724"}, "taxpayer_tax_id"),
    ({"renavam": "", "new_renavam": ""}, "renavam"),
    ({"state": "CE"}, "state"),
    ({"municipality": "00000"}, "municipality"),
    ({"plate": "ABC1D23"}, "plate"),
    ({"state": "SP", "payment_option": "1"}, "payment_option"),
    ({"state": "SP", "withdrawal_option": "0"}, "withdrawal_option"),
    ({"state": "SP", "withdrawal_option": "1"}, "withdrawal_option"),
    ({"state": "MG", "withdrawal_option": "1"}, "withdrawal_option"),
    ({"state": "PR", "payment_option": ""}, "payment_option"),
    ({"state": "PR", "payment_option": "1", "withdrawal_option": "1"}, "withdrawal_option"),
    ({"due_date": date(2026, 12, 15)}, "due_date"),
    ({"amount": Decimal("0")}, "amount"),
    ({"our_number": "RET-LIC"}, "our_number"),
])
def test_santander_licensing_rejects_invalid_second_guide_atomically(remittance, licensing, changes, field):
    invalid = replace(licensing, payer_reference="LIC-INVALID", **changes)

    result = generate(replace(remittance, payments=(licensing, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "LIC-INVALID")]


@pytest.mark.parametrize("fixture_name,action,movement,number,form", [
    ("ipva", "block", "510", "RET-IPVA-B", "25"),
    ("ipva", "unblock", "511", "RET-IPVA-U", "25"),
    ("dpvat", "block", "510", "RET-DPVAT-B", "27"),
    ("dpvat", "unblock", "511", "RET-DPVAT-U", "27"),
    ("licensing", "block", "510", "RET-LIC-B", "26"),
    ("licensing", "unblock", "511", "RET-LIC-U", "26"),
    ("ipva", "cancel", "999", "RET-IPVA-C", "25"),
    ("dpvat", "cancel", "999", "RET-DPVAT-C", "27"),
    ("licensing", "cancel", "999", "RET-LIC-C", "26"),
])
def test_santander_vehicle_tax_schedule_preserves_original_guide_and_financial_total(
    remittance, request, fixture_name, action, movement, number, form,
):
    original_payment = replace(request.getfixturevalue(fixture_name), our_number="")
    original = generate(replace(remittance, payments=(original_payment,))).content.decode("ascii").splitlines()
    instruction = pagfor.SantanderTaxScheduleInstruction(original_payment, number, action)

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 5 and all(len(row) == 240 for row in rows)
    assert rows[:2] == original[:2]
    assert rows[1][:17] == f"03300011C22{form}010 "
    assert rows[2] == original[2][:14] + movement + original[2][17:37] + number.ljust(20) + original[2][57:]
    assert rows[3:] == original[3:]


def test_santander_vehicle_tax_schedule_rejects_mixed_guides_and_inclusions(remittance, ipva, dpvat, licensing):
    ipva_maintenance = pagfor.SantanderTaxScheduleInstruction(ipva, "RET-IPVA", "block")
    dpvat_maintenance = pagfor.SantanderTaxScheduleInstruction(dpvat, "RET-DPVAT", "block")
    licensing_maintenance = pagfor.SantanderTaxScheduleInstruction(licensing, "RET-LIC", "block")
    for entries, field, reference in (
        ((dpvat, ipva), "payments", "IPVA-01"),
        ((licensing, dpvat), "payments", "DPVAT-01"),
        ((ipva_maintenance, dpvat_maintenance), "payments", "DPVAT-01"),
        ((ipva_maintenance, licensing_maintenance), "payments", "LIC-01"),
        ((ipva_maintenance, ipva), "payments", None),
    ):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_santander_vehicle_tax_schedule_requires_unique_returned_bank_number(remittance, ipva):
    first = replace(ipva, our_number="")
    second = replace(first, payer_reference="IPVA-02", renavam="987654321")
    entries = (
        pagfor.SantanderTaxScheduleInstruction(first, "RET-IPVA", "block"),
        pagfor.SantanderTaxScheduleInstruction(second, "RET-IPVA", "unblock"),
    )

    result = generate(replace(remittance, payments=entries))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("our_number", "IPVA-02")]


@pytest.mark.parametrize("payment,form,total,reference,number,tail", [
    (
        "gps", "17", "000000000000010200", "GPS-01", "NOSSO-GPS",
        "2100  " "01" "11222333000181" "17" "122026"
        "000000000010025" "000000000000075" "000000000000100" + " " * 45,
    ),
    (
        "darf", "16", "000000000000010325", "DARF-01", "NOSSO-DARF",
        "0561  " "02" "00001234567890" "16" "01112026" "12345678901234567"
        "000000000010000" "000000000000250" "000000000000075" "15122026" + " " * 18,
    ),
    (
        "darf_simples", "18", "000000000000006000", "SIMPLES-01", "NOSSO-SIMPLES",
        "6106  " "02" "00001234567890" "18" "01112026" "000000000100000" "0000600"
        "000000000006000" "000000000000000" "000000000000000" + " " * 21,
    ),
])
def test_santander_federal_taxes_write_n1_n2_or_acbr_n3_and_tax_batch(
        remittance, request, payment, form, total, reference, number, tail):
    result = generate(replace(remittance, payments=(request.getfixturevalue(payment),)))

    assert result.errors == ()
    header, batch, n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(row) == 240 for row in (header, batch, n, subtotal, trailer))
    assert header[163:171] == "06001600"
    assert batch[:17] == f"03300011C22{form}030 "
    assert n[:17] == "0330001300001N000"
    assert n[17:57] == reference.ljust(20) + number.ljust(20)
    assert n[110:230] == tail
    assert n[230:] == " " * 10
    assert subtotal[17:41] == "000003" + total
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("payments,reference", [
    (("gps", "darf"), "DARF-01"),
    (("darf_simples", "gps"), "GPS-01"),
    (("darf", "darf_simples"), "SIMPLES-01"),
])
def test_santander_federal_taxes_reject_mixed_tax_forms_atomically(remittance, request, payments, reference):
    result = generate(replace(remittance, payments=tuple(request.getfixturevalue(name) for name in payments)))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", reference)


def test_santander_gps_accepts_valid_cpf(remittance, gps):
    result = generate(replace(
        remittance,
        payments=(replace(gps, contributor_type="CPF", contributor_id="52998224725"),),
    ))

    assert result.errors == ()
    n = result.content.decode("ascii").split("\r\n")[2]
    assert n[116:132] == "0200052998224725"


@pytest.mark.parametrize("contributor_type,contributor_id,field", [
    ("CNPJ", "1", "contributor_id"),
    ("CNPJ", "00000000000000", "contributor_id"),
    ("CNPJ", "11222333000180", "contributor_id"),
    ("CPF", "52998224725123", "contributor_id"),
    ("CPF", "00000000000", "contributor_id"),
    ("CPF", "52998224724", "contributor_id"),
    ("NIT_PIS_PASEP", "12345678901", "contributor_type"),
])
def test_santander_gps_rejects_invalid_or_unsupported_contributor(remittance, gps, contributor_type, contributor_id, field):
    result = generate(replace(
        remittance,
        payments=(replace(gps, contributor_type=contributor_type, contributor_id=contributor_id),),
    ))

    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "GPS-01")


def test_santander_acbr_darf_simples_uses_cnpj_and_totalizes_multiple_n3(remittance, darf_simples):
    second = replace(
        darf_simples, taxpayer_tax_id="01234567000189", payer_reference="SIMPLES-02", our_number="RET-02",
        gross_revenue=Decimal("0.01"), percentage=Decimal("0.01"), principal_amount=Decimal("1.23"),
        penalty_amount=Decimal("0.45"), interest_amount=Decimal("0.67"),
    )

    result = generate(replace(remittance, payments=(darf_simples, second)))

    assert result.errors == ()
    _, batch, first, second_n, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2218030 "
    assert first[8:17] == "00001N000" and second_n[8:17] == "00002N000"
    assert second_n[17:57] == "SIMPLES-02".ljust(20) + "RET-02".ljust(20)
    assert second_n[110:230] == (
        "6106  " "01" "01234567000189" "18" "01112026" "000000000000001" "0000001"
        "000000000000123" "000000000000045" "000000000000067" + " " * 21
    )
    assert subtotal[17:41] == "000004000000000000006235"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"taxpayer_tax_id": "012.345.678-90"}, "taxpayer_tax_id"),
    ({"gross_revenue": Decimal("-0.01")}, "gross_revenue"),
    ({"percentage": Decimal("0.001")}, "percentage"),
    ({"principal_amount": Decimal("0")}, "principal_amount"),
    ({"due_date": date(2026, 12, 20)}, "due_date"),
])
def test_santander_acbr_darf_simples_rejects_invalid_second_guide_atomically(
        remittance, darf_simples, changes, field):
    invalid = replace(darf_simples, payer_reference="SIMPLES-INVALID", **changes)

    result = generate(replace(remittance, payments=(darf_simples, invalid)))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "SIMPLES-INVALID")


@pytest.mark.parametrize("payment,action,movement,number,total", [
    ("gps", "block", "510", "RET-GPS", "000000000000010200"),
    ("darf", "unblock", "511", "RET-DARF", "000000000000010325"),
    ("gps", "cancel", "999", "RET-GPS-C", "000000000000010200"),
    ("darf", "cancel", "999", "RET-DARF-C", "000000000000010325"),
])
def test_tax_schedule_preserves_original_guide_and_financial_total(
    remittance, request, payment, action, movement, number, total,
):
    original_payment = replace(request.getfixturevalue(payment), our_number="")
    original = generate(replace(remittance, payments=(original_payment,))).content.decode("ascii").splitlines()
    instruction = pagfor.SantanderTaxScheduleInstruction(original_payment, number, action)

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 5 and all(len(row) == 240 for row in rows)
    assert rows[:2] == original[:2] and rows[3:] == original[3:]
    assert rows[1][:17] == original[1][:17]
    assert rows[2] == original[2][:14] + movement + original[2][17:37] + number.ljust(20) + original[2][57:]
    assert rows[3][17:41] == "000003" + total


@pytest.mark.parametrize("action", ["authorize", "514", "999"])
def test_tax_schedule_rejects_undocumented_actions(remittance, gps, action):
    instruction = pagfor.SantanderTaxScheduleInstruction(replace(gps, our_number=""), "RET-GPS", action)

    result = generate(replace(remittance, payments=(instruction,)))

    assert result.content is None
    assert result.errors[0].field == "action"


@pytest.mark.parametrize("payment", ["gps", "darf"])
@pytest.mark.parametrize("action", ["block", "unblock", "cancel"])
def test_tax_schedule_requires_original_bank_number_to_match_instruction(remittance, request, payment, action):
    original = request.getfixturevalue(payment)
    for existing in ("", "RET-42", "RET-42  "):
        instruction = pagfor.SantanderTaxScheduleInstruction(replace(original, our_number=existing), "RET-42", action)
        result = generate(replace(remittance, payments=(instruction,)))
        assert result.errors == ()
        assert result.content.decode("ascii").splitlines()[2][37:57] == "RET-42".ljust(20)

    instruction = pagfor.SantanderTaxScheduleInstruction(replace(original, our_number="OUTRO"), "RET-42", action)
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("our_number", original.payer_reference)


@pytest.mark.parametrize("number", ["", " 0 0", "RET ", "é", "A" * 21])
def test_tax_schedule_requires_a_unique_returned_bank_number(remittance, gps, number):
    original = replace(gps, our_number="")
    first = pagfor.SantanderTaxScheduleInstruction(original, "RET", "block")
    entries = (first, replace(first, original_payment=replace(original, payer_reference="GPS-02"), our_number=number))

    result = generate(replace(remittance, payments=entries))

    assert result.content is None
    assert result.errors[0].field == "our_number"


def test_tax_schedule_rejects_mixed_guides_and_darf_simples(remittance, gps, darf, darf_simples):
    original_gps = replace(gps, our_number="")
    original_darf = replace(darf, our_number="")
    instruction = pagfor.SantanderTaxScheduleInstruction(original_gps, "RET-GPS", "block")
    invalid_n3 = pagfor.SantanderTaxScheduleInstruction(darf_simples, "RET-N3", "block")
    for entries, field in (
        ((instruction, original_gps), "payments"),
        ((instruction, pagfor.SantanderTaxScheduleInstruction(original_darf, "RET-DARF", "block")), "payments"),
        ((invalid_n3,), "original_payment"),
    ):
        result = generate(replace(remittance, payments=entries))
        assert result.content is None
        assert result.errors[0].field == field


@pytest.mark.parametrize("ted,form", [(False, "01"), (True, "03")])
def test_schedule_preserves_original_details_and_totals(remittance, ted, form):
    first = remittance.payments[0]
    if ted:
        first = external(first, "TED", "018", "00010")
    second = replace(first, amount=Decimal("0.07"), reference="NF-b")
    original = generate(replace(remittance, payments=(first, second))).content.decode("ascii").splitlines()
    lock = pagfor.SantanderScheduleInstruction(first, "000a-B", "block")
    unlock = pagfor.SantanderScheduleInstruction(second, "000a-C", "unblock")
    result = generate(replace(remittance, payments=(lock, unlock)))
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 8 and all(len(row) == 240 for row in rows)
    assert rows[:2] == original[:2] and rows[1][8:16] == "C20" + form + "031"
    for index, movement, number in ((2, "510", lock.our_number), (4, "511", unlock.our_number)):
        a = original[index]
        assert rows[index] == a[:14] + movement + a[17:134] + number.ljust(20) + a[154:]
        assert rows[index + 1] == original[index + 1]
    assert rows[6:] == original[6:] and rows[6][17:41] == "000006000000000000002520"


@pytest.mark.parametrize("action", ["reschedule", "authorize", "999", "514"])
def test_schedule_rejects_undocumented_movements(remittance, action):
    instruction = pagfor.SantanderScheduleInstruction(remittance.payments[0], "001", action)
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None and result.errors[0].field == "action"


@pytest.mark.parametrize("ted", [False, True])
def test_schedule_cancel_preserves_account_data_and_totals(remittance, ted):
    payment = remittance.payments[0]
    if ted:
        payment = external(payment, "TED", "018", "00010")
    original = generate(replace(remittance, payments=(payment,))).content.decode("ascii").splitlines()
    request = pagfor.SantanderScheduleInstruction(payment, "SANT-987", "cancel")
    result = generate(replace(remittance, payments=(request,)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2] == original[2][:14] + "999" + original[2][17:134] + "SANT-987".ljust(20) + original[2][154:]
    assert rows[3:] == original[3:]


@pytest.mark.parametrize("number", ["", " 0 0", "é", "A" * 21])
def test_schedule_requires_bank_identifier(remittance, number):
    instruction = pagfor.SantanderScheduleInstruction(remittance.payments[0], number, "unblock")
    result = generate(replace(remittance, payments=(instruction,)))
    assert result.content is None and result.errors[0].field == "our_number"


def test_schedule_rejects_duplicate_number_and_mixed_batch(remittance):
    pay = remittance.payments[0]
    lock = pagfor.SantanderScheduleInstruction(pay, "001", "block")
    ted = external(pay, "TED", "018", "00010")
    for entries, field in [
        ((lock, replace(lock, our_number="001 ")), "our_number"),
        ((lock, pay), "payments"), ((pay, lock), "payments"),
        ((lock, replace(lock, original_payment=ted, our_number="002")), "transfer_method"),
    ]:
        result = generate(replace(remittance, payments=entries))
        assert result.content is None and result.errors[0].field == field


def test_schedule_rejects_special_or_incomplete_original_payments(remittance, boleto):
    pay = remittance.payments[0]
    ted = external(pay, "TED", "018", "00010")
    invalid_digit = replace(ted.beneficiary.bank_account, account_digit="X")
    for original in (
        pix_transfer(remittance), external(pay, "DOC", "700", "07"), replace(ted, transfer_code="00012"),
        replace(ted, transfer_code="00000"), replace(ted, ispb="01234567"),
        replace(ted, beneficiary=replace(ted.beneficiary, tax_id="00000000000")),
        replace(ted, beneficiary=replace(ted.beneficiary, bank_account=invalid_digit)),
    ):
        instruction = pagfor.SantanderScheduleInstruction(original, "001", "block")
        result = generate(replace(remittance, payments=(instruction,)))
        expected_field = "ispb" if isinstance(original, pagfor.AccountPayment) and original.ispb is not None else "original_payment"
        assert result.content is None and result.errors[0].field == expected_field


def pix_transfer(remittance, key="Loja@Empresa.com", document="01234567890"):
    payee = replace(remittance.payments[0].beneficiary, tax_id=document)
    return pagfor.PixTransferPayment(payee, date(2026, 12, 15), Decimal("25.13"), "nf-1", key)


@pytest.mark.parametrize("key,document,code", [
    ("+5511991234567", "01234567890", "01"),
    ("Loja@Empresa.com", "01234567890", "02"),
    ("01234567890", "01234567890", "03"),
    ("01234567000189", "01234567000189", "03"),
    ("AB123456000189", "AB123456000189", "03"),
    ("6ABCDEF0-1234-5678-90AB-112233445566", "01234567890", "04"),
])
def test_santander_pix_transfer_positions(remittance, key, document, code):
    first = pix_transfer(remittance, key, document)
    second = replace(first, amount=Decimal("0.07"), message="Fat 2", reference="nf-2")
    company = replace(remittance.company, tax_id="12ABCDEF000177")
    result = generate(replace(remittance, company=company, payments=(first, second)))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert all(len(line) == 240 for line in lines)
    header, batch, a, b, a2, b2, subtotal, trailer = lines
    assert header[17:32] == batch[17:32] == "212ABCDEF000177"
    assert header[163:166] == "060" and batch[:17] == "03300011C2045031 "
    assert a[:43] == "0330001300001A00000903300123 0000000045678 "
    assert a[43:134] == ("JOAO".ljust(30) + "nf-1".ljust(20) + "15122026BRL" + "0" * 15 + "000000000002513")
    assert a[177:229] == " " * 52
    registration = ("1" if len(document) == 11 else "2") + document.zfill(14)
    address = key.lower() if code in ("02", "04") else key
    assert b == ("0330001300002B" + code + " " + registration + " " * 95 + address.ljust(99) + " " * 6 + "0" * 8)
    assert a2[:14] == "0330001300003A" and b2[:14] == "0330001300004B"
    assert b2[32:127] == " " * 35 + "Fat 2".ljust(60)
    assert subtotal[17:41] == "000006000000000000002520" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("document,registration", [
    ("01234567890", "100001234567890"),
    ("AB123456000189", "2AB123456000189"),
])
def test_santander_pix_banking_data_writes_b05_with_and_without_message(remittance, document, registration):
    first = pix_transfer(remittance, None, document)
    account = replace(first.beneficiary.bank_account, account_type="01")
    second = replace(first, amount=Decimal("0.07"), message="Fat 2", reference="nf-2",
                     beneficiary=replace(first.beneficiary, bank_account=account))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, batch, a, b, a2, b2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2045031 "
    assert a[:43] == "0330001300001A00000903300123 0000000045678 "
    assert b == ("0330001300002B05 " + registration + " " * 35 + " " * 60 + " " * 99 + " " * 6
                 + "00000000")
    assert a2[:14] == "0330001300003A"
    assert b2[:17] == "0330001300004B05 "
    assert b2[17:32] == registration
    assert b2[32:67] == " " * 35
    assert b2[67:127] == "Fat 2".ljust(60)
    assert b2[127:232] == " " * 105 and b2[232:] == "00000000"
    assert subtotal[17:41] == "000006000000000000002520" and trailer[17:29] == "000001000008"


@pytest.mark.parametrize("account_type,purpose,b_account_type", [
    (None, "  ", "  "), ("03", "PP", "03"),
])
@pytest.mark.parametrize("ispb", ["01234567", "00000000"])
def test_santander_pix_banking_data_by_ispb_keeps_chamber_009(
        remittance, account_type, purpose, b_account_type, ispb):
    first = pix_transfer(remittance, None)
    account = replace(first.beneficiary.bank_account, bank_code="000", account_type=account_type)
    payment = replace(
        first, beneficiary=replace(first.beneficiary, bank_account=account), ispb=ispb, message="Pix ISPB",
    )

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, detail_a, detail_b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2045031 "
    assert detail_a[17:43] == "00900000123 0000000045678 "
    assert detail_a[224:226] == purpose
    assert detail_b[:67] == "0330001300002B05 100001234567890" + " " * 35
    assert detail_b[67:127] == "Pix ISPB".ljust(60)
    assert detail_b[127:232] == b_account_type + " " * 103
    assert detail_b[232:] == ispb
    assert subtotal[17:41] == "000004000000000000002513" and trailer[17:29] == "000001000006"


def test_santander_pix_banking_data_writes_b05_savings_account(remittance):
    first = pix_transfer(remittance, None)
    account = replace(first.beneficiary.bank_account, account_type="03")
    payment = replace(first, beneficiary=replace(first.beneficiary, bank_account=account))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, _, a, b, _, _ = result.content.decode("ascii").splitlines()
    assert a[224:226] == "PP"
    assert b[13:17] == "B05 "
    assert b[127:129] == "03"
    assert b[129:226] == " " * 97


@pytest.mark.parametrize("changes,field", [
    ({"account_type": "04"}, "account_type"),
    ({"bank_code": "000"}, "bank_code"),
    ({"pix_txid": "txid"}, "pix_txid"),
    ({"message": "X" * 61}, "message"),
])
def test_santander_pix_banking_data_rejects_unsupported_routes_atomically(remittance, changes, field):
    first = pix_transfer(remittance, None)
    account_changes = {name: value for name, value in changes.items() if name in {"account_type", "bank_code"}}
    payment_changes = {name: value for name, value in changes.items() if name not in account_changes}
    beneficiary = replace(first.beneficiary, bank_account=replace(first.beneficiary.bank_account, **account_changes))
    bad = replace(first, reference="invalido", beneficiary=beneficiary, **payment_changes)

    result = generate(replace(remittance, payments=(first, bad)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "invalido")]


@pytest.mark.parametrize("account_type,expected", [(None, "  "), ("01", "  "), ("03", "PP")])
def test_santander_pix_transfer_account_type_in_segment_a(remittance, account_type, expected):
    first = pix_transfer(remittance)
    account = replace(first.beneficiary.bank_account, account_type=account_type)
    item = replace(first, beneficiary=replace(first.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[2][224:229] == expected + "   "


def test_santander_pix_transfer_replaces_account_letters_with_zero(remittance):
    first = pix_transfer(remittance)
    account = replace(first.beneficiary.bank_account, account_number="123X4", account_digit="X")
    item = replace(first, beneficiary=replace(first.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(item,)))
    assert result.errors == ()
    assert result.content.decode().splitlines()[2][29:43] == "0000000123040 "


@pytest.mark.parametrize("field,value", [
    ("bank_code", "000"), ("branch_number", "00000"), ("account_number", "0000"),
])
def test_santander_pix_transfer_rejects_empty_routing_fields(remittance, field, value):
    first = pix_transfer(remittance)
    account = replace(first.beneficiary.bank_account, **{field: value})
    item = replace(first, beneficiary=replace(first.beneficiary, bank_account=account))
    result = generate(replace(remittance, payments=(item,)))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, first.reference)]


@pytest.mark.parametrize("changes,field", [
    ({"pix_key": "https://pix.empresa.com/cob/teste"}, "pix_key"),
    ({"pix_key": "98765432100"}, "pix_key"),
    ({"pix_key": "a@local"}, "pix_key"),
    ({"pix_txid": "tx"}, "pix_txid"),
    ({"ispb": "01234567"}, "ispb"),
    ({"message": "X" * 61}, "message"),
    ({"beneficiary": IdentifiedParty("Joao", "01234567890")}, "bank_account"),
])
def test_santander_pix_transfer_rejects_invalid_second_payment(remittance, changes, field):
    first = pix_transfer(remittance)
    bad = replace(first, reference="invalido", **changes)
    result = generate(replace(remittance, payments=(first, bad)))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, "invalido")]


def test_santander_pix_by_key_rejects_payment_account_and_mixed_batch(remittance, boleto):
    first = pix_transfer(remittance)
    account = replace(first.beneficiary.bank_account, account_type="02")
    payee = replace(first.beneficiary, bank_account=account)
    result = generate(replace(remittance, payments=(replace(first, beneficiary=payee),)))
    assert result.content is None and result.errors[0].field == "account_type"
    for other in (remittance.payments[0], boleto):
        for pair in ((first, other), (other, first)):
            result = generate(replace(remittance, payments=pair))
            assert result.content is None and result.errors[0].field == "payments"


def pix_payment_account(remittance):
    account = BankAccount(
        "001", "", "", "", "", account_type="02", payment_account_number="00000000000000004567",
    )
    beneficiary = Beneficiary("Conta Pix", "01234567890", account)
    return replace(pix_transfer(remittance, None), beneficiary=beneficiary, reference="PIX-CONTA-01", message="Pix conta")


def test_santander_pix_payment_account_writes_b05_abc_in_c20(remittance):
    payment = pix_payment_account(remittance)

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, a, b, c, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, c, subtotal, trailer))
    assert batch[:17] == "03300011C2045031 "
    assert a[:23] == "0330001300001A000009001"
    assert a[23:43] == "00000 " + "0" * 12 + "  "
    assert a[224:226] == "  "
    assert b[:32] == "0330001300002B05 100001234567890"
    assert b[32:127] == " " * 35 + "Pix conta".ljust(60)
    assert b[127:232] == "02" + " " * 103 and b[232:] == "0" * 8
    assert c[:17] == "0330001300003C   "
    assert c[17:127] == "0" * 110
    assert c[127:147] == "00000000000000004567" and c[147:] == " " * 93
    assert subtotal[17:41] == "000005000000000000002513"
    assert trailer[17:29] == "000001000007"


def test_santander_pix_payment_account_by_ispb_writes_b05_abc_in_c20(remittance):
    first = pix_payment_account(remittance)
    account = replace(first.beneficiary.bank_account, bank_code="000")
    payment = replace(first, beneficiary=replace(first.beneficiary, bank_account=account), ispb="01234567")

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, detail_a, detail_b, detail_c, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2045031 "
    assert detail_a[17:43] == "009000" + "00000 " + "0" * 12 + "  "
    assert detail_b[13:17] == "B05 " and detail_b[232:] == "01234567"
    assert detail_c[127:147] == "00000000000000004567"
    assert subtotal[17:41] == "000005000000000000002513" and trailer[17:29] == "000001000007"


def test_santander_pix_payment_account_and_regular_pix_share_c20_with_physical_sequences(remittance):
    regular = replace(pix_transfer(remittance, None), amount=Decimal("0.01"), reference="PIX-COMUM-01")
    account = pix_payment_account(remittance)

    result = generate(replace(remittance, payments=(regular, account)))

    assert result.errors == ()
    _, batch, *details, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2045031 "
    assert [row[8:13] for row in details] == ["00001", "00002", "00003", "00004", "00005"]
    assert "".join(row[13] for row in details) == "ABABC"
    assert subtotal[17:41] == "000007000000000000002514"
    assert trailer[17:29] == "000001000009"


@pytest.mark.parametrize("account_changes,payment_changes,field", [
    ({"payment_account_number": None}, {}, "payment_account_number"),
    ({"payment_account_number": "1" * 19}, {}, "payment_account_number"),
    ({"payment_account_number": "A" * 20}, {}, "payment_account_number"),
    ({"bank_code": "000"}, {}, "bank_code"),
    ({}, {"ispb": "12345678"}, "bank_code"),
    ({}, {"pix_txid": "txid"}, "pix_txid"),
])
def test_santander_pix_payment_account_rejects_invalid_second_transfer_atomically(
        remittance, account_changes, payment_changes, field):
    first = pix_transfer(remittance, None)
    invalid = pix_payment_account(remittance)
    account = replace(invalid.beneficiary.bank_account, **account_changes)
    invalid = replace(
        invalid, beneficiary=replace(invalid.beneficiary, bank_account=account), reference="PIX-CONTA-INVALID",
        **payment_changes,
    )

    result = generate(replace(remittance, payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "PIX-CONTA-INVALID")]


@pytest.mark.parametrize("ispb", ["1234", "0123456A"])
def test_santander_pix_banking_data_by_ispb_rejects_invalid_ispb(remittance, ispb):
    first = pix_transfer(remittance, None)
    account = replace(first.beneficiary.bank_account, bank_code="000")
    invalid = replace(
        first, beneficiary=replace(first.beneficiary, bank_account=account), reference="PIX-ISPB-INVALID", ispb=ispb,
    )

    result = generate(replace(remittance, payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("ispb", "PIX-ISPB-INVALID")]


def test_santander_pix_banking_data_by_ispb_requires_zero_compe(remittance):
    first = pix_transfer(remittance, None)
    invalid = replace(first, reference="PIX-ISPB-INVALID", ispb="01234567")

    result = generate(replace(remittance, payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("bank_code", "PIX-ISPB-INVALID")]


def test_santander_pix_payment_account_rejects_more_than_33333_transfers(remittance):
    payment = pix_payment_account(remittance)

    result = generate(replace(remittance, payments=(payment,) * 33334))

    assert result.content is None
    assert result.errors[0].field == "payments"
    assert "33333" in result.errors[0].message


@pytest.mark.parametrize("account_first", [True, False])
def test_santander_pix_payment_account_mixed_batch_does_not_use_first_item_limit(remittance, account_first):
    account = pix_payment_account(remittance)
    regular = replace(pix_transfer(remittance, None), reference="PIX-COMUM-LIMITE")
    payments = ((account,) + (regular,) * 33333 if account_first else (regular,) * 33333 + (account,))

    result = generate(replace(remittance, payments=payments))

    assert result.errors == ()
    assert result.content is not None


@pytest.mark.parametrize("account_first", [True, False])
def test_santander_pix_payment_account_mixed_batch_rejects_more_than_99999_details(remittance, account_first):
    account = pix_payment_account(remittance)
    regular = replace(pix_transfer(remittance, None), reference="PIX-COMUM-DETALHE")
    payments = ((account, account) + (regular,) * 49997 if account_first
                else (regular,) * 49997 + (account, account))

    result = generate(replace(remittance, payments=payments))

    assert result.content is None
    assert result.errors[0].field == "payments"
    assert "99999" in result.errors[0].message


@pytest.fixture
def boleto():
    return BoletoPayment("0339" + "2" * 40, "José Ltda", date(2026, 12, 15), Decimal("20"),
                         Decimal("1.12"), Decimal("2.30"), date(2026, 12, 11), Decimal("21.18"),
                         "ref-A", "", IdentifiedParty("Empresa", "01234567000189"),
                         IdentifiedParty("José", "01234567890"))


@pytest.mark.parametrize("bank,form", [("033", "30"), ("341", "31")])
def test_santander_boletos(remittance, boleto, bank, form):
    first = replace(boleto, barcode=bank + boleto.barcode[3:])
    second = replace(first, sacador_avalista=IdentifiedParty("Maria", "98765432109"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    header, lot, j, j52, j2, j52_2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, lot, j, j52, j2, j52_2, subtotal, trailer))
    assert header[163:166] == "060"
    assert lot[:17] == "03300011C20" + form + "030 "
    assert j[:61] == "0330001300001J000" + first.barcode
    assert j[61:99] == "JOSE LTDA".ljust(30) + "15122026"
    assert j[99:144] == "000000000002000000000000000112000000000000230"
    assert j[144:182] == "11122026000000000002118" + "0" * 15
    assert j[182:] == "ref-A".ljust(20) + " " * 38
    assert j52[:75] == "0330001300002J 0052" + "2001234567000189" + "EMPRESA".ljust(40)
    assert j52[75:] == "1000001234567890" + "JOSE".ljust(40) + "0" * 16 + " " * 93
    assert j2[8:14] == "00003J"
    assert j52_2[8:19] == "00004J 0052"
    assert j52_2[131:] == "1000098765432109" + "MARIA".ljust(40) + " " * 53
    assert subtotal[17:41] == "000006000000000000004236"
    assert trailer[17:] == "000001000008" + " " * 211


@pytest.fixture
def qr(boleto):
    return replace(boleto, barcode="", title_amount=Decimal("0"), discount=Decimal("0"),
                   addition=Decimal("0"), pix_key="pix.exemplo.com.br/qr/abc")


@pytest.mark.parametrize("pix_key", ["nome@example.com", "pix.exemplo.com.br/qr/abc"])
def test_qr_pix_uses_alphanumeric_cnpj_for_payer_and_beneficiary(remittance, qr, pix_key):
    payer_id, beneficiary_id = "12ABC34501DE35", "23DEF45602FG42"
    payment = replace(qr, pix_key=pix_key, payer=replace(qr.payer, tax_id=payer_id),
                      beneficiary=replace(qr.beneficiary, tax_id=beneficiary_id))

    result = generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    j52 = result.content.decode("ascii").splitlines()[3]
    assert j52[19:35] == "20" + payer_id
    assert j52[75:91] == "20" + beneficiary_id


@pytest.mark.parametrize("tax_id", ["", "0", "0" * 11, "0" * 14, "0" * 15])
def test_dynamic_qr_receiver_document_can_be_omitted(remittance, qr, tax_id):
    payment = replace(qr, beneficiary=IdentifiedParty("João e Filhos", tax_id))
    result = generate(replace(remittance, payments=(qr, payment)))
    assert result.errors == ()
    first, second = result.content.decode("ascii").splitlines()[3:6:2]
    assert first[75:91] == "1000001234567890"
    assert second[75:131] == "0" * 16 + "JOAO E FILHOS".ljust(40)


@pytest.mark.parametrize("tax_id", ["", "0", "0" * 11, "0" * 14, "0" * 15])
def test_omission_is_rejected_on_boletos_and_static_qr(remittance, boleto, qr, tax_id):
    for first in (boleto, replace(qr, pix_key="nome@dominio.com")):
        second = replace(first, payer_reference="ref-B", beneficiary=IdentifiedParty("João", tax_id))
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("beneficiary.tax_id", "ref-B")


@pytest.mark.parametrize("changes,field", [
    ({"beneficiary": IdentifiedParty("", "")}, "beneficiary.name"),
    ({"beneficiary": IdentifiedParty("José", "00abc456000189")}, "beneficiary.tax_id"),
    ({"payer": IdentifiedParty("Empresa", "")}, "payer.tax_id"),
    ({"payer": IdentifiedParty("Empresa", "0" * 11)}, "payer.tax_id"),
    ({"payer": IdentifiedParty("Empresa", "0" * 14)}, "payer.tax_id"),
])
def test_dynamic_qr_validates_other_party_fields(remittance, qr, changes, field):
    second = replace(qr, payer_reference="ref-B", **changes)
    result = generate(replace(remittance, payments=(qr, second)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "ref-B")


@pytest.mark.parametrize("key,amount,due,due_field", [
    ("pix.exemplo.com.br/qr/abc", "0", None, "00000000"),
    ("nome@dominio.com", "27.08", date(2026, 12, 15), "15122026"),
])
def test_santander_qr(remittance, qr, key, amount, due, due_field):
    payment = replace(qr, pix_key=key, payment_amount=Decimal(amount), due_date=due)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, lot, j, j52, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert lot[8:16] == "C2047031"
    assert j[13:61] == "J000" + " " * 44
    assert j[91:152] == due_field + "0" * 45 + "11122026"
    wire_amount = "000000000000000" if amount == "0" else "000000000002708"
    assert j[152:182] == wire_amount + "0" * 15
    assert j[202:] == " " * 38
    assert j52[8:19] == "00002J 0052"
    assert j52[131:] == key.ljust(79) + " " * 30
    assert subtotal[17:41] == "000004000" + wire_amount
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "12345"}, "barcode"),
    ({"barcode": "0330" + "1" * 40}, "barcode"),
    ({"barcode": "3419" + "2" * 40}, "barcode"),
    ({"our_number": "BANCO"}, "our_number"),
    ({"beneficiary": IdentifiedParty("José", "123")}, "beneficiary.tax_id"),
    ({"sacador_avalista": IdentifiedParty("Maria", "123")}, "sacador_avalista.tax_id"),
    ({"payer_reference": "x" * 21}, "payer_reference"),
    ({"due_date": None}, "due_date"),
])
def test_invalid_second_boleto_rejects_whole_file(remittance, boleto, changes, field):
    second = replace(boleto, **{"payer_reference": "ref-B", **changes})
    result = generate(replace(remittance, payments=(boleto, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.payer_reference)


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "0339" + "1" * 40}, "barcode"), ({"pix_txid": "txid"}, "pix_txid"),
    ({"pix_key": "localhost/abc"}, "pix_key"), ({"pix_key": "192.0.2.1/abc"}, "pix_key"),
    ({"pix_key": "https://pix.exemplo.com/abc"}, "pix_key"),
    ({"title_amount": Decimal("1")}, "title_amount"), ({"discount": Decimal("1")}, "discount"),
    ({"addition": Decimal("1")}, "addition"),
    ({"pix_key": "nome@dominio.com", "payment_amount": Decimal("0")}, "payment_amount"),
    ({"sacador_avalista": IdentifiedParty("Maria", "98765432109")}, "sacador_avalista"),
])
def test_invalid_qr_rejects_whole_file(remittance, qr, changes, field):
    second = replace(qr, payer_reference="ref-B", **changes)
    result = generate(replace(remittance, payments=(qr, second)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "ref-B")


@pytest.fixture
def concession():
    return ConcessionPayment("836" + "7" * 41, "Águas do Ceará", date(2026, 12, 15),
                             date(2026, 12, 11), Decimal("17.43"), "agua-1")


def test_santander_concessions(remittance, concession):
    second = replace(concession, payment_amount=Decimal("3.08"), payer_reference="agua-2")
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.errors == ()
    header, lot, detail, detail2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, lot, detail, detail2, subtotal, trailer))
    assert header[163:166] == "060"
    assert lot[:17] == "03300011C2211030 "
    assert detail == ("0330001300001O000" + concession.barcode + "AGUAS DO CEARA".ljust(30)
                      + "1512202611122026000000000001743" + "agua-1".ljust(20) + " " * 98)
    assert detail2[8:17] == "00002O000"
    assert detail2[107:142] == "000000000000308" + "agua-2".ljust(20)
    assert subtotal[17:41] == "000004000000000000002051"
    assert trailer[17:] == "000001000006" + " " * 211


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


def test_santander_fgts_writes_o_w1_sequences_totals_and_v010_profile(remittance, fgts):
    cnpj = replace(fgts, revenue_code="0418")
    cei = replace(
        fgts, revenue_code="604", contributor_type="CEI", contributor_id="123456789012",
        payer_reference="FGTS-02", payment_amount=Decimal("0.99"),
        barcode=_fgts_barcode(99),
    )

    result = generate(replace(remittance, payments=(cnpj, cei)))

    assert result.errors == ()
    header, lot, first_o, first_w1, second_o, second_w1, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, lot, first_o, first_w1, second_o, second_w1, subtotal, trailer))
    assert lot[:17] == "03300011C2211010 "
    assert (first_o[8:17], first_w1[8:16], second_o[8:17], second_w1[8:16]) == (
        "00001O000", "00002W19", "00003O000", "00004W19",
    )
    assert first_o[:61] == "0330001300001O000" + cnpj.barcode
    assert second_o[:61] == "0330001300003O000" + cei.barcode
    assert first_o[142:162] == " " * 20
    assert first_w1[16:178] == " " * 160 + "01"
    assert first_w1[178:200] == "000000" + "02" + cnpj.contributor_id
    assert second_w1[178:200] == "000000" + "04" + "00" + cei.contributor_id
    assert first_w1[200:227] == (fgts.fgts_identifier.ljust(16) + fgts.seal_number.ljust(9) + fgts.seal_digit)
    assert second_w1[200:227] == first_w1[200:227]
    assert subtotal[17:41] == "000006000000000000001300"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("indicator", ["6", "8"])
@pytest.mark.parametrize("revenue_code", ["418", "0418", "604", "0604"])
def test_santander_fgts_accepts_documented_barcode_profiles(remittance, fgts, revenue_code, indicator):
    barcode = _fgts_barcode(indicator=indicator)
    guide = replace(fgts, revenue_code=revenue_code, barcode=barcode)

    result = generate(replace(remittance, payments=(guide,)))

    assert result.errors == ()
    _, _, segment_o, segment_w1, *_ = result.content.decode("ascii").splitlines()
    assert segment_o[17:61] == barcode
    assert segment_w1[178:184] == "000000"


def test_santander_fgts_helper_preserves_bradesco_default_and_accepts_santander_profile(fgts):
    bradesco = _fgts_w1_segment(fgts, 2, "237")
    santander = _fgts_w1_segment(fgts, 2, "033", serialized_revenue="000000", cnpj_kind="02")

    assert bradesco == (
        "2370001300002W19" + " " * 160 + "01" + "0418  " + "01" + fgts.contributor_id
        + fgts.fgts_identifier.ljust(16) + fgts.seal_number.ljust(9) + fgts.seal_digit + " " * 13
    )
    assert santander[:16] == "0330001300002W19"
    assert santander[178:200] == "000000" + "02" + fgts.contributor_id


@pytest.mark.parametrize("kwargs,field", [
    ({"serialized_revenue": "00000"}, "serialized_revenue"),
    ({"serialized_revenue": "00000A"}, "serialized_revenue"),
    ({"cnpj_kind": "2"}, "cnpj_kind"),
    ({"cnpj_kind": "0A"}, "cnpj_kind"),
])
def test_santander_fgts_helper_validates_profile_fields(fgts, kwargs, field):
    with pytest.raises(_InvalidField) as error:
        _fgts_w1_segment(fgts, 2, "033", **kwargs)
    assert error.value.field == field


@pytest.mark.parametrize("revenue_code,barcode", [
    pytest.param("418", _fgts_barcode(segment="4"), id="segmento-telecom"),
    pytest.param("418", _fgts_barcode(indicator="7"), id="indicador-7"),
    pytest.param("418", _fgts_barcode(dac_offset=1), id="dac-alterado"),
    pytest.param("418", _fgts_barcode(1202), id="valor-divergente"),
    pytest.param("418", _fgts_barcode(agreement="0182"), id="convenio-0182"),
])
def test_santander_fgts_rejects_invalid_barcode_atomically(remittance, fgts, revenue_code, barcode):
    invalid = replace(fgts, revenue_code=revenue_code, barcode=barcode, payer_reference="FGTS-barcode-inv")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("barcode", invalid.payer_reference)]


@pytest.mark.parametrize("revenue_code", ["327", "337", "345", "0417", "4180"])
def test_santander_fgts_rejects_uncontracted_revenue_atomically(remittance, fgts, revenue_code):
    invalid = replace(fgts, revenue_code=revenue_code, payer_reference="FGTS-receita-invalida")

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", invalid.payer_reference)]


@pytest.mark.parametrize("changes,field", [
    ({"payment_amount": Decimal("0"), "barcode": ""}, "payment_amount"),
    ({"our_number": "BANCO"}, "our_number"),
    ({"barcode": "8" * 43}, "barcode"),
    ({"barcode": "1" + "0" * 43}, "barcode"),
    ({"due_date": None}, "due_date"),
    ({"concessionaire_name": ""}, "concessionaire_name"),
    ({"payment_amount": Decimal("0")}, "payment_amount"),
    ({"payer_reference": "x" * 21}, "payer_reference"),
    ({"contributor_type": "CPF"}, "contributor_type"),
    ({"contributor_id": "1" * 13}, "contributor_id"),
    ({"contributor_type": "CEI", "contributor_id": "1" * 14}, "contributor_id"),
    ({"fgts_identifier": ""}, "fgts_identifier"),
    ({"seal_number": ""}, "seal_number"),
    ({"seal_digit": ""}, "seal_digit"),
])
def test_santander_fgts_validates_required_fields_atomically(remittance, fgts, changes, field):
    invalid = replace(fgts, **{"payer_reference": "FGTS-invalida", **changes})

    result = generate(replace(remittance, payments=(fgts, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.payer_reference)]


def test_santander_fgts_requires_dedicated_batch_and_rejects_maintenance(remittance, fgts, concession, boleto, gps):
    account, = remittance.payments
    for first, second, reference in [
        (fgts, account, account.reference), (account, fgts, fgts.payer_reference),
        (fgts, concession, concession.payer_reference), (concession, fgts, fgts.payer_reference),
        (fgts, boleto, boleto.payer_reference), (boleto, fgts, fgts.payer_reference),
        (fgts, gps, gps.payer_reference), (gps, fgts, fgts.payer_reference),
    ]:
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]
    for instruction in (
        pagfor.SantanderScheduleInstruction(fgts, "RET-FGTS-01", "block"),
        pagfor.SantanderTaxScheduleInstruction(fgts, "RET-FGTS-02", "block"),
    ):
        result = generate(replace(remittance, payments=(instruction,)))
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("original_payment", fgts.payer_reference)]


def test_santander_fgts_limit_counts_two_physical_details_per_guide(remittance, fgts):
    payments = (replace(fgts, barcode=""),) + (fgts,) * 49998
    result = generate(replace(remittance, payments=payments))
    assert result.content is None and result.errors[0].field == "barcode"
    result = generate(replace(remittance, payments=payments + (fgts,)))
    assert result.content is None and result.errors[0].field == "payments"


@pytest.mark.parametrize("changes,field", [
    ({"barcode": "1234"}, "barcode"), ({"barcode": "1" * 44}, "barcode"),
    ({"barcode": "8" * 48}, "barcode"), ({"our_number": "bank-1"}, "our_number"),
    ({"payment_amount": Decimal("0")}, "payment_amount"), ({"due_date": None}, "due_date"),
    ({"concessionaire_name": ""}, "concessionaire_name"),
])
def test_invalid_second_concession_rejects_whole_file(remittance, concession, changes, field):
    second = replace(concession, payer_reference="agua-2", **changes)
    result = generate(replace(remittance, payments=(concession, second)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "agua-2")


def test_santander_concession_detail_sequence_limit(remittance, concession):
    too_many = (concession,) * 100000
    result = generate(replace(remittance, payments=too_many))
    assert result.content is None
    assert result.errors[0].field == "payments"
    within_limit = (replace(concession, barcode="invalid"),) + too_many[:99998]
    result = generate(replace(remittance, payments=within_limit))
    assert result.errors[0].field == "barcode"


def test_santander_mixed_batches(remittance, boleto, qr, concession):
    account, = remittance.payments
    for first, second, field, reference in [
        (account, boleto, "payments", boleto.payer_reference), (boleto, account, "payments", account.reference),
        (boleto, qr, "barcode", qr.payer_reference), (qr, boleto, "barcode", boleto.payer_reference),
        (concession, boleto, "payments", boleto.payer_reference), (boleto, concession, "payments", "agua-1"),
        (account, concession, "payments", "agua-1"), (concession, account, "payments", account.reference),
    ]:
        result = generate(replace(remittance, payments=(first, second)))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == (field, reference)


def test_two_payments_fill_santander_records_and_trailers(remittance):
    first, = remittance.payments
    second = replace(first, amount=Decimal("14.99"), reference="NF-b",
                     beneficiary=replace(first.beneficiary, tax_id="12345678000195"))
    result = generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    h, lot, a, b, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (h, lot, a, b, a2, b2, subtotal, trailer))
    assert h[:17] == "03300000" + " " * 9
    assert lot[:17] == "03300011C2001031 "
    for line in (h, lot):
        assert line[17:52] == "20123456700018900331234000000003984"
        assert line[52:72] == "0123450000000003189 "
        assert line[72:102] == "COMERCIO CE".ljust(30)
    assert h[102:142] == "BANCO SANTANDER BRASIL S.A".ljust(40)
    assert h[142:] == "11012202609030200001206001600" + " " * 69
    assert lot[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "0330001300001A00000003300123 0000000045678 "
    assert a[43:93] == "JOAO".ljust(30) + "NF-a".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b[:32] == "0330001300002B   100001234567890"
    assert b[32:] == (" " * 30 + "00000" + " " * 50 + "0" * 8 + "  " + "0" * 87
                       + " " * 11 + "00000 N" + " " * 8)
    assert a2[8:14] == "00003A"
    assert b2[8:32] == "00004B   212345678000195"
    assert subtotal == "03300015" + " " * 9 + "000006000000000000004012" + "0" * 24 + " " * 175
    assert trailer == "03399999" + " " * 9 + "000001000008" + " " * 211


def test_santander_savings_credit_uses_form_05_with_blank_complementary_purpose(remittance):
    """Catches a savings account emitted as ordinary form 01."""
    original, = remittance.payments
    first = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    second = replace(first, amount=Decimal("0.07"), reference="NF-p", beneficiary=replace(
        first.beneficiary, tax_id="12345678000195",
    ))

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (batch, a1, b1, a2, b2, subtotal, trailer))
    assert batch[:17] == "03300011C2005031 "
    assert [row[8:14] for row in (a1, b1, a2, b2)] == ["00001A", "00002B", "00003A", "00004B"]
    assert a1[217:224] == " " * 7 and a1[224:226] == "  "
    assert subtotal[17:41] == "000006000000000000002520"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("route", ["external", "doc"])
def test_santander_savings_credit_rejects_external_and_transfer_routes(remittance, route):
    """Catches savings leaking into form 01 or 03 outside the internal route."""
    original, = remittance.payments
    account = replace(original.beneficiary.bank_account, account_type="03")
    savings = replace(original, beneficiary=replace(original.beneficiary, bank_account=account))
    if route == "external":
        savings = replace(savings, beneficiary=replace(
            savings.beneficiary, bank_account=replace(account, bank_code="001"),
        ))
    else:
        savings = replace(
            savings,
            beneficiary=replace(savings.beneficiary, bank_account=replace(account, bank_code="001")),
            transfer_method=route.upper(), clearing_house_code="018" if route == "ted" else "700",
            transfer_code="00010" if route == "ted" else "07",
        )

    result = generate(replace(remittance, payments=(savings,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("account_type", original.reference)]


def test_santander_savings_credit_rejects_mixed_form(remittance):
    """A current-account batch must not silently accept savings."""
    current, = remittance.payments
    savings = replace(current, reference="NF-p", beneficiary=replace(
        current.beneficiary, bank_account=replace(current.beneficiary.bank_account, account_type="03"),
    ))

    mixed = generate(replace(remittance, payments=(current, savings)))
    assert mixed.content is None
    assert [(error.field, error.reference) for error in mixed.errors] == [("account_type", savings.reference)]


@pytest.mark.parametrize("account_type", [None, "01"])
def test_santander_current_account_bytes_are_unchanged_by_savings_support(remittance, account_type):
    """Catches form 05 selection affecting default or explicit current accounts."""
    original, = remittance.payments
    explicit = replace(original, beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type=account_type),
    ))

    baseline = generate(remittance)
    result = generate(replace(remittance, payments=(explicit,)))

    assert baseline.errors == result.errors == ()
    assert result.content == baseline.content


@pytest.mark.parametrize(("account_type", "form"), ((None, "01"), ("03", "05")))
def test_santander_payroll_writes_current_layout_a_b_and_trailers(remittance, account_type, form):
    """Catches supplier C/20 bytes or the conventional B leaking into C/30."""
    payment = payroll_payment(remittance, account_type=account_type)

    result = generate_payroll(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, subtotal, trailer))
    assert header[:17] == "03300000" + " " * 9
    assert header[17:32] == "201234567000189"
    assert header[32:52] == "00331234000000003984"
    assert header[52:57] == "01234"
    assert header[57] == " "
    assert header[58:70] == "000000000318"
    assert header[70:72] == "9 "
    assert header[72:102] == "COMERCIO CE".ljust(30)
    assert header[102:132] == "BANCO SANTANDER".ljust(30)
    assert header[132:142] == " " * 10
    assert header[142:] == "11012202609030200001206000000" + " " * 69
    assert batch[:17] == f"03300011C30{form}031 "
    assert batch[17:102] == header[17:102]
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "0330001300001A00000003300123 0000000045678 "
    assert a[43:134] == "JOAO".ljust(30) + "FOLHA-01".ljust(20) + "15122026BRL" + "0" * 15 + "000000000002513"
    assert a[134:217] == " " * 20 + "0" * 23 + " " * 40
    assert a[217:] == "00" + " " * 10 + "0" + " " * 10
    assert b[:32] == "0330001300002B   100052998224725"
    assert b[32:127] == " " * 30 + "00000" + " " * 50 + "0" * 8 + " " * 2
    assert b[127:150] == "15122026" + "000000000002513"
    assert b[150:230] == "0" * 60 + "0000" + " " * 11 + "00000"
    assert b[230:] == " " * 10
    assert subtotal == "03300015" + " " * 9 + "000004000000000000002513" + "0" * 24 + " " * 175
    assert trailer == "03399999" + " " * 9 + "000001000006" + " " * 211


def test_santander_payroll_accepts_current_manual_alphanumeric_company_cnpj(remittance):
    """Catches payroll retaining the numeric-only company registration of suppliers."""
    payment = payroll_payment(remittance)
    company = replace(remittance.company, tax_id="12ABCDEF000177")

    result = generate_payroll(replace(remittance, company=company, payments=(payment,)))

    assert result.errors == ()
    header, batch, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "212ABCDEF000177"


@pytest.mark.parametrize("kind,field", [
    ("employee_cnpj", "tax_id"), ("employee_invalid_cpf", "tax_id"), ("external", "bank_code"),
    ("chamber", "clearing_house_code"), ("ted", "transfer_method"), ("doc", "transfer_method"),
    ("purpose", "transfer_code"), ("ispb", "ispb"), ("payment_account", "account_type"),
    ("raw_payment_account", "payment_account_number"), ("bb_b", "bb_conventional_b"),
])
def test_santander_payroll_rejects_uncontracted_routes_atomically(remittance, kind, field):
    valid = payroll_payment(remittance)
    invalid = payroll_payment(remittance, reference="FOLHA-INVALIDA")
    account = invalid.beneficiary.bank_account
    if kind == "employee_cnpj":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, tax_id="12345678000195"))
    elif kind == "employee_invalid_cpf":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, tax_id="52998224724"))
    elif kind == "external":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, bank_code="001")))
    elif kind == "chamber":
        invalid = replace(invalid, clearing_house_code="018")
    elif kind == "ted":
        invalid = replace(invalid, transfer_method="TED", clearing_house_code="018", transfer_code="00010")
    elif kind == "doc":
        invalid = replace(invalid, transfer_method="DOC", clearing_house_code="700", transfer_code="07")
    elif kind == "purpose":
        invalid = replace(invalid, transfer_code="00010")
    elif kind == "ispb":
        invalid = replace(invalid, ispb="12345678")
    elif kind == "payment_account":
        invalid = replace(invalid, beneficiary=replace(invalid.beneficiary, bank_account=replace(account, account_type="02")))
    elif kind == "raw_payment_account":
        invalid = replace(
            invalid,
            beneficiary=replace(invalid.beneficiary, bank_account=replace(account, payment_account_number="0" * 20)),
        )
    else:
        invalid = replace(invalid, bb_conventional_b=True)

    result = generate_payroll(replace(remittance, payments=(valid, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, invalid.reference)]


def test_santander_payroll_rejects_mixed_forms_and_conventional_b_wrapper_atomically(remittance):
    current = payroll_payment(remittance)
    savings = payroll_payment(remittance, account_type="03", reference="FOLHA-POUPANCA")
    wrapped = pagfor.SantanderConventionalSegmentBPayment(current, ())

    mixed = generate_payroll(replace(remittance, payments=(current, savings)))
    conventional_b = generate_payroll(replace(remittance, payments=(current, wrapped)))

    assert mixed.content is None
    assert [(error.field, error.reference) for error in mixed.errors] == [("account_type", savings.reference)]
    assert conventional_b.content is None
    assert [(error.field, error.reference) for error in conventional_b.errors] == [("payments", current.reference)]


def test_santander_payroll_rejects_pix_atomically(remittance):
    valid = payroll_payment(remittance)
    pix = pagfor.PixTransferPayment(
        valid.beneficiary, valid.payment_date, valid.amount, "FOLHA-PIX", "chave@example.com",
    )

    result = generate_payroll(replace(remittance, payments=(valid, pix)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", pix.reference)]


def test_santander_payroll_counts_two_a_b_pairs_and_total(remittance):
    first = payroll_payment(remittance)
    second = replace(first, amount=Decimal("1.00"), reference="FOLHA-02")

    result = generate_payroll(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    header, batch, a1, b1, a2, b2, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and (header, batch)
    assert [row[8:13] for row in (a1, b1, a2, b2)] == ["00001", "00002", "00003", "00004"]
    assert subtotal[17:41] == "000006000000000000002613"
    assert trailer[17:29] == "000001000008"


def test_santander_payroll_rejects_invalid_beneficiary_and_wrapper_without_crashing(remittance):
    payment = payroll_payment(remittance)
    invalid_beneficiary = replace(payment, beneficiary=pagfor.IdentifiedParty("Empregado", "52998224725"))
    invalid_wrapper = pagfor.SantanderConventionalSegmentBPayment(object(), ())

    beneficiary_result = generate_payroll(replace(remittance, payments=(invalid_beneficiary,)))
    wrapper_result = generate_payroll(replace(remittance, payments=(invalid_wrapper,)))

    assert [(error.field, error.reference) for error in beneficiary_result.errors] == [("beneficiary", payment.reference)]
    assert [(error.field, error.reference) for error in wrapper_result.errors] == [("payments", None)]


def test_santander_payroll_rejects_test_mode_and_more_than_49999_employees(remittance):
    payment = payroll_payment(remittance)

    test_mode = generate_payroll(replace(remittance, payments=(payment,), test_mode=True))
    oversized = generate_payroll(replace(remittance, payments=(payment,) * 50000))

    assert [(error.field, error.reference) for error in test_mode.errors] == [("test_mode", None)]
    assert [(error.field, error.reference) for error in oversized.errors] == [("payments", None)]


def external(payment, method, chamber, purpose):
    beneficiary = payment.beneficiary
    return replace(payment, beneficiary=replace(beneficiary, bank_account=replace(beneficiary.bank_account,
                   bank_code="001")), transfer_method=method, clearing_house_code=chamber, transfer_code=purpose)


def payment_account_ted(remittance):
    account = BankAccount("001", "", "", "", "", account_type="02", payment_account_number="00000000000000004567")
    beneficiary = Beneficiary("Conta de Pagamento", "01234567890", account)
    return AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "CONTA-PAG-01", "018", "TED", "00010")


def test_santander_ted_payment_account_writes_c23_with_physical_abc_sequence(remittance):
    result = generate(replace(remittance, payments=(payment_account_ted(remittance),)))

    assert result.errors == ()
    header, batch, a, b, c, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, a, b, c, subtotal, trailer))
    assert batch[:17] == "03300011C2303031 "
    assert a[:23] == "0330001300001A000018001"
    assert a[23:43] == "00000 " + "0" * 12 + "  "
    assert a[43:93] == "CONTA DE PAGAMENTO".ljust(30) + "CONTA-PAG-01".ljust(20)
    assert a[217:224] == "  00010"
    assert b[:32] == "0330001300002B   100001234567890"
    assert c[:17] == "0330001300003C   "
    assert c[17:127] == "0" * 110
    assert c[127:147] == "00000000000000004567"
    assert c[147:] == " " * 93
    assert subtotal[17:41] == "000005000000000000002513"
    assert trailer[17:29] == "000001000007"


def test_santander_ted_payment_account_keeps_sequences_and_total_for_two_payments(remittance):
    first = payment_account_ted(remittance)
    second = replace(first, amount=Decimal("0.01"), reference="CONTA-PAG-02")

    result = generate(replace(remittance, payments=(first, second)))

    assert result.errors == ()
    _, batch, *details, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and batch[:17] == "03300011C2303031 "
    assert [row[8:13] for row in details] == ["00001", "00002", "00003", "00004", "00005", "00006"]
    assert "".join(row[13] for row in details) == "ABCABC"
    assert subtotal[17:41] == "000008000000000000002514"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize("account_changes,payment_changes,field", [
    ({"payment_account_number": None}, {}, "payment_account_number"),
    ({"payment_account_number": "1" * 19}, {}, "payment_account_number"),
    ({"payment_account_number": "A" * 20}, {}, "payment_account_number"),
    ({"bank_code": "033"}, {}, "bank_code"),
    ({}, {"clearing_house_code": "810"}, "clearing_house_code"),
    ({}, {"transfer_method": "DOC", "clearing_house_code": "700", "transfer_code": "07"}, "transfer_method"),
    ({}, {"ispb": "12345678"}, "ispb"),
])
def test_santander_ted_payment_account_rejects_invalid_route_atomically(
        remittance, account_changes, payment_changes, field):
    first = payment_account_ted(remittance)
    account = replace(first.beneficiary.bank_account, **account_changes)
    invalid = replace(first, beneficiary=replace(first.beneficiary, bank_account=account), reference="CONTA-INVALID", **payment_changes)

    result = generate(replace(remittance, payments=(first, invalid)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "CONTA-INVALID")]


def test_santander_ted_payment_account_rejects_mixed_c20_and_maintenance(remittance):
    payment = payment_account_ted(remittance)
    conventional_ted = external(remittance.payments[0], "TED", "018", "00010")

    mixed = generate(replace(remittance, payments=(payment, conventional_ted)))
    scheduled = generate(replace(remittance, payments=(pagfor.SantanderScheduleInstruction(payment, "RET-01", "block"),)))

    assert mixed.content is None and mixed.errors[0].field == "payments"
    assert scheduled.content is None and scheduled.errors[0].field == "original_payment"


def test_santander_ted_payment_account_rejects_more_than_33333_guides(remittance):
    payment = payment_account_ted(remittance)

    result = generate(replace(remittance, payments=(payment,) * 33334))

    assert result.content is None
    assert result.errors[0].field == "payments"
    assert "33333" in result.errors[0].message


@pytest.mark.parametrize("method,chamber,purpose,wire", [
    ("DOC", "700", "07", "07     "), ("TED", "018", "00010", "  00010"),
])
def test_external_transfer(remittance, method, chamber, purpose, wire):
    payment = external(remittance.payments[0], method, chamber, purpose)
    result = generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    _, lot, a, *_ = result.content.decode("ascii").splitlines()
    assert lot[11:16] == "03031"
    assert a[17:23] == chamber + "001"
    assert a[217:224] == wire


def test_invalid_second_payment_rejects_whole_file(remittance):
    first, = remittance.payments
    ted = external(first, "TED", "018", "00010")
    doc = external(first, "DOC", "700", "07")
    for valid, invalid, field in [
        (first, replace(first, amount=Decimal("1.234")), "amount"),
        (first, replace(first, clearing_house_code="018"), "clearing_house_code"),
        (ted, replace(ted, transfer_code=None), "transfer_code"),
        (doc, replace(doc, clearing_house_code="018"), "clearing_house_code"),
        (first, ted, "transfer_method"), (ted, doc, "transfer_method"),
    ]:
        result = generate(replace(remittance, payments=(valid, replace(invalid, reference="INV-2"))))
        assert result.content is None
        diagnostic, = result.errors
        assert (diagnostic.code, diagnostic.field, diagnostic.reference) == ("invalid_field", field, "INV-2")


def test_invalid_envelope(remittance):
    company = remittance.company
    for invalid, field in [
        (None, "remittance"), (replace(remittance, test_mode=True), "test_mode"),
        (replace(remittance, sequence=0), "sequence"), (replace(remittance, generated_at=None), "generated_at"),
        (replace(remittance, payments=()), "payments"), (replace(remittance, payments=(None,)), "payments"),
        (replace(remittance, payments=remittance.payments * 50000), "payments"),
        (replace(remittance, company=replace(company, agreement_code="X")), "agreement_code"),
        (replace(remittance, company=replace(company, bank_account=replace(company.bank_account, bank_code="001"))),
         "bank_code"),
    ]:
        result = generate(invalid)
        assert result.content is None
        assert result.errors[0].field == field
