from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pagfor
import pagfor.santander as santander
import pytest


CPF = "52998224725"
CNPJ = "01234567000189"
DAY = date(2026, 12, 15)

PAYMENT = pagfor.AccountPayment(
    pagfor.Beneficiary("João", CPF, pagfor.BankAccount("033", "123", "4", "4567", "8")),
    DAY,
    D("25.13"),
    "SANT-B-01",
    "000",
)


def remittance(*payments):
    company = pagfor.Company(
        "Comércio CE", CNPJ, pagfor.BankAccount("033", "1234", "5", "318", "9"), "00331234000000003984",
    )
    return pagfor.PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), payments)


def generate(*payments):
    return pagfor.SantanderPagForGenerator().generate(remittance(*payments))


def conventional_b(**changes):
    return replace(
        pagfor.SantanderConventionalSegmentB(
            CPF,
            pagfor.PostalAddress(
                "Rua São José", "42", "Fortaleza", "60000000", "CE", complement="Sala 7", neighborhood="Centro",
            ),
            due_date=date(2026, 12, 20),
            amount=D("123.45"),
            abatement=D("1.20"),
            discount=D("0.34"),
            interest=D("0.56"),
            penalty=D("0.78"),
            government_unit_code=42,
        ),
        **changes,
    )


def neutral_b():
    return pagfor.SantanderConventionalSegmentB(
        CPF, pagfor.PostalAddress("", "", "", "", ""),
    )


def test_santander_conventional_segment_b_writes_acbr_fields_after_a():
    result = generate(pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (conventional_b(),)))

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2001031 "
    assert a[8:14] == "00001A"
    assert b == (
        "0330001300002B" + " " * 3 + "1" + CPF.zfill(14)
        + "RUA SAO JOSE".ljust(30) + "00042" + "SALA 7".ljust(15) + "CENTRO".ljust(15)
        + "FORTALEZA".ljust(20) + "60000000CE" + "20122026"
        + "000000000012345000000000000120000000000000034000000000000056000000000000078"
        + "0000" + " " * 11 + "00042" + " N" + " " * 8
    )
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_santander_conventional_segment_b_preserves_plain_account_bytes_with_neutral_b():
    baseline = generate(PAYMENT)
    configured = generate(pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (neutral_b(),)))

    assert baseline.errors == configured.errors == ()
    assert configured.content == baseline.content


def test_santander_conventional_segment_b_writes_cnpj_registration_indicator():
    result = generate(pagfor.SantanderConventionalSegmentBPayment(
        PAYMENT, (conventional_b(tax_id=CNPJ),),
    ))

    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[17:32] == "2" + CNPJ


def test_santander_conventional_segment_b_allows_omission_and_repetition_with_physical_sequences():
    omitted = generate(pagfor.SantanderConventionalSegmentBPayment(PAYMENT, ()))
    assert omitted.errors == ()
    _, _, a, subtotal, trailer = omitted.content.decode("ascii").splitlines()
    assert a[8:14] == "00001A"
    assert subtotal[17:41] == "000003000000000000002513"
    assert trailer[17:29] == "000001000005"

    second = replace(PAYMENT, amount=D("0.01"), reference="SANT-B-02")
    repeated = generate(
        pagfor.SantanderConventionalSegmentBPayment(
            PAYMENT, (conventional_b(), conventional_b(government_unit_code=43)),
        ),
        second,
    )
    assert repeated.errors == ()
    _, _, a1, b1, b2, a2, b3, subtotal, trailer = repeated.content.decode("ascii").splitlines()
    assert [record[8:14] for record in (a1, b1, b2, a2, b3)] == [
        "00001A", "00002B", "00003B", "00004A", "00005B",
    ]
    assert b2[225:230] == "00043"
    assert a2[73:93] == "SANT-B-02".ljust(20)
    assert subtotal[17:41] == "000007000000000000002514"
    assert trailer[17:29] == "000001000009"


def test_santander_conventional_segment_b_precedes_c_for_ted_payment_account():
    account = pagfor.BankAccount("001", "", "", "", "", account_type="02", payment_account_number="00000000000000004567")
    payment_account = pagfor.AccountPayment(
        pagfor.Beneficiary("Conta de Pagamento", CPF, account), DAY, D("25.13"), "SANT-C-01", "018", "TED", "00010",
    )
    result = generate(pagfor.SantanderConventionalSegmentBPayment(
        payment_account, (conventional_b(), conventional_b(government_unit_code=43)),
    ))

    assert result.errors == ()
    _, batch, a, b1, b2, c, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2303031 "
    assert [record[8:14] for record in (a, b1, b2, c)] == ["00001A", "00002B", "00003B", "00004C"]
    assert c[127:147] == "00000000000000004567"
    assert subtotal[17:41] == "000006000000000000002513"
    assert trailer[17:29] == "000001000008"


