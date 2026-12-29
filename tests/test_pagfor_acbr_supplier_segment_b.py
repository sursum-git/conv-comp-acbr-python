from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest
from pagfor import AccountPayment, BankAccount, Beneficiary, Company, PaymentRemittance, PostalAddress


def safra_remittance(*payments):
    origin = BankAccount("422", "112", " ", "45", "3", "X", account_type="27")
    return PaymentRemittance(
        Company("Indústria", "12345678000195", origin, "Saf-123"),
        8,
        datetime(2026, 12, 10, 9, 8, 7),
        payments,
    )


def account_payment(**changes):
    account = BankAccount("422", "4567", "9", "987654321012", "8", "Y")
    supplier = Beneficiary("João", "01234567890", account)
    values = {
        "beneficiary": supplier,
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "NF-1",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def cresol_remittance(*payments):
    origin = BankAccount("133", "1234", " ", "547", "6", "X")
    return PaymentRemittance(
        Company("Comércio Exemplo", "12345678000195", origin, "A-42"),
        78,
        datetime(2026, 12, 10, 9, 5, 3),
        payments,
    )


def cresol_account_payment(**changes):
    account = BankAccount("133", "4321", "1", "123", "8")
    supplier = Beneficiary("José", "01234567890", account)
    values = {
        "beneficiary": supplier,
        "payment_date": date(2026, 12, 15),
        "amount": Decimal("19.95"),
        "reference": "Ref-1234567890123456",
        "clearing_house_code": "000",
    }
    values.update(changes)
    return AccountPayment(**values)


def rich_segment(**changes):
    values = {
        "tax_id": "01234567890",
        "address": PostalAddress("Rua Um", "42", "São Paulo", "01001000", "SP", "Sala 1", "Centro"),
        "due_date": date(2026, 12, 18),
        "amount": Decimal("20.00"),
        "abatement": Decimal("1.50"),
        "discount": Decimal("0.25"),
        "interest": Decimal("0.10"),
        "penalty": Decimal("0.05"),
        "document_code": "NF-42",
        "government_unit_code": 123,
        "ispb": "01234567",
    }
    values.update(changes)
    return pagfor.AcbrSupplierSegmentB(**values)


def test_safra_acbr_supplier_segment_b_writes_the_rich_common_body_and_safra_tail():
    segment = rich_segment()
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), (segment,))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.errors == ()
    header, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [len(row) for row in (header, batch, a, b, subtotal, trailer)] == [240] * 6
    assert (a[:14], b[:14]) == ("4220001300001A", "4220001300002B")
    assert b[17:32] == "1" + "01234567890".zfill(14)
    assert b[32:127] == (
        "RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
        + "SAO PAULO".ljust(20) + "01001000" + "SP"
    )
    assert b[127:210] == (
        "18122026" + "000000000002000" + "000000000000150" + "000000000000025"
        + "000000000000010" + "000000000000005"
    )
    assert b[210:225] == "NF-42".ljust(15)
    assert b[225:] == " " + "000123" + "01234567"
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"


def test_acbr_supplier_segment_b_empty_list_omits_b_without_changing_the_account_a():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), ())

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.errors == ()
    assert [(warning.code, warning.field, warning.reference) for warning in result.warnings] == [
        ("beneficiary_document_not_transmitted", "tax_id", "NF-1")
    ]
    header, batch, a, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert [len(row) for row in (header, batch, a, subtotal, trailer)] == [240] * 5
    assert a[:43] == "4220001300001A0000004220456799876543210128Y"
    assert a[43:93] == "JOAO".ljust(30) + "NF-1".ljust(20)
    assert subtotal[17:41] == "000003000000000000001995"
    assert trailer[17:29] == "000001000005"


