from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import os
from pathlib import Path
import subprocess
import sys

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment,
    IdentifiedParty, IpvaPayment, PaymentRemittance,
)


DAY = date(2026, 12, 15)
ORIGIN = BankAccount("077", "1", "9", "3245", "8", "X")
COMPANY = Company("Indústria Exemplo", "12345678000195", ORIGIN, "")
BENEFICIARY = Beneficiary("João", "01234567890", replace(ORIGIN, account_number="987", branch_account_digit="Y"))
ACCOUNT = AccountPayment(BENEFICIARY, DAY, Decimal("10.19"), "abc-1234567890123456", "000")
BOLETO = BoletoPayment(
    "341" + "9" * 41, "Loja Comércio", DAY, Decimal("20.00"), Decimal("0.25"), Decimal("0.05"),
    DAY, Decimal("19.80"), "Fat-01", "Nosso-01", IdentifiedParty(COMPANY.name, COMPANY.tax_id),
    IdentifiedParty("João", "01234567890"),
)


def remittance(*payments):
    return PaymentRemittance(COMPANY, 42, datetime(2026, 12, 10, 9, 8, 7), payments)


def generate(envelope):
    return pagfor.InterPagForGenerator().generate(envelope)


def test_legacy_inter_rejects_unrepresented_account_ispb():
    payment = replace(ACCOUNT, ispb="12345678")
    result = generate(remittance(payment))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("ispb", payment.reference)]


def pix_remittance(*payments):
    company = replace(COMPANY, bank_account=replace(ORIGIN, branch_account_digit=None))
    return replace(remittance(*payments), company=company)


PIX = pagfor.PixTransferPayment(IdentifiedParty("João", "01234567890"), DAY, Decimal("10.19"),
                                "Pedido42", "01234567890")
PIX_BANKING_BENEFICIARY = Beneficiary(
    "Fornecedor Pix", "12345678000195", BankAccount("341", "1234", "5", "987654321", "7", None, "01"),
)
PIX_BANKING = pagfor.PixTransferPayment(
    PIX_BANKING_BENEFICIARY, DAY, Decimal("10.19"), "Pix B05 1", None, pix_txid="TXID B05", ispb="01234567",
)


def gps():
    return GpsPayment(
        "2100", "NIT_PIS_PASEP", "12345678901", "Comércio Sul", "112026", Decimal("14.30"),
        Decimal("1.70"), Decimal("0.25"), DAY, "GPS-100", "BANCO-100",
    )


def darf():
    return DarfPayment(
        "0561", "12345678000195", "Comércio Sul", date(2026, 11, 30), "00000000000012345",
        Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), DAY,
        "DARF-100", "BANCO-101",
    )


def darf_simples():
    return DarfSimplesPayment(
        "12345678000195", "Comércio Sul", date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
        Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), DAY, "DAS-100", "BANCO-102",
    )


def darj():
    return DarjPayment(
        "59", "01234567890", "Comércio Sul", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", DAY, "DARJ-100", "BANCO-100",
    )


def ipva():
    return IpvaPayment(
        "123456", "12345678000195", "Comércio Sul", "2026", "123456789", "CE", "12345", "ABC1234", "3",
        "012345678901", Decimal("102.50"), DAY, "IPVA-100", "BANCO-110",
    )