def test_santander_conventional_segment_b_is_preserved_in_supported_schedule_maintenance():
    ted = replace(
        PAYMENT,
        beneficiary=replace(PAYMENT.beneficiary, bank_account=replace(PAYMENT.beneficiary.bank_account, bank_code="001")),
        clearing_house_code="018",
        transfer_method="TED",
        transfer_code="00010",
    )
    wrapped = pagfor.SantanderConventionalSegmentBPayment(ted, (conventional_b(),))
    result = generate(pagfor.SantanderScheduleInstruction(wrapped, "SANT-B-RET", "block"))

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2003031 "
    assert a[14:17] == "510" and a[134:154] == "SANT-B-RET".ljust(20)
    assert b[8:14] == "00002B" and b[225:230] == "00042"
    assert subtotal[17:41] == "000004000000000000002513"
    assert trailer[17:29] == "000001000006"


def test_santander_conventional_segment_b_allows_omission_in_supported_schedule_maintenance():
    wrapped = pagfor.SantanderConventionalSegmentBPayment(PAYMENT, ())
    result = generate(pagfor.SantanderScheduleInstruction(wrapped, "SANT-B-SEM", "unblock"))

    assert result.errors == ()
    _, batch, a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "03300011C2001031 "
    assert a[14:17] == "511" and a[134:154] == "SANT-B-SEM".ljust(20)
    assert subtotal[17:41] == "000003000000000000002513"
    assert trailer[17:29] == "000001000005"


def test_santander_conventional_segment_b_is_preserved_by_multilot_generation():
    first = remittance(pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (conventional_b(),)))
    second = remittance(pagfor.SantanderConventionalSegmentBPayment(
        replace(PAYMENT, reference="SANT-B-02"), (),
    ))
    result = pagfor.SantanderPagForGenerator().generate_batches((first, second))

    assert result.errors == ()
    header, first_batch, first_a, first_b, first_trailer, second_batch, second_a, second_trailer, trailer = (
        result.content.decode("ascii").splitlines()
    )
    assert header[:8] == "03300000"
    assert (first_batch[3:7], second_batch[3:7]) == ("0001", "0002")
    assert (first_a[8:14], first_b[8:14], second_a[8:14]) == ("00001A", "00002B", "00001A")
    assert (first_trailer[17:23], second_trailer[17:23], trailer[17:29]) == ("000004", "000003", "000002000009")


@pytest.mark.parametrize(("wrapped", "field", "reference"), [
    (lambda: pagfor.SantanderConventionalSegmentBPayment(PAYMENT, [conventional_b()]), "segments_b", PAYMENT.reference),
    (lambda: pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (object(),)), "segments_b", PAYMENT.reference),
    (lambda: pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (conventional_b(address=None),)), "address", PAYMENT.reference),
    (lambda: pagfor.SantanderConventionalSegmentBPayment(PAYMENT, (conventional_b(tax_id="123"),)), "tax_id", PAYMENT.reference),
])
def test_santander_conventional_segment_b_rejects_invalid_content_atomically(wrapped, field, reference):
    result = generate(wrapped())

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_santander_conventional_segment_b_rejects_pix_parent_atomically():
    pix = pagfor.PixTransferPayment(PAYMENT.beneficiary, DAY, D("25.13"), "SANT-PIX-B", "pix@example.com")
    result = generate(pagfor.SantanderConventionalSegmentBPayment(pix, (conventional_b(),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payment", pix.reference)]


def test_santander_conventional_segment_b_checks_physical_limit_before_company_formatting(monkeypatch):
    wrapped = pagfor.SantanderConventionalSegmentBPayment(
        PAYMENT, (conventional_b(), conventional_b(government_unit_code=43)),
    )

    def unexpected_company_fields(*args, **kwargs):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(santander, "_MAX_ACCOUNT_DETAIL_RECORDS", 2, raising=False)
    monkeypatch.setattr(santander, "_company_fields", unexpected_company_fields)
    result = generate(wrapped)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", PAYMENT.reference)]