@pytest.mark.parametrize("generator,remittance,payment", [
    (pagfor.SafraPagForGenerator, safra_remittance, account_payment),
    (pagfor.CresolPagForGenerator, cresol_remittance, cresol_account_payment),
])
def test_rich_b_document_warning_and_multilots(generator, remittance, payment):
    original = payment()
    matching = rich_segment(ispb=None)
    differing = rich_segment(tax_id="12345678901", ispb=None)
    absent = pagfor.AcbrSupplierSegmentBPayment(original, ())
    other = pagfor.AcbrSupplierSegmentBPayment(original, (differing,))
    included = pagfor.AcbrSupplierSegmentBPayment(original, (differing, matching))
    for wrapped in (absent, other):
        result = generator().generate(remittance(wrapped))
        assert not result.errors
        assert [(w.code, w.field, w.reference) for w in result.warnings] == [
            ("beneficiary_document_not_transmitted", "tax_id", original.reference)
        ]
    assert generator().generate(remittance(included)).warnings == ()

    combined = generator().generate_batches((remittance(included), remittance(absent), remittance(other)))
    assert not combined.errors
    assert [w.code for w in combined.warnings] == ["beneficiary_document_not_transmitted"] * 2
    assert [w.reference for w in combined.warnings] == [original.reference] * 2


def test_rich_b_warning_is_preserved_when_wrapped_by_segment_c():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(cresol_account_payment(), ())
    with_c = pagfor.AcbrSupplierSegmentCPayment(wrapped, (pagfor.Cnab240Retention(),))
    result = pagfor.CresolPagForGenerator().generate(cresol_remittance(with_c))
    assert not result.errors
    assert [w.code for w in result.warnings] == ["beneficiary_document_not_transmitted"]


def test_acbr_supplier_segment_b_counts_each_rich_b_physically_but_sums_only_a_amounts():
    first = pagfor.AcbrSupplierSegmentBPayment(account_payment(), (rich_segment(), rich_segment(document_code="NF-43")))
    second = pagfor.AcbrSupplierSegmentBPayment(
        account_payment(reference="NF-2", amount=Decimal("0.05")), (rich_segment(document_code="NF-44"),),
    )

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(first, second))

    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004A", "00005B"]
    assert rows[-2][17:41] == "000007000000000000002000"
    assert rows[-1][17:29] == "000001000009"


@pytest.mark.parametrize(("method", "chamber", "purpose"), [("TED", "018", "00010"), ("DOC", "700", "07")])
def test_safra_acbr_supplier_segment_b_external_transfers_leave_ispb_blank(method, chamber, purpose):
    beneficiary = Beneficiary("João", "01234567890", BankAccount("341", "4567", "9", "987654321012", "8", "Y"))
    payment = account_payment(
        beneficiary=beneficiary,
        clearing_house_code=chamber,
        transfer_method=method,
        transfer_code=purpose,
    )
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, (rich_segment(ispb=None),))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.errors == ()
    assert result.content.decode("ascii").splitlines()[3][225:] == " " + "000123" + " " * 8


@pytest.mark.parametrize("ispb_source", ["payment", "segment"])
@pytest.mark.parametrize(("method", "chamber", "purpose"), [("TED", "018", "00010"), ("DOC", "700", "07")])
def test_safra_acbr_supplier_segment_b_external_transfers_reject_ispb(ispb_source, method, chamber, purpose):
    beneficiary = Beneficiary("João", "01234567890", BankAccount("341", "4567", "9", "987654321012", "8", "Y"))
    payment = account_payment(
        beneficiary=beneficiary, clearing_house_code=chamber, transfer_method=method, transfer_code=purpose,
        ispb="01234567" if ispb_source == "payment" else None,
    )
    segment = rich_segment(ispb="01234567" if ispb_source == "segment" else None)
    result = pagfor.SafraPagForGenerator().generate(
        safra_remittance(pagfor.AcbrSupplierSegmentBPayment(payment, (segment,)))
    )
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("ispb", "NF-1")]