@pytest.mark.parametrize("key,document,code,address", [
    ("+14155552671", "01234567890", "01", "+14155552671"),
    ("Caixa@Exemplo.com", "01234567890", "02", "caixa@exemplo.com"),
    ("Caixa+NF.123@Exemplo.com", "01234567890", "02", "caixa+nf.123@exemplo.com"),
    ("01234567890", "01234567890", "03", ""),
    ("12ABC34501DE35", "12ABC34501DE35", "03", ""),
    ("AABBCCDD-1122-3344-5566-778899AABBCC", "12345678000195", "04", "aabbccdd-1122-3344-5566-778899aabbcc"),
])
def test_pix_uses_official_inter_v121_file_and_batch(key, document, code, address):
    first = replace(PIX, beneficiary=IdentifiedParty("João", document), pix_key=key, pix_txid="Z" * 35,
                    ispb="01234567", reference="")
    second = replace(PIX, beneficiary=BENEFICIARY, amount=Decimal("0.81"))
    envelope = pix_remittance(first, second)
    envelope = replace(envelope, company=replace(envelope.company, tax_id="12ABC34501DE35"))
    result = generate(envelope)
    assert result.errors == ()
    *rows, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in rows)
    header, batch, a, b, a2, b2, subtotal, trailer = rows
    assert header[163:171] == "10701600" and batch[:17] == "07700011C2045046 "
    assert header[17:72] == batch[17:72] == "212ABC34501DE35" + " " * 20 + "0000190000000032458 "
    assert a[:93] == "0770001300001A000" + "0" * 25 + " " + "0" * 30 + " " * 20
    assert a[93:177] == "15122026BRL" + "0" * 15 + "000000000001019" + " " * 20 + "0" * 23
    padded = document.zfill(14)
    assert a[177:] == padded + "0" * 10 + " " * 39
    assert b[:18] == "0770001300002B" + code + " " + ("1" if len(document) == 11 else "2")
    assert b[18:32] == (padded if code == "03" else " " * 14)
    assert b[32:] == "Z" * 35 + " " * 60 + address.ljust(99) + " " * 6 + "01234567"
    assert a2[8:73] == "00003" + a[13:73] and a2[73:93] == "Pedido42".ljust(20)
    assert b2[8:17] == "00004B03 " and b2[32:] == " " * 200 + "00000000"
    assert subtotal[17:] == "000006000000000000001100" + "0" * 18 + " " * 181
    assert trailer[17:] == "000001000008" + " " * 211


@pytest.mark.parametrize("field,value", [
    ("pix_txid", "X" * 36), ("message", "Mensagem"), ("ispb", "1234"),
    ("pix_key", "98765432100"), ("pix_key", "a@b"), ("beneficiary", IdentifiedParty("", "inválido")),
])
def test_pix_invalid_second_payment(field, value):
    second = replace(PIX, reference="invalido", **{field: value})
    result = generate(pix_remittance(PIX, second))
    expected = "tax_id" if field == "beneficiary" else field
    assert result.content is None and [(e.field, e.reference) for e in result.errors] == [(expected, "invalido")]


@pytest.mark.parametrize("field", ["reference", "pix_txid"])
@pytest.mark.parametrize("value", ["NF?123", "NF#123", "NFÁ123"])
def test_inter_pix_rejects_special_characters_in_free_identifiers(field, value):
    invalid = replace(PIX, **{field: value})
    result = generate(pix_remittance(PIX, invalid))
    assert result.content is None
    assert [(e.field, e.reference) for e in result.errors] == [(field, invalid.reference)]


def test_inter_pix_allows_spaces_between_words_in_free_identifiers():
    payment = replace(PIX, reference="Pedido 42", pix_txid="Nota XYZ 9")
    result = generate(pix_remittance(payment))
    assert result.errors == ()
    a, b = result.content.split(b"\r\n")[2:4]
    assert a[73:93] == b"Pedido 42".ljust(20) and b[32:67] == b"Nota XYZ 9".ljust(35)


def test_pix_banking_data_uses_official_inter_v121_b05_layout():
    second = replace(
        PIX_BANKING,
        beneficiary=replace(
            PIX_BANKING_BENEFICIARY,
            bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account, account_type="03", account_number="42"),
        ),
        amount=Decimal("0.81"), reference="Pix B05 2", pix_txid=None, ispb="00000000",
    )
    result = generate(pix_remittance(PIX_BANKING, second))
    assert result.errors == ()
    *rows, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in rows)
    header, batch, a, b, a2, b2, subtotal, trailer = rows
    assert header[163:171] == "10701600" and batch[:17] == "07700011C2045046 "
    assert a[:17] == "0770001300001A000"
    assert a[17:43] == "0003410123450009876543217 "
    assert a[43:73] == "FORNECEDOR PIX".ljust(30) and a[73:93] == "Pix B05 1".ljust(20)
    assert a[177:] == "12345678000195" + "01234567" + "01" + " " * 39
    assert b[:32] == "0770001300002B05 212345678000195"
    assert b[32:] == "TXID B05".ljust(35) + " " * 165 + "01234567"
    assert a2[8:43] == "00003A0000003410123450000000000427 "
    assert a2[43:93] == "FORNECEDOR PIX".ljust(30) + "Pix B05 2".ljust(20)
    assert a2[177:] == "12345678000195" + "00000000" + "03" + " " * 39
    assert b2[:32] == "0770001300004B05 212345678000195"
    assert b2[32:] == " " * 200 + "00000000"
    assert subtotal[17:] == "000006000000000000001100" + "0" * 18 + " " * 181
    assert trailer[17:] == "000001000008" + " " * 211


