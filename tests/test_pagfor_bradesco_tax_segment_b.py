from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pagfor
import pagfor.bradesco as bradesco
import pytest


CPF = "52998224725"
CNPJ = "12345678000195"
DAY = date(2026, 12, 18)

GPS = pagfor.GpsPayment(
    "2100", "CNPJ", CNPJ, "João Previdência", "112026", D("120"), D("2"), D("1.45"), DAY, "GPS-B-01", "",
)
DARF = pagfor.DarfPayment(
    "1708", CPF, "João Receita", date(2026, 11, 30), "0075", D("99.01"), D("2.03"), D("0.04"),
    date(2026, 12, 20), DAY, "DARF-B-01", "",
)
DARF_SIMPLES = pagfor.DarfSimplesPayment(
    CPF, "João Receita", date(2026, 11, 30), D("100"), D("1"), D("1"), D("0"), D("0"), DAY,
    "SIMPLES-B-01", "",
)
GARE_SP = pagfor.GareSpPayment(
    tax_type="ICMS", revenue_code="0462", taxpayer_tax_id=CNPJ, taxpayer_name="Comércio Ceará",
    due_date=date(2026, 12, 15), state_registration="123456789012", label_number="54321", reference="112026",
    installment_number="3", revenue_amount=D("1234.56"), penalty_amount=D("7.89"), interest_amount=D("0.42"),
    payment_date=DAY, payer_reference="GARE-B-01", our_number="",
)


def generate(*payments):
    company = pagfor.Company(
        "Serviços do Ceará", CNPJ, pagfor.BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    remittance = pagfor.PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), payments)
    return pagfor.BradescoPagForGenerator().generate(remittance)


def tax_segment_b(**changes):
    return replace(
        pagfor.BradescoTaxSegmentB(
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
            document_code="DOC-42",
            notice=7,
            government_unit_code=42,
        ),
        **changes,
    )


def test_bradesco_tax_segment_b_writes_conventional_fields_after_n():
    result = generate(pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(),)))

    assert result.errors == ()
    _, batch, n, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "23700011C2217012 "
    assert n[8:14] == "00001N"
    assert b == (
        "2370001300002B" + " " * 3 + "1" + CPF.zfill(14)
        + "RUA SAO JOSE".ljust(30) + "00042" + "SALA 7".ljust(15) + "CENTRO".ljust(15)
        + "FORTALEZA".ljust(20) + "60000000CE" + "20122026"
        + "000000000012345000000000000120000000000000034000000000000056000000000000078"
        + "DOC-42".ljust(15) + "7" + "000042" + " " * 8
    )
    assert subtotal[17:41] == "000004000000000000012345"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("payment", [GPS, DARF, DARF_SIMPLES, GARE_SP])
def test_bradesco_tax_segment_b_is_available_for_each_supported_tax_guide(payment):
    """Catches coverage that works for N1 but silently drops B for N2, N3, or N4."""
    result = generate(pagfor.BradescoTaxSegmentBPayment(payment, (tax_segment_b(),)))

    assert result.errors == ()
    _, _, n, b, *_ = result.content.decode("ascii").splitlines()
    assert (n[8:14], b[8:14]) == ("00001N", "00002B")
    assert b[14:32] == " " * 3 + "1" + CPF.zfill(14)


def test_bradesco_tax_segment_b_writes_cnpj_registration_indicator():
    """Catches CNPJ being serialized with the CPF registration indicator."""
    result = generate(pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(tax_id=CNPJ),)))

    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[17:32] == "2" + CNPJ


def test_bradesco_tax_segment_b_uses_physical_sequence_and_does_not_change_total():
    """Catches B records changing the next N sequence or being summed as a payment."""
    second = replace(GPS, payer_reference="GPS-B-02")
    result = generate(
        pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(), tax_segment_b(document_code="DOC-43"))),
        second,
    )

    assert result.errors == ()
    _, _, n1, b1, b2, n2, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [record[8:14] for record in (n1, b1, b2, n2)] == ["00001N", "00002B", "00003B", "00004N"]
    assert n2[17:37] == "GPS-B-02".ljust(20)
    assert subtotal[17:41] == "000006000000000000024690"
    assert trailer[17:29] == "000001000008"


def test_bradesco_tax_segment_b_trims_document_code_and_writes_source_defaults():
    """Catches a source-incompatible document code and optional numeric fields."""
    result = generate(pagfor.BradescoTaxSegmentBPayment(
        GPS,
        (tax_segment_b(
            due_date=None, amount=D("0"), abatement=D("0"), discount=D("0"), interest=D("0"), penalty=D("0"),
            document_code=" DOC-42 ", notice=0, government_unit_code=0,
        ),),
    ))

    assert result.errors == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[127:135] == "0" * 8
    assert b[135:210] == "0" * 75
    assert b[210:225] == "DOC-42".ljust(15)
    assert b[225:232] == "0" + "000000"


@pytest.mark.parametrize(("wrapped", "field", "reference"), [
    (lambda: pagfor.BradescoTaxSegmentBPayment(GPS, ()), "segments_b", GPS.payer_reference),
    (lambda: pagfor.BradescoTaxSegmentBPayment(GPS, (object(),)), "segments_b", GPS.payer_reference),
    (lambda: pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(address=None),)), "address", GPS.payer_reference),
    (lambda: pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(tax_id="123"),)), "tax_id", GPS.payer_reference),
])
def test_bradesco_tax_segment_b_rejects_invalid_wrapper_atomically(wrapped, field, reference):
    """Catches invalid B content producing a partial tax remittance."""
    result = generate(wrapped())

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_bradesco_tax_segment_b_rejects_schedule_maintenance_atomically():
    """Catches schedule maintenance silently dropping the B records."""
    instruction = pagfor.BradescoScheduleInstruction(
        pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(),)), "GPS-B-SCH", "cancel",
    )
    result = generate(instruction)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("original_payment", GPS.payer_reference)]


def test_bradesco_tax_segment_b_checks_physical_limit_before_formatting_company(monkeypatch):
    """Catches N plus B records crossing Bradesco's five-position detail sequence."""
    wrapped = pagfor.BradescoTaxSegmentBPayment(GPS, (tax_segment_b(), tax_segment_b(document_code="DOC-43")))

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(bradesco, "_MAX_ACCOUNT_DETAIL_RECORDS", 2, raising=False)
    monkeypatch.setattr(bradesco, "_company_fields", unexpected_company_fields)
    result = generate(wrapped)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", GPS.payer_reference)]