@pytest.mark.parametrize("segment_ispbs,accepted", [
    ((), False), ((None,), False), (("12345678",), True),
    (("12345678", "12345678"), True), (("12345678", "87654321"), False),
])
def test_safra_rich_segments_must_preserve_payment_ispb(segment_ispbs, accepted):
    payment = account_payment(ispb="12345678")
    wrapped = pagfor.AcbrSupplierSegmentBPayment(payment, tuple(rich_segment(ispb=x) for x in segment_ispbs))
    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))
    if accepted:
        assert result.errors == ()
        assert all(row[232:240] == b"12345678" for row in result.content.splitlines() if row[13:14] == b"B")
    else:
        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("ispb", "NF-1")]


def test_acbr_supplier_segment_b_rejects_invalid_list_without_partial_file():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), [])

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("segments_b", "NF-1")


def test_acbr_supplier_segment_b_rejects_more_than_99999_physical_details():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), (rich_segment(),) * 99999)

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


@pytest.mark.parametrize(("segment", "field"), [
    (rich_segment(tax_id="12"), "tax_id"),
    (rich_segment(address="endereço inválido"), "address"),
    (rich_segment(amount=Decimal("0.001")), "amount"),
    (rich_segment(document_code="X" * 16), "document_code"),
    (rich_segment(government_unit_code=1_000_000), "government_unit_code"),
    (rich_segment(ispb="A2345678"), "ispb"),
])
def test_safra_acbr_supplier_segment_b_invalid_data_rejects_the_entire_file(segment, field):
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), (segment,))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "NF-1")


def test_safra_acbr_supplier_segment_b_rejects_a_notice_that_its_tail_cannot_serialize():
    wrapped = pagfor.AcbrSupplierSegmentBPayment(account_payment(), (rich_segment(beneficiary_notice="5"),))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("beneficiary_notice", "NF-1")


@pytest.mark.parametrize(("segment", "field"), [
    (rich_segment(ispb="01234567"), "ispb"),
    (rich_segment(ispb=None, beneficiary_notice="X"), "beneficiary_notice"),
])
def test_cresol_acbr_supplier_segment_b_rejects_fields_outside_its_tail(segment, field):
    wrapped = pagfor.AcbrSupplierSegmentBPayment(cresol_account_payment(), (segment,))

    result = pagfor.CresolPagForGenerator().generate(cresol_remittance(wrapped))

    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, "Ref-1234567890123456")


def test_acbr_supplier_segment_b_rejects_a_wrapper_without_an_account_payment():
    wrapped = pagfor.AcbrSupplierSegmentBPayment("not-an-account", (rich_segment(),))

    result = pagfor.SafraPagForGenerator().generate(safra_remittance(wrapped))

    assert result.content is None
    assert [error.field for error in result.errors] == ["payment"]


def test_cresol_acbr_supplier_segment_b_reuses_the_body_with_notice_and_unit_tail():
    segment = pagfor.AcbrSupplierSegmentB(
        tax_id="01234567000189",
        address=PostalAddress("Rua Dois", "7", "Belo Horizonte", "30110000", "MG", "Conjunto 2", "Centro"),
        due_date=date(2026, 12, 18),
        amount=Decimal("20.00"),
        document_code="DOC-133",
        government_unit_code=654321,
        beneficiary_notice="5",
    )
    wrapped = pagfor.AcbrSupplierSegmentBPayment(cresol_account_payment(), (segment,))

    result = pagfor.CresolPagForGenerator().generate(cresol_remittance(wrapped))

    assert result.errors == ()
    _, batch, a, b, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert batch[:17] == "13300011C2001045 "
    assert (a[:14], b[:14]) == ("1330001300001A", "1330001300002B")
    assert b[17:32] == "2" + "01234567000189"
    assert b[32:127] == (
        "RUA DOIS".ljust(30) + "00007" + "CONJUNTO 2".ljust(15) + "CENTRO".ljust(15)
        + "BELO HORIZONTE".ljust(20) + "30110000" + "MG"
    )
    assert b[127:210] == "18122026" + "000000000002000" + "0" * 60
    assert b[210:225] == "DOC-133".ljust(15)
    assert b[225:] == "5" + "654321" + " " * 8
    assert subtotal[17:41] == "000004000000000000001995"
    assert trailer[17:29] == "000001000006"