def test_inter_pix_banking_data_accepts_payment_account_type_in_segment_a():
    payment = replace(
        PIX_BANKING,
        beneficiary=replace(
            PIX_BANKING_BENEFICIARY,
            bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account, account_type="02"),
        ),
    )
    result = generate(pix_remittance(payment))
    assert result.errors == ()
    _, _, a, b, *_ = result.content.decode("ascii").split("\r\n")
    assert a[199:201] == "02" and b[13:17] == "B05 " and b[127:226] == " " * 99


@pytest.mark.parametrize("changes,field", [
    ({"beneficiary": IdentifiedParty("Fornecedor", "12345678000195")}, "beneficiary"),
    ({"ispb": None}, "ispb"), ({"ispb": "1234"}, "ispb"), ({"message": "Aviso"}, "message"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               account_type=None))}, "account_type"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               bank_code="000"))}, "bank_code"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               branch_number="0"))}, "branch_number"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               account_number="0"))}, "account_number"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               branch_account_digit="0"))}, "branch_account_digit"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               branch_digit=" "))}, "branch_digit"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               branch_digit="X"))}, "branch_digit"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               account_digit="X"))}, "account_digit"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               account_digit="@"))}, "account_digit"),
    ({"beneficiary": replace(PIX_BANKING_BENEFICIARY, bank_account=replace(PIX_BANKING_BENEFICIARY.bank_account,
                                                                               payment_account_number="123"))},
     "payment_account_number"),
])
def test_inter_pix_banking_data_rejects_invalid_second_payment_atomically(changes, field):
    invalid = replace(PIX_BANKING, reference="Pix B05 invalido", **changes)
    result = generate(pix_remittance(PIX_BANKING, invalid))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, "Pix B05 invalido")]


@pytest.mark.parametrize("changes,field", [
    ({"tax_id": "01234567890"}, "tax_id"), ({"agreement_code": "123"}, "agreement_code"),
    ({"bank_account": replace(ORIGIN, branch_number="2")}, "branch_number"),
    ({"bank_account": replace(ORIGIN, branch_digit="X")}, "branch_digit"),
    ({"bank_account": replace(ORIGIN, account_digit="X")}, "account_digit"),
    ({"bank_account": ORIGIN}, "branch_account_digit"),
])
def test_pix_checks_inter_origin(changes, field):
    base = pix_remittance(PIX)
    result = generate(replace(base, company=replace(base.company, **changes)))
    assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("payments", [(PIX, ACCOUNT), (ACCOUNT, PIX), (PIX, BOLETO), (BOLETO, PIX)])
def test_pix_rejects_mixed_batches(payments):
    result = generate(pix_remittance(*payments))
    last = payments[-1]
    reference = last.payer_reference if isinstance(last, BoletoPayment) else last.reference
    assert result.content is None and [(e.field, e.reference) for e in result.errors] == [("payments", reference)]


def records(*payments):
    result = generate(remittance(*payments))
    assert result.errors == ()
    *lines, final = result.content.decode("ascii").split("\r\n")
    assert final == ""
    assert all(len(line) == 240 for line in lines)
    return lines


@pytest.mark.parametrize(("payment_factory", "form", "total", "revenue", "registration", "complement"), [
    (
        gps, "17", 1625, "2100  ", "03",
        "12345678901".zfill(14) + "17" + "112026" + "000000000001430" + "000000000000170"
        + "000000000000025" + " " * 45,
    ),
    (
        darf, "16", 2050, "0561  ", "01",
        "12345678000195" + "16" + "30112026" + "00000000000012345" + "000000000002000"
        + "000000000000030" + "000000000000020" + "12122026" + " " * 18,
    ),
    (
        darf_simples, "18", 60200, "6106  ", "01",
        "12345678000195" + "18" + "30112026" + "000000001000000" + "0000600" + "000000000060000"
        + "000000000000120" + "000000000000080" + " " * 21,
    ),
])
def test_acbr_federal_tax_profile_writes_inter_n1_n2_and_n3(
    payment_factory, form, total, revenue, registration, complement,
):
    """Catches Inter using the supplier/Pix envelope instead of C/22/N1--N3."""
    payment = payment_factory()

    result = pagfor.InterPagForGenerator().generate(
        remittance(payment), tax_profile="acbr_compatibility",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == f"07700011C22{form}000 "
    assert detail[:17] == "0770001300001N000"
    assert detail[17:57] == payment.payer_reference.ljust(20) + payment.our_number.ljust(20)
    assert detail[57:87] == "COMERCIO SUL".ljust(30)
    assert detail[87:110] == "15122026" + f"{total:015d}"
    assert detail[110:116] == revenue
    assert detail[116:118] == registration
    assert detail[118:230] == complement
    assert detail[230:] == " " * 10
    assert subtotal[17:41] == f"000003{total:018d}"
    assert trailer[17:29] == "000001000005"


def test_inter_acbr_darj_profile_writes_inherited_n8_envelope():
    """Catches DARJ falling through the regular supplier route instead of inherited C/22/N8."""
    payment = darj()

    result = pagfor.InterPagForGenerator().generate(
        remittance(payment), darj_profile="acbr_compatibility",
    )

    assert result.errors == ()
    header, batch, detail, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(row) == 240 for row in (header, batch, detail, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == "07700011C2221000 "
    assert detail[:110] == (
        "0770001300001N000" + "DARJ-100".ljust(20) + "BANCO-100".ljust(20) + "COMERCIO SUL".ljust(30)
        + "15122026" + "000000000001234"
    )
    assert detail[110:240] == (
        "0059  0200001234567890123456780000000000ABC123"
        "00000000000107500000000000002200000000000010300000000000003420122026000003" + " " * 10
    )
    assert subtotal[17:41] == "000003000000000000001234"
    assert trailer[17:29] == "000001000005"


def test_inter_acbr_darj_profile_rejects_tax_profile():
    """Catches two incompatible Inter tax profiles silently selecting one output."""
    result = pagfor.InterPagForGenerator().generate(
        remittance(darj()), tax_profile="acbr_compatibility", darj_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.message) for error in result.errors] == [
        ("tax_profile", "Não combine tax_profile com darj_profile."),
    ]


@pytest.mark.parametrize(
    "tax_profile,darj_profile,field",
    [
        ("manual", "acbr_compatibility", "tax_profile"),
        ("acbr_compatibility", "manual", "darj_profile"),
    ],
)
def test_inter_validates_each_profile_before_reporting_a_conflict(tax_profile, darj_profile, field):
    """Catches an invalid profile being hidden by the mutually-exclusive profile check."""
    result = pagfor.InterPagForGenerator().generate(
        remittance(darj()), tax_profile=tax_profile, darj_profile=darj_profile,
    )

    assert result.content is None
    assert len(result.errors) == 1
    assert result.errors[0].field == field


def test_acbr_federal_tax_profile_is_explicit_and_preserves_default_inter_routes():
    """Catches an opt-in becoming implicit or changing a legacy supplier file."""
    generator = pagfor.InterPagForGenerator()

    missing = generator.generate(remittance(gps()))
    invalid = generator.generate(remittance(gps()), tax_profile="manual")
    default = generator.generate(remittance(ACCOUNT))
    explicit_none = generator.generate(remittance(ACCOUNT), tax_profile=None)

    assert missing.content is None and missing.errors[0].field == "payments"
    assert invalid.content is None and invalid.errors[0].field == "tax_profile"
    assert default.errors == explicit_none.errors == ()
    assert default.content == explicit_none.content


def test_acbr_federal_tax_profile_rejects_non_tax_modes_atomically():
    """O perfil tributário não pode gerar conta ou Pix."""
    generator = pagfor.InterPagForGenerator()
    for payment, reference in ((ACCOUNT, ACCOUNT.reference), (PIX, PIX.reference)):
        result = generator.generate(remittance(payment), tax_profile="acbr_compatibility")

        assert result.content is None
        assert [(error.field, error.reference) for error in result.errors] == [("payments", reference)]


def test_acbr_federal_tax_profile_rejects_dda_mixed_and_late_invalid_guide_atomically():
    """Catches output being started before exclusive N1--N3 validation completes."""
    generator = pagfor.InterPagForGenerator()
    invalid = replace(gps(), contributor_type="UNKNOWN", payer_reference="GPS-200")

    dda = generator.generate(remittance(gps()), tax_profile="acbr_compatibility", dda=True)
    mixed = generator.generate(remittance(gps(), darf()), tax_profile="acbr_compatibility")
    late_invalid = generator.generate(remittance(gps(), invalid), tax_profile="acbr_compatibility")

    assert dda.content is None and dda.errors[0].field == "dda"
    assert (mixed.errors[0].field, mixed.errors[0].reference) == ("payments", "DARF-100")
    assert (late_invalid.errors[0].field, late_invalid.errors[0].reference) == ("contributor_type", "GPS-200")


def test_acbr_federal_tax_profile_checks_guide_limit_before_serializing():
    """Catches an oversized tax batch allocating or writing a partial Inter file."""
    result = pagfor.InterPagForGenerator().generate(
        replace(remittance(), payments=(gps(),) * 100000), tax_profile="acbr_compatibility",
    )

    assert result.content is None and result.errors[0].field == "payments"


def test_account_batch_positions_and_physical_totals():
    header, batch, a, b, a2, b2, subtotal, trailer = records(ACCOUNT, replace(ACCOUNT, amount=Decimal("0.02")))
    assert header[:17] == "07700000" + " " * 9
    assert batch[:17] == "07700011C2001000 "
    for line in (header, batch):
        assert line[17:72] == "212345678000195" + " " * 20 + "0000190000000032458X"
        assert line[72:102] == "INDUSTRIA EXEMPLO".ljust(30)
    assert header[102:] == "BANCO INTER".ljust(40) + "11012202609080700004210301600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "0770001300001A0000000770000190000000009878Y"
    assert a[43:93] == "JOAO".ljust(30) + "abc-1234567890123456"
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001019"
    assert a[134:] == " " * 20 + "0" * 23 + " " * 52 + "0" + " " * 10
    assert b == ("0770001300002B   100001234567890" + " " * 30 + "00000" + " " * 50 +
                 "00000000  " + "0" * 83 + " " * 15 + "0" * 7 + " " * 8)
    assert [a2[8:14], b2[8:14]] == ["00003A", "00004B"]
    assert subtotal == "07700015" + " " * 9 + "000006000000000000001021" + "0" * 24 + " " * 175
    assert trailer == "07799999" + " " * 9 + "000001000008000000" + " " * 205


def external(method, chamber, purpose):
    beneficiary = replace(BENEFICIARY, bank_account=replace(BENEFICIARY.bank_account, bank_code="341"))
    return replace(ACCOUNT, beneficiary=beneficiary, transfer_method=method, transfer_code=purpose,
                   clearing_house_code=chamber)


@pytest.mark.parametrize("method,chamber,code,wire", [
    ("TED", "000", "00010", "  00010"), ("TED", "018", "00010", "  00010"), ("DOC", "700", "07", "07     "),
])
def test_interbank_forms(method, chamber, code, wire):
    _, batch, a, *_ = records(external(method, chamber, code))
    assert batch[9:16] == "2003000"
    assert a[17:23] == chamber + "341"
    assert a[217:224] == wire


@pytest.mark.parametrize("issuer,form", [("077", "30"), ("341", "31")])
def test_conventional_boleto_uses_issuer_and_writes_both_segments(issuer, form):
    boleto = replace(BOLETO, barcode=issuer + "9" * 41)
    _, batch, j, j52, j2, j52b, subtotal, trailer = records(boleto, boleto)
    assert batch[:17] == "07700011C20" + form + "000 "
    assert j[:61] == "0770001300001J000" + boleto.barcode
    assert j[61:99] == "LOJA COMERCIO".ljust(30) + "15122026"
    assert j[99:167] == "00000000000200000000000000002500000000000000515122026000000000001980"
    assert j[167:] == "0" * 15 + "FAT-01".ljust(20) + "Nosso-01".ljust(20) + "09" + " " * 16
    assert j52 == ("0770001300002J 0052" + "2012345678000195" + "INDUSTRIA EXEMPLO".ljust(40)
                   + "1000001234567890" + "JOAO".ljust(40) + "0" * 16 + " " * 93)
    assert (j2[8:14], j52b[8:19]) == ("00003J", "00004J 0052")
    assert subtotal[17:41] == "000006000000000000003960"
    assert trailer[17:29] == "000001000008"


def test_pix_j52_selects_qr_form_and_preserves_case():
    pix = replace(BOLETO, pix_key="Pix@Exemplo.com", pix_txid="Tx-9")
    _, batch, j, conventional, j52, j2, conventional2, j52b, subtotal, trailer = records(pix, pix)
    assert batch[9:16] == "2047000"
    assert [r[8:14] for r in (j, conventional, j52, j2, conventional2, j52b)] == [
        "00001J", "00002J", "00003J", "00004J", "00005J", "00006J",
    ]
    assert conventional[13:131] == j52[13:131]
    assert conventional[131:] == "0" * 16 + " " * 93
    assert j52[131:] == "Pix@Exemplo.com".ljust(79) + "Tx-9".ljust(30)
    assert subtotal[17:41] == "000008000000000000003960"
    assert trailer[17:29] == "000001000010"


def test_pix_rejects_more_than_99999_physical_details():
    pix = replace(BOLETO, pix_key="chave")
    result = generate(replace(remittance(pix), payments=(pix,) * 33334))
    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


@pytest.mark.parametrize("absent_txid", [None, ""])
def test_pix_without_txid_is_counted_and_written_with_blank_txid(absent_txid):
    key = "Ab" * 39 + "Z"
    pix = replace(BOLETO, pix_key=key, pix_txid=absent_txid)
    explicit = replace(pix, pix_txid="X" * 30)
    _, batch, _, conventional, qr, _, _, qr2, subtotal, trailer = records(pix, explicit)
    assert batch[9:16] == "2047000"
    assert conventional[8:19] == "00002J 0052"
    assert qr[8:19] == "00003J 0052"
    assert qr[131:] == key + " " * 30
    assert qr2[8:19] == "00006J 0052"
    assert qr2[131:] == key + "X" * 30
    assert subtotal[17:41] == "000008000000000000003960"
    assert trailer[17:29] == "000001000010"


@pytest.mark.parametrize("first,second,field,reference", [
    (ACCOUNT, BOLETO, "payments", "Fat-01"), (BOLETO, ACCOUNT, "payments", ACCOUNT.reference),
    (ACCOUNT, replace(ACCOUNT, clearing_house_code="700"), "clearing_house_code", ACCOUNT.reference),
    (ACCOUNT, external("TED", "018", "00010"), "transfer_method", ACCOUNT.reference),
    (external("TED", "018", "00010"), external("DOC", "700", "07"), "transfer_method", ACCOUNT.reference),
    (ACCOUNT, replace(external("DOC", "700", "07"), amount=Decimal("5000")), "amount", ACCOUNT.reference),
    (ACCOUNT, external("TED", "700", "00010"), "clearing_house_code", ACCOUNT.reference),
    (BOLETO, replace(BOLETO, barcode="077" + "1" * 41), "barcode", "Fat-01"),
    (BOLETO, replace(BOLETO, pix_key="Chave", pix_txid="TXID"), "barcode", "Fat-01"),
    (BOLETO, replace(BOLETO, pix_txid="TXID"), "pix_key", "Fat-01"),
    (BOLETO, replace(BOLETO, pix_key="Chave", pix_txid="X" * 31), "pix_txid", "Fat-01"),
    (BOLETO, replace(BOLETO, pix_key="X" * 80, pix_txid="TXID"), "pix_key", "Fat-01"),
    (BOLETO, replace(BOLETO, pix_key="Chave", pix_txid="X\n"), "pix_txid", "Fat-01"),
    (BOLETO, replace(BOLETO, barcode="12"), "barcode", "Fat-01"),
    (BOLETO, replace(BOLETO, beneficiary=IdentifiedParty("Loja", "123")), "beneficiary.tax_id", "Fat-01"),
])
def test_rejects_invalid_second_payment_atomically(first, second, field, reference):
    result = generate(remittance(first, second))
    assert result.content is None
    diagnostic, = result.errors
    assert (diagnostic.code, diagnostic.field, diagnostic.reference) == ("invalid_field", field, reference)


@pytest.mark.parametrize("invalid,field", [
    (None, "remittance"), (remittance(), "payments"), (remittance(None), "payments"),
    (replace(remittance(ACCOUNT), test_mode=True), "test_mode"),
    (replace(remittance(ACCOUNT), sequence=1000000), "sequence"),
    (replace(remittance(ACCOUNT), generated_at=None), "generated_at"),
    (replace(remittance(ACCOUNT), company=replace(COMPANY, bank_account=replace(ORIGIN, bank_code="001"))), "bank_code"),
    (replace(remittance(ACCOUNT), company=replace(COMPANY, agreement_code="A" * 21)), "agreement_code"),
    (replace(remittance(ACCOUNT), payments=(ACCOUNT,) * 50000), "payments"),
])
def test_rejects_invalid_envelope(invalid, field):
    result = generate(invalid)
    assert result.content is None
    assert [error.field for error in result.errors] == [field]


def test_example_creates_inter_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "exemplo.rem"
    run = subprocess.run([sys.executable, str(root / "examples/generate_pagfor_inter.py"), str(path)],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True)
    assert run.returncode == 0, run.stderr
    lines = path.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 6
    assert lines[1][:17] == b"07700011C2001000 "


def test_example_creates_inter_pix_banking_data_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "pix-dados.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples/generate_pagfor_inter.py"), "--pix-dados-bancarios", str(path)],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True,
    )
    assert run.returncode == 0, run.stderr
    lines = path.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 6
    assert lines[1][:17] == b"07700011C2045046 "
    assert lines[2][17:43] == b"0003410123450000000234567 "
    assert lines[3][13:17] == b"B05 " and lines[3][232:] == b"01234567"


@pytest.mark.parametrize(("tax_kind", "form"), [
    ("gps", "17"), ("darf", "16"), ("darf-simples", "18"),
])
def test_example_creates_inter_federal_tax_remittance(tmp_path, tax_kind, form):
    """Catches the documented Inter tax option producing a non-C/22 file."""
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / f"{tax_kind}.rem"
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_inter.py"), "--tributo", tax_kind, str(path)],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True,
    )

    assert run.returncode == 0, run.stderr.decode()
    lines = path.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 5
    assert lines[0][163:166] == b"103"
    assert lines[1][:17] == f"07700011C22{form}000 ".encode("ascii")


def test_example_creates_inter_acbr_darj_remittance(tmp_path):
    """Catches the example omitting the Inter N8 opt-in."""
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "darj.rem"

    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_inter.py"), "--darj-acbr", str(path)],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True,
    )

    assert run.returncode == 0, run.stderr.decode()
    lines = path.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 5
    assert lines[0][163:166] == b"103"
    assert lines[1][:17] == b"07700011C2221000 "
    assert lines[2][13:14] == b"N" and lines[2][110:116] == b"0059  "


def concession():
    return pagfor.ConcessionPayment(
        barcode="82640000000112500000000000000000000000000001", concessionaire_name="Água e Saneamento",
        due_date=date(2026, 12, 20), payment_date=DAY, payment_amount=Decimal("11.25"), payer_reference="ref-Ab",
    )


def test_concession_segment_o_positions_and_physical_totals():
    first = concession()
    second = replace(first, our_number="Banco-0001")
    header, batch, o, o2, subtotal, trailer = records(first, second)
    assert header[163:166] == "103"
    assert batch[:17] == "07700011C2011000 "
    assert o == (
        "0770001300001O00082640000000112500000000000000000000000000001" + "AGUA E SANEAMENTO".ljust(30)
        + "2012202615122026000000000001125" + "ref-Ab".ljust(20) + " " * 98
    )
    assert o2[8:14] == "00002O"
    assert o2[142:162] == "Banco-0001".ljust(20)
    assert subtotal[17:41] == "000004000000000000002250"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("field,value", [
    ("barcode", "8" * 43), ("barcode", "8" * 48), ("barcode", "8" * 43 + "９"), ("barcode", "3419" + "0" * 40),
    ("concessionaire_name", ""), ("concessionaire_name", "a" * 31), ("due_date", None), ("payment_date", "20261215"),
    ("payment_amount", Decimal("0")), ("payment_amount", Decimal("1.001")),
    ("payment_amount", Decimal("10000000000000")), ("payer_reference", "X" * 21), ("our_number", "bad\n"),
])
def test_concession_rejects_invalid_second_item_atomically(field, value):
    first = concession()
    second = replace(first, **{"payer_reference": "Inv-2", field: value})
    result = generate(remittance(first, second))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, second.payer_reference)


@pytest.mark.parametrize("other,ref", [(ACCOUNT, ACCOUNT.reference), (BOLETO, BOLETO.payer_reference)])
def test_concession_rejects_mixed_batches_in_either_order(other, ref):
    bill = concession()
    for second, payments in ((ref, (bill, other)), (bill.payer_reference, (other, bill))):
        result = generate(remittance(*payments))
        assert result.content is None
        error, = result.errors
        assert (error.field, error.reference) == ("payments", second)


def test_concession_limit_is_one_record_per_payment():
    # O código de barras inválido no primeiro pagamento permite testar o limite antes de alocar a remessa.
    invalid = replace(concession(), barcode="inválido")
    for count, field in ((99999, "barcode"), (100000, "payments")):
        result = generate(replace(remittance(), payments=(invalid,) * count))
        assert result.content is None
        assert [error.field for error in result.errors] == [field]


def test_example_creates_inter_concession_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "contas.rem"
    run = subprocess.run([sys.executable, str(root / "examples/generate_pagfor_inter.py"), "--concessionaria", str(path)],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True)
    assert run.returncode == 0, run.stderr
    lines = path.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 5
    assert lines[1][:17] == b"07700011C2011000 "
    assert lines[2][8:17] == b"00001O000"


@pytest.mark.parametrize("dda", [False, True])
def test_dda_adds_one_j53_per_selected_boleto(dda):
    plain = BOLETO
    linked = replace(plain, dda_linked=True, payer=IdentifiedParty("Agregador", "01234567890"))
    envelope = remittance(linked, plain)
    result = pagfor.InterPagForGenerator().generate(envelope, dda=dda)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    details = rows[2:-2]
    assert all(len(row) == 240 for row in rows)
    codes = ["J000", "J 0052", "J 0053", "J000", "J 0052"] + (["J 0053"] if dda else [])
    assert len(details) == len(codes)
    for sequence, (row, code) in enumerate(zip(details, codes), 1):
        assert row.startswith(f"07700013{sequence:05d}{code}")
    company = "2012345678000195" + "INDUSTRIA EXEMPLO".ljust(40)
    assert details[2][19:] == company + "1000001234567890" + "AGREGADOR".ljust(40) + " " * 109
    if dda:
        assert details[5][19:] == company + details[4][19:75] + " " * 109
    assert rows[-2][17:41] == f"{len(details) + 2:06d}000000000000003960"
    assert rows[-1][17:29] == f"000001{len(rows):06d}"


@pytest.mark.parametrize("fields", [{"pix_key": "pix@example.com"}, {"pix_txid": "Tx123"}])
@pytest.mark.parametrize("dda", [True, False])
def test_dda_rejects_pix_boleto_before_serializing(fields, dda, monkeypatch):
    def unexpected_record(*parts):
        pytest.fail("A remessa Pix com DDA iniciou a serialização")

    monkeypatch.setattr("pagfor._cnab240_supplier._record", unexpected_record)
    qr = replace(BOLETO, dda_linked=not dda, **fields)
    result = pagfor.InterPagForGenerator().generate(remittance(qr), dda=dda)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "dda" if dda else "dda_linked", qr.payer_reference)


@pytest.mark.parametrize("envelope", [remittance(ACCOUNT), pix_remittance(PIX), remittance(concession())])
def test_global_dda_rejects_non_boleto_modes(envelope):
    result = pagfor.InterPagForGenerator().generate(envelope, dda=True)
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field) == ("invalid_field", "payments")
