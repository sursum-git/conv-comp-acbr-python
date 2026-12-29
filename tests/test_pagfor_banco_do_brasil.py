import runpy
import sys
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path

import pytest

from pagfor import (
    AccountPayment, BankAccount, BBAccountScheduleCancellation, BBRetentionPayment, Beneficiary, BoletoPayment,
    Cnab240Retention, Company, ConcessionPayment,
    DarfPayment, DarfSimplesPayment,
    DarjPayment, DpvatPayment, FGTSPayment, GareSpPayment, GpsPayment, IdentifiedParty, IpvaPayment, LicensingPayment,
    PagForGenerator, PaymentRemittance,
)
from pagfor import banco_do_brasil
from pagfor._cnab240_fgts import _fgts_w1_segment


@pytest.fixture
def remittance():
    company = Company(
        "Serviços São José", "01234567000189",
        BankAccount("001", "123", "x", "45678", "9"), "23456",
    )
    beneficiary = Beneficiary(
        "Comércio Ceará", "01234567890",
        BankAccount("237", "12", "3", "456", "x", "7"),
    )
    payment = AccountPayment(
        beneficiary, date(2026, 12, 8), Decimal("123.45"), "fatura-01",
        "018", "TED", "00010",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 5, 9, 3, 2), (payment,))


@pytest.fixture
def concession():
    return ConcessionPayment(
        "816" + "0" * 41, "Água Municipal", date(2026, 12, 12), date(2026, 12, 8),
        Decimal("19.95"), "conta-01", "bb-001",
    )


@pytest.fixture
def fgts_bb():
    return FGTSPayment(
        revenue_code="327", contributor_type="CNPJ", contributor_id="12345678000195",
        contributor_name="Empresa Contribuinte", barcode="8560" + "0" * 11 + "0182" + "0" * 25,
        fgts_identifier="FGTS-001", seal_number="LACRE-1", seal_digit="D1",
        due_date=date(2026, 12, 20), payment_date=date(2026, 12, 18), payment_amount=Decimal("12.01"),
        payer_reference="fgts-01",
    )


@pytest.mark.parametrize("options, movement", [({}, "000"), ({"cancel_concessions": True}, "999")])
def test_concession_o_layout_and_totals(remittance, concession, options, movement):
    second = replace(concession, payment_amount=Decimal("0.05"), our_number="")
    result = PagForGenerator().generate(replace(remittance, payments=(concession, second)), **options)
    assert result.errors == ()
    header, batch, first, next_line, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert all(len(line) == 240 for line in (header, batch, first, next_line, subtotal, trailer))
    assert batch[:17] == "00100011C9811003 "
    assert first == (
        "0010001300001O" + movement + concession.barcode + "AGUA MUNICIPAL".ljust(30)
        + "1212202608122026000000000001995" + "conta-01".ljust(20)
        + "bb-001".ljust(20) + " " * 68 + "0" * 10
    )
    assert next_line[8:17] == "00002O" + movement
    assert next_line[142:162] == " " * 20
    assert subtotal[17:41] == "000004000000000000002000"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("barcode", ["1" * 44, "8" * 48, "8" * 43 + "A"])
@pytest.mark.parametrize("cancel", [False, True])
def test_concession_rejects_invalid_second_barcode(remittance, concession, barcode, cancel):
    invalid = replace(concession, barcode=barcode, payer_reference="conta-02")
    result = PagForGenerator().generate(replace(remittance, payments=(concession, invalid)), cancel_concessions=cancel)
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", "conta-02")


@pytest.mark.parametrize("concession_first", [True, False])
def test_concession_requires_separate_batch(remittance, concession, concession_first):
    transfer = remittance.payments[0]
    payments = (concession, transfer) if concession_first else (transfer, concession)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    assert result.errors[0].field == "payments"
    assert result.errors[0].reference == (transfer.reference if concession_first else concession.payer_reference)


@pytest.mark.parametrize("items", ["transfer", "transfer_first", "transfer_last"])
def test_cancel_concessions_rejects_other_payments(remittance, concession, items):
    transfer = remittance.payments[0]
    payments = {"transfer": (transfer,), "transfer_first": (transfer, concession), "transfer_last": (concession, transfer)}
    result = PagForGenerator().generate(replace(remittance, payments=payments[items]), cancel_concessions=True)
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", transfer.reference)


@pytest.mark.parametrize("invalid", ["false", 1, None])
def test_cancel_concessions_requires_explicit_boolean(remittance, concession, invalid):
    result = PagForGenerator().generate(replace(remittance, payments=(concession,)), cancel_concessions=invalid)
    assert result.content is None
    assert result.errors[0].field == "cancel_concessions"


@pytest.mark.parametrize("with_pix", [False, True])
def test_cancel_scheduled_bb_boleto_and_j52_preserve_original_fields(remittance, boleto, with_pix):
    boleto = replace(boleto, our_number="00000000000000000001")
    if with_pix:
        boleto = replace(boleto, pix_key="destino@example.com", pix_txid="R123")
    batch = replace(remittance, payments=(boleto, boleto))
    normal = PagForGenerator().generate(batch).content.decode().splitlines()
    result = PagForGenerator().generate(batch, cancel_scheduled=True)
    assert result.errors == ()
    rows = result.content.decode().splitlines()
    assert all(len(line) == 240 for line in rows)
    assert rows[:2] == normal[:2] and rows[-2:] == normal[-2:]
    for index in (2, 4):
        assert rows[index] == normal[index][:14] + "999" + normal[index][17:]
        assert rows[index][202:222] == boleto.our_number
        assert rows[index + 1] == normal[index + 1][:14] + " 99" + normal[index + 1][17:]
        assert rows[index + 1][13:19] == "J 9952"


@pytest.mark.parametrize("fixture", ["gps", "darf", "darf_simples", "gare_sp", "ipva", "dpvat", "licensing", "darj"])
def test_cancel_scheduled_bb_all_tax_segments(remittance, request, fixture):
    payment = replace(request.getfixturevalue(fixture), our_number="00000000000000000001")
    batch = replace(remittance, payments=(payment, payment))
    normal = PagForGenerator().generate(batch).content.decode().splitlines()
    result = PagForGenerator().generate(batch, cancel_scheduled=True)
    assert result.errors == ()
    rows = result.content.decode().splitlines()
    assert rows[:2] == normal[:2] and rows[-2:] == normal[-2:]
    for index in (2, 3):
        assert len(rows[index]) == 240
        assert rows[index] == normal[index][:14] + "999" + normal[index][17:]
        assert rows[index][37:57] == payment.our_number


@pytest.mark.parametrize("cancel", [False, True])
def test_bb_conventional_boleto_preserves_guarantor_in_j52(remittance, boleto, cancel):
    item = replace(boleto, sacador_avalista=IdentifiedParty("Empresa avalista", "12345678000195"))
    result = PagForGenerator().generate(replace(remittance, payments=(item,)), cancel_scheduled=cancel)
    assert result.errors == ()
    j52 = result.content.splitlines()[3]
    assert j52[131:187] == b"2012345678000195" + b"EMPRESA AVALISTA".ljust(40)


@pytest.mark.parametrize("fixture,offset", [("boleto", 202), ("gps", 37), ("gare_sp", 37), ("ipva", 37), ("darj", 37)])
def test_bb_cancellation_preserves_bank_assigned_reference_and_validates_every_item(remittance, request, fixture, offset):
    item = replace(request.getfixturevalue(fixture), our_number="00Ab-123xy")
    result = PagForGenerator().generate(replace(remittance, payments=(item,)), cancel_scheduled=True)
    assert result.errors == ()
    assert result.content.splitlines()[2][offset:offset + 20] == b"00Ab-123xy".ljust(20)
    second = replace(item, our_number="", payer_reference="sem-numero")
    invalid = PagForGenerator().generate(replace(remittance, payments=(item, second)), cancel_scheduled=True)
    assert invalid.content is None
    assert (invalid.errors[0].field, invalid.errors[0].reference) == ("our_number", "sem-numero")


def test_cancel_scheduled_bb_rejects_account_or_mixed_operations(remittance, boleto, gps):
    for items in (remittance.payments, (boleto, gps), (gps, boleto)):
        result = PagForGenerator().generate(replace(remittance, payments=items), cancel_scheduled=True)
        assert result.content is None and result.errors[0].field == "payments"


def test_bb_account_schedule_cancellation_marks_only_the_a_movement(remittance):
    original = remittance.payments[0]
    normal = PagForGenerator().generate(remittance)
    result = PagForGenerator().generate(
        replace(remittance, payments=(BBAccountScheduleCancellation(original),)),
    )

    assert result.errors == ()
    normal_rows = normal.content.splitlines()
    rows = result.content.splitlines()
    assert rows[:2] == normal_rows[:2] and rows[-2:] == normal_rows[-2:]
    assert rows[2] == normal_rows[2][:14] + b"999" + normal_rows[2][17:]
    assert rows[2][134:154] == b" " * 20


def test_bb_account_schedule_cancellation_preserves_conventional_b(remittance):
    original = replace(remittance.payments[0], bb_conventional_b=True)
    normal = PagForGenerator().generate(replace(remittance, payments=(original,)))
    result = PagForGenerator().generate(
        replace(remittance, payments=(BBAccountScheduleCancellation(original),)),
    )

    assert result.errors == ()
    normal_rows = normal.content.splitlines()
    rows = result.content.splitlines()
    assert rows[2] == normal_rows[2][:14] + b"999" + normal_rows[2][17:]
    assert rows[3] == normal_rows[3]
    assert rows[3][8:17] == b"00002B   "
    assert rows[-2:] == normal_rows[-2:]


def test_bb_account_schedule_cancellation_preserves_ispb_b(remittance):
    original = replace(
        remittance.payments[0], clearing_house_code="988", transfer_method="TED", transfer_code="00010", ispb="12345678",
    )
    normal = PagForGenerator().generate(replace(remittance, payments=(original,)))
    result = PagForGenerator().generate(
        replace(remittance, payments=(BBAccountScheduleCancellation(original),)),
    )

    assert result.errors == ()
    normal_rows = normal.content.splitlines()
    rows = result.content.splitlines()
    assert rows[2] == normal_rows[2][:14] + b"999" + normal_rows[2][17:]
    assert rows[3] == normal_rows[3]
    assert rows[3][232:240] == b"12345678"
    assert rows[-2:] == normal_rows[-2:]


def test_bb_account_schedule_cancellation_requires_an_exclusive_batch(remittance):
    original = remittance.payments[0]
    result = PagForGenerator().generate(
        replace(remittance, payments=(BBAccountScheduleCancellation(original), original)),
    )

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", original.reference)


@pytest.mark.parametrize("original", [None, "pagamento inválido"])
def test_bb_account_schedule_cancellation_requires_an_account_payment(remittance, original):
    result = PagForGenerator().generate(
        replace(remittance, payments=(BBAccountScheduleCancellation(original),)),
    )

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("original_payment", None)


def test_cancel_scheduled_bb_keeps_concession_compatibility(remittance, concession, boleto):
    batch = replace(remittance, payments=(concession,))
    original = PagForGenerator().generate(batch, cancel_concessions=True)
    assert PagForGenerator().generate(batch, cancel_scheduled=True) == original
    assert PagForGenerator().generate(batch, cancel_concessions=True, cancel_scheduled=True) == original
    limited = PagForGenerator().generate(replace(batch, payments=(boleto,)), cancel_concessions=True)
    assert limited.content is None and limited.errors[0].field == "payments"


@pytest.mark.parametrize("invalid", [1, None, "false"])
def test_cancel_scheduled_bb_requires_boolean(remittance, boleto, invalid):
    result = PagForGenerator().generate(replace(remittance, payments=(boleto,)), cancel_scheduled=invalid)
    assert result.content is None and result.errors[0].field == "cancel_scheduled"


def test_concession_cancellation_example(tmp_path, monkeypatch):
    example = Path(__file__).resolve().parents[1] / "examples" / "generate_pagfor_banco_do_brasil.py"
    output = tmp_path / "exclusao.rem"
    monkeypatch.setattr(sys, "argv", [str(example), "--excluir-concessionaria", str(output)])
    runpy.run_path(str(example), run_name="__main__")
    records = output.read_bytes().splitlines()
    assert len(records) == 5
    assert records[1][:17] == b"00100011C9811003 "
    assert records[2][8:17] == b"00001O999"


def test_bb_fgts_writes_o_w1_with_physical_sequence_and_manual_occurrences(remittance, fgts_bb):
    cei = replace(
        fgts_bb, revenue_code="345", contributor_type="CEI", contributor_id="123456789012",
        payer_reference="fgts-02", payment_amount=Decimal("0.95"),
    )

    result = PagForGenerator().generate(replace(remittance, payments=(fgts_bb, cei)))

    assert result.errors == ()
    header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer, end = result.content.split(b"\r\n")
    assert end == b""
    assert all(len(line) == 240 for line in (header, batch, first_o, first_w1, second_o, second_w1, subtotal, trailer))
    assert batch[:17] == b"00100011C9811003 "
    assert (first_o[8:17], first_w1[8:16], second_o[8:17], second_w1[8:16]) == (
        b"00001O000", b"00002W19", b"00003O000", b"00004W19",
    )
    assert first_o[17:61] == fgts_bb.barcode.encode()
    assert first_o[61:91] == b"CAIXA ECONOMICA FEDERAL".ljust(30)
    assert first_o[91:122] == b"2012202618122026000000000001201"
    assert first_o[122:142] == b"fgts-01".ljust(20)
    assert first_w1[16:176] == b" " * 160
    assert first_w1[176:184] == b"01" + b"0327  "
    assert first_w1[184:200] == b"01" + fgts_bb.contributor_id.encode()
    assert first_w1[200:216] == fgts_bb.fgts_identifier.encode().ljust(16)
    assert first_w1[216:225] == fgts_bb.seal_number.encode().ljust(9)
    assert first_w1[225:230] == fgts_bb.seal_digit.encode() + b" " * 3
    assert first_w1[230:] == b"0" * 10
    assert second_w1[178:184] == b"0345  "
    assert second_w1[184:200] == b"04" + b"00123456789012"
    assert subtotal[17:41] == b"000006000000000000001296"
    assert trailer[17:29] == b"000001000008"


def test_fgts_w1_keeps_existing_blank_occurrences_by_default(fgts_bb):
    assert _fgts_w1_segment(fgts_bb, 2, "237")[227:] == " " * 13


@pytest.mark.parametrize("barcode,revenue,field", [
    ("8560" + "0" * 11 + "0181" + "0" * 25, "327", "barcode"),
    ("8560" + "0" * 11 + "0183" + "0" * 25, "327", "barcode"),
    ("8560" + "0" * 11 + "0182" + "0" * 25, "418", "revenue_code"),
])
def test_bb_fgts_rejects_unconfirmed_agreement_or_revenue(remittance, fgts_bb, barcode, revenue, field):
    payment = replace(fgts_bb, barcode=barcode, revenue_code=revenue)

    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == (field, payment.payer_reference)


@pytest.mark.parametrize("options", [{"cancel_concessions": True}, {"cancel_scheduled": True}])
def test_bb_fgts_rejects_maintenance(remittance, fgts_bb, options):
    result = PagForGenerator().generate(replace(remittance, payments=(fgts_bb,)), **options)

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", fgts_bb.payer_reference)


@pytest.mark.parametrize("fgts_first", [True, False])
def test_bb_fgts_requires_an_exclusive_batch(remittance, concession, fgts_bb, fgts_first):
    payments = (fgts_bb, concession) if fgts_first else (concession, fgts_bb)
    rejected = concession if fgts_first else fgts_bb

    result = PagForGenerator().generate(replace(remittance, payments=payments))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("payments", rejected.payer_reference)


def test_bb_fgts_limits_the_batch_to_49999_guides(remittance, fgts_bb):
    result = PagForGenerator().generate(replace(remittance, payments=(fgts_bb,) * 50_000))

    assert result.content is None
    assert result.errors[0].field == "payments"


def test_public_ipva_payment_model_preserves_guide_data(remittance):
    payment = IpvaPayment(
        revenue_code="012345",
        taxpayer_tax_id="01234567890",
        taxpayer_name="João da Silva",
        exercise="2026",
        renavam="012345678",
        state="CE",
        municipality="01234",
        plate="ABC1D23",
        payment_option="1",
        new_renavam="000123456789",
        amount=Decimal("123.45"),
        payment_date=date(2026, 12, 8),
        payer_reference="IPVA-01",
        our_number="01",
    )

    remittance = replace(remittance, payments=(payment,))
    (guide,) = remittance.payments
    assert guide.renavam == "012345678"
    assert guide.new_renavam == "000123456789"
    assert guide.amount == Decimal("123.45")


@pytest.mark.parametrize(
    "method, chamber, code, purposes, test_mode",
    [("TED", "018", "00010", "  00010", True), ("DOC", "700", "07", "07     ", False)],
)
def test_external_payment_layout(remittance, method, chamber, code, purposes, test_mode):
    payment = replace(
        remittance.payments[0], transfer_method=method, clearing_house_code=chamber, transfer_code=code,
    )
    remittance = replace(remittance, payments=(payment,), test_mode=test_mode)
    generator = PagForGenerator()
    result = generator.generate(remittance)
    assert result.errors == ()
    assert result.content == generator.generate(remittance).content
    header, batch, detail, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert all(len(line) == 240 for line in (header, batch, detail, subtotal, trailer))
    assert header[:17] == "00100000" + " " * 9
    assert batch[:17] == "00100011C2003003 "
    for line in (header, batch):
        assert line[17:50] == "2012345670001890000234560126     "
        assert line[50:52] == ("TS" if test_mode else "  ")
        assert line[52:72] == "00123X00000004567890"
        assert line[72:102] == "SERVICOS SAO JOSE".ljust(30)
    assert header[102:132] == "BANCO DO BRASIL".ljust(30)
    assert header[142:166] == "105122026090302000007003"
    assert detail[:17] == "0010001300001A000"
    assert detail[17:20] == chamber
    assert detail[20:23] == "237"
    assert detail[23:42] == "000123000000000456X"
    assert detail[42] == "7"
    assert detail[43:73] == "COMERCIO CEARA".ljust(30)
    assert detail[73:93] == "FATURA-01".ljust(20)
    assert detail[93:119] == "08122026BRL" + "0" * 15
    assert detail[119:134] == "000000000012345"
    assert detail[217:224] == purposes
    assert subtotal[:41] == "00100015" + " " * 9 + "000003000000000000012345"
    assert trailer[:35] == "00199999" + " " * 9 + "000001000005000000"


def test_ted_by_ispb_emits_the_required_segment_b(remittance):
    payment = replace(
        remittance.payments[0], clearing_house_code="988", transfer_method="TED",
        transfer_code="00010", ispb="12345678",
    )

    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    header, batch, detail, identification, subtotal, trailer, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert all(len(line) == 240 for line in (header, batch, detail, identification, subtotal, trailer))
    assert batch[:17] == "00100011C2003003 "
    assert detail[:20] == "0010001300001A000988"
    assert identification[:17] == "0010001300002B   "
    assert identification[17:32] == "100001234567890"
    assert identification[32:62] == " " * 30
    assert identification[62:67] == "00000"
    assert identification[226:232] == "000000"
    assert identification[232:240] == "12345678"
    assert subtotal[:41] == "00100015" + " " * 9 + "000004000000000000012345"
    assert trailer[:35] == "00199999" + " " * 9 + "000001000006000000"


@pytest.mark.parametrize("ispb", [None, "1234567", "123456789", "ABCDEFGH"])
def test_ted_by_ispb_requires_an_exact_eight_digit_ispb(remittance, ispb):
    payment = replace(
        remittance.payments[0], clearing_house_code="988", transfer_method="TED",
        transfer_code="00010", ispb=ispb,
    )

    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("ispb", payment.reference)


def test_bb_rejects_an_ispb_outside_ted_chamber_988(remittance):
    payment = replace(remittance.payments[0], ispb="12345678")

    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("ispb", payment.reference)


def internal_payment(payment):
    account = replace(payment.beneficiary.bank_account, bank_code="001", branch_account_digit=None)
    return replace(
        payment, beneficiary=replace(payment.beneficiary, bank_account=account),
        clearing_house_code="000", transfer_method=None, transfer_code=None,
    )


def test_bb_rejects_ted_by_ispb_for_internal_destination(remittance):
    payment = replace(internal_payment(remittance.payments[0]), clearing_house_code="988", ispb="12345678")

    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("clearing_house_code", payment.reference)


def test_two_internal_payments_use_account_credit_and_exact_totals(remittance):
    first = internal_payment(remittance.payments[0])
    second = replace(first, reference="fatura-02", amount=Decimal("1.010"))
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(first, second)))
    assert result.errors == ()
    _, batch, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert batch[11:13] == b"01"
    assert first_line[8:23] == b"00001A000000001"
    assert second_line[8:23] == b"00002A000000001"
    assert first_line[42:43] == b" "
    assert first_line[217:224] == b"       "
    assert second_line[73:93] == b"FATURA-02".ljust(20)
    assert subtotal[17:41] == b"000004000000000000012446"
    assert trailer[17:29] == b"000001000006"


def assert_error(remittance, field, reference=None):
    result = PagForGenerator().generate(remittance)
    assert result.content is None
    assert any(error.field == field and error.reference == reference for error in result.errors)


@pytest.mark.parametrize("field, value", [
    ("amount", Decimal("0")), ("amount", Decimal("-0.20")), ("amount", 2.5),
    ("amount", Decimal("0.001")), ("amount", Decimal("42.005")), ("amount", Decimal("NaN")),
    ("amount", Decimal("1E+40")), ("amount", Decimal("Infinity")),
    ("clearing_house_code", "01X"), ("clearing_house_code", ""),
    ("transfer_method", None), ("transfer_method", "PIX"), ("transfer_code", None),
    ("transfer_code", "123456"), ("transfer_code", "AAAAA"),
    ("beneficiary", None), ("payment_date", None), ("reference", ""),
    ("reference", "linha\nextra"), ("reference", "A" * 21),
])
def test_invalid_payment_returns_no_content(remittance, field, value):
    payment = replace(remittance.payments[0], **{field: value})
    assert_error(replace(remittance, payments=(payment,)), field, payment.reference)


@pytest.mark.parametrize("field, value", [
    ("sequence", 0), ("sequence", 1_000_000), ("generated_at", None),
    ("company", None), ("payments", ()), ("test_mode", "false"),
])
def test_invalid_remittance_returns_no_content(remittance, field, value):
    assert_error(replace(remittance, **{field: value}), field)


def test_missing_remittance_returns_diagnostic():
    assert_error(None, "remittance")


def test_invalid_record_width_returns_diagnostic(remittance):
    class ShortTime(datetime):
        def strftime(self, fmt):
            return "09"

    result = PagForGenerator().generate(replace(remittance, generated_at=ShortTime(2026, 12, 5)))
    assert result.content is None
    assert [error.code for error in result.errors] == ["invalid_record_width"]


@pytest.mark.parametrize("field, value", [
    ("name", " "), ("name", "Empresa\x00"), ("name", "Empresa 🧾"),
    ("tax_id", "001a4567000189"), ("tax_id", "1234"),
    ("agreement_code", ""), ("agreement_code", "0123456789"), ("bank_account", None),
])
def test_invalid_company_returns_no_content(remittance, field, value):
    company = replace(remittance.company, **{field: value})
    assert_error(replace(remittance, company=company), field)


def test_company_account_must_belong_to_bb(remittance):
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, bank_code="237"))
    assert_error(replace(remittance, company=company), "bank_code")


@pytest.mark.parametrize("field, value", [
    ("bank_code", "24A"), ("bank_code", "２３７"), ("bank_code", ""),
    ("branch_number", "12.3"), ("account_number", "1" * 13), ("branch_digit", "XY"),
    ("account_digit", "\t"), ("branch_account_digit", "#"),
])
def test_invalid_destination_account_returns_context(remittance, field, value):
    payment = remittance.payments[0]
    account = replace(payment.beneficiary.bank_account, **{field: value})
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    assert_error(replace(remittance, payments=(payment,)), field, payment.reference)


def test_beneficiary_tax_id_requires_digits(remittance):
    payment = remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="INVALIDO"))
    assert_error(replace(remittance, payments=(payment,)), "tax_id", payment.reference)


def test_mixed_batch_returns_diagnostic(remittance):
    external = remittance.payments[0]
    local = replace(internal_payment(external), reference="local")
    assert_error(replace(remittance, payments=(external, local)), "transfer_method", "local")


def test_internal_credit_does_not_silently_discard_transfer_code(remittance):
    payment = replace(internal_payment(remittance.payments[0]), transfer_code="10")
    assert_error(replace(remittance, payments=(payment,)), "transfer_code", payment.reference)


def test_internal_credit_requires_no_external_method(remittance):
    payment = replace(internal_payment(remittance.payments[0]), transfer_method="TED", transfer_code="00010")
    assert_error(replace(remittance, payments=(payment,)), "transfer_method", payment.reference)


@pytest.mark.parametrize("method, chamber, code", [("TED", "700", "00010"), ("DOC", "018", "07")])
def test_transfer_rejects_wrong_chamber(remittance, method, chamber, code):
    payment = replace(
        remittance.payments[0], transfer_method=method, clearing_house_code=chamber, transfer_code=code,
    )
    assert_error(replace(remittance, payments=(payment,)), "clearing_house_code", payment.reference)


def test_internal_credit_rejects_combined_digit(remittance):
    payment = internal_payment(remittance.payments[0])
    account = replace(payment.beneficiary.bank_account, branch_account_digit="7")
    payment = replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account))
    assert_error(replace(remittance, payments=(payment,)), "branch_account_digit", payment.reference)


def test_batch_total_overflow_returns_no_content(remittance):
    payment = replace(remittance.payments[0], amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,) * 1001), "total")


@pytest.fixture
def boleto():
    return BoletoPayment(
        barcode="23793373700000001000500940144816060680935031", beneficiary_name="Loja Ceará",
        due_date=date(2026, 12, 20), title_amount=Decimal("100.00"),
        discount=Decimal("5.00"), addition=Decimal("1.23"),
        payment_date=date(2026, 12, 18), payment_amount=Decimal("96.23"),
        payer_reference="pedido-42", our_number="000321",
        payer=IdentifiedParty("José Alves", "01234567890"),
        beneficiary=IdentifiedParty("Comércio Ceará", "01234567000189"),
    )


def test_external_boleto_layout(remittance, boleto):
    result = PagForGenerator().generate(replace(remittance, payments=(boleto,)))
    assert result.errors == ()
    lines = result.content.decode("ascii").split("\r\n")
    header, batch, detail, parties, subtotal, trailer, terminator = lines
    assert terminator == ""
    assert all(len(line) == 240 for line in lines[:-1])
    assert header[:8] == "00100000"
    assert batch[:17] == "00100011C9831003 "
    assert detail[:17] == "0010001300001J000"
    assert detail[17:61] == boleto.barcode
    assert detail[61:91] == "LOJA CEARA".ljust(30)
    assert detail[91:99] == "20122026"
    assert detail[99:114] == "000000000010000"
    assert detail[114:129] == "000000000000500"
    assert detail[129:144] == "000000000000123"
    assert detail[144:152] == "18122026"
    assert detail[152:182] == "000000000009623" + "0" * 15
    assert detail[182:202] == "PEDIDO-42".ljust(20)
    assert detail[202:222] == "000321".ljust(20)
    assert detail[222:] == "09" + " " * 6 + "0" * 10
    assert parties[:19] == "0010001300002J 0052"
    assert parties[19:35] == "1000001234567890"
    assert parties[35:75] == "JOSE ALVES".ljust(40)
    assert parties[75:91] == "2001234567000189"
    assert parties[91:131] == "COMERCIO CEARA".ljust(40)
    assert parties[131:] == "0" * 16 + " " * 93
    assert subtotal[:41] == "00100015" + " " * 9 + "000004000000000000009623"
    assert trailer[:29] == "00199999" + " " * 9 + "000001000006"


@pytest.mark.parametrize("cancel", [False, True])
def test_bb_boleto_uses_own_bank_form_and_preserves_records(remittance, boleto, cancel):
    payment = replace(boleto, barcode="00193373700000001000500940144816060680935031")
    generator = PagForGenerator()
    normal = generator.generate(replace(remittance, payments=(payment,)))
    result = generator.generate(replace(remittance, payments=(payment,)), cancel_scheduled=cancel)
    assert result.errors == ()
    header, batch, detail, parties, subtotal, trailer = result.content.splitlines()
    assert batch[:17] == b"00100011C9830003 "
    assert detail[17:61] == payment.barcode.encode("ascii")
    assert detail[14:17] == (b"999" if cancel else b"000")
    assert parties[13:19] == (b"J 9952" if cancel else b"J 0052")
    assert subtotal == normal.content.splitlines()[-2]
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("own_first", [False, True])
def test_bb_boleto_rejects_mixed_bank_forms(remittance, boleto, own_first):
    own = replace(boleto, barcode="00193373700000001000500940144816060680935031", payer_reference="BB")
    other = replace(boleto, payer_reference="OUTRO")
    payments = (own, other) if own_first else (other, own)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("barcode", payments[1].payer_reference)


def test_bb_boleto_pix_and_multilot_keep_separate_forms(remittance, boleto):
    own = replace(boleto, barcode="00193373700000001000500940144816060680935031",
                  pix_key="destino@example.com", pix_txid="REF123")
    generator = PagForGenerator()
    result = generator.generate_batches((replace(remittance, payments=(own,)),
                                         replace(remittance, payments=(boleto,))))
    assert result.errors == ()
    rows = result.content.splitlines()
    assert rows[1][9:13] == b"9830" and rows[5][9:13] == b"9831"
    assert rows[3][131:210].rstrip() == b"destino@example.com"
    assert rows[3][210:240].rstrip() == b"REF123"


def test_two_boletos_use_physical_sequence_and_sum_payments(remittance, boleto):
    second = replace(boleto, payment_amount=Decimal("7.01"), discount=Decimal("0"), addition=Decimal("0"))
    result = PagForGenerator().generate(replace(remittance, payments=(boleto, second)))
    assert result.errors == ()
    _, _, _, _, detail, parties, subtotal, trailer = result.content.splitlines()
    assert detail[8:17] == b"00003J000"
    assert detail[114:144] == b"0" * 30
    assert parties[8:19] == b"00004J 0052"
    assert subtotal[17:41] == b"000006000000000000010324"
    assert trailer[17:29] == b"000001000008"


@pytest.mark.parametrize("key, txid", [
    ("Cobranca@example.com", "PedidoaB123"),
    ("K" * 79, "t" * 30),
])
def test_pix_boleto_changes_only_j52_final_fields(remittance, boleto, key, txid):
    generator = PagForGenerator()
    conventional = generator.generate(replace(remittance, payments=(boleto,)))
    payment = replace(boleto, pix_key=key, pix_txid=txid)
    result = generator.generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    lines = result.content.split(b"\r\n")
    original = conventional.content.split(b"\r\n")
    assert len(lines) == 7 and lines[-1] == b""
    assert all(len(line) == 240 for line in lines[:-1])
    assert lines[:3] == original[:3]
    assert lines[4:] == original[4:]
    assert lines[3][:131] == original[3][:131]
    assert lines[3][131:210] == key.encode("ascii").ljust(79)
    assert lines[3][210:240] == txid.encode("ascii").ljust(30)


@pytest.mark.parametrize("cancel", [False, True])
def test_bb_pix_boleto_accepts_alphanumeric_cnpj_in_header_and_j52(remittance, boleto, cancel):
    document = "12ABC34501DE35"
    recipient = "12DEF34501AB35"
    company = replace(remittance.company, tax_id=document)
    payer = replace(boleto.payer, tax_id=document)
    beneficiary = replace(boleto.beneficiary, tax_id=recipient)
    payment = replace(boleto, payer=payer, beneficiary=beneficiary, pix_key="chave@example.com", pix_txid="TXID")

    result = PagForGenerator().generate(replace(remittance, company=company, payments=(payment,)),
                                        cancel_scheduled=cancel)

    assert result.errors == ()
    header, batch, j, j52, *_ = result.content.splitlines()
    assert header[17:32] == batch[17:32] == ("2" + document).encode("ascii")
    assert j[14:17] == (b"999" if cancel else b"000")
    assert j52[19:35] == ("20" + document).encode("ascii")
    assert j52[75:91] == ("20" + recipient).encode("ascii")
    assert j52[131:210].rstrip() == b"chave@example.com"


@pytest.mark.parametrize("key, txid, field", [
    (None, "Tx1", "pix_key"), ("Chave", None, "pix_txid"),
    ("", "Tx1", "pix_key"), ("Chave", "  ", "pix_txid"),
    ("K" * 80, "Tx1", "pix_key"), ("Chave", "t" * 31, "pix_txid"),
    ("chavé", "Tx1", "pix_key"), ("Chave", "transação", "pix_txid"),
    ("a\nb", "Tx1", "pix_key"), ("Chave", "Tx\t1", "pix_txid"),
])
def test_invalid_pix_boleto_discards_entire_remittance(remittance, boleto, key, txid, field):
    payment = replace(boleto, pix_key=key, pix_txid=txid, payer_reference="pedido-pix")
    assert_error(replace(remittance, payments=(boleto, payment)), field, payment.payer_reference)


@pytest.mark.parametrize("field, value", [
    ("barcode", "237" + "0" * 40), ("barcode", "237" + "0" * 42),
    ("barcode", "237" + "X" * 41),
    ("title_amount", Decimal("-1")), ("title_amount", Decimal("12.345")),
    ("payment_amount", Decimal("-1")), ("payment_amount", Decimal("4.567")),
    ("discount", Decimal("-0.01")), ("discount", Decimal("0.001")),
    ("addition", Decimal("-0.01")), ("addition", Decimal("0.001")),
    ("payment_date", None), ("due_date", None), ("payer", None), ("beneficiary", None),
])
def test_invalid_boleto_returns_diagnostic(remittance, boleto, field, value):
    payment = replace(boleto, **{field: value})
    assert_error(replace(remittance, payments=(payment,)), field, boleto.payer_reference)


@pytest.mark.parametrize("role, field, value", [
    ("payer", "tax_id", "123"), ("beneficiary", "tax_id", "1" * 15),
    ("payer", "name", ""), ("beneficiary", "name", "X" * 41),
])
def test_invalid_boleto_party_returns_context(remittance, boleto, role, field, value):
    party = replace(getattr(boleto, role), **{field: value})
    payment = replace(boleto, **{role: party})
    assert_error(replace(remittance, payments=(payment,)), f"{role}.{field}", boleto.payer_reference)


@pytest.mark.parametrize("boleto_first", [True, False])
def test_mixing_account_and_boleto_returns_diagnostic(remittance, boleto, boleto_first):
    account = remittance.payments[0]
    payments = (boleto, account) if boleto_first else (account, boleto)
    reference = account.reference if boleto_first else boleto.payer_reference
    assert_error(replace(remittance, payments=payments), "payments", reference)


def test_boleto_batch_must_fit_five_digit_detail_sequence(remittance, boleto):
    assert_error(replace(remittance, payments=(boleto,) * 50_000), "payments")


@pytest.fixture
def darf():
    return DarfPayment(
        revenue_code="0561", taxpayer_tax_id="01234567890", taxpayer_name="José Ceará",
        period=date(2026, 11, 30), reference="42", principal_amount=Decimal("100.00"),
        penalty_amount=Decimal("2.00"), interest_amount=Decimal("3.00"),
        due_date=date(2026, 12, 20), payment_date=date(2026, 12, 18),
        payer_reference="darf-01", our_number="123456",
    )


def test_darf_complement_is_part_of_one_cnab_n_record(remittance, darf):
    result = PagForGenerator().generate(replace(remittance, payments=(darf,)))
    assert result.errors == ()
    header, batch, segment_n, subtotal, trailer, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert all(len(line) == 240 for line in (header, batch, segment_n, subtotal, trailer))
    assert segment_n[:13] == b"0010001300001"
    assert segment_n[13:14] == b"N"
    assert segment_n[14:17] == b"000"
    assert segment_n[17:37] == b"DARF-01".ljust(20)
    assert segment_n[37:57] == b"123456".ljust(20)
    assert segment_n[57:87] == b"JOSE CEARA".ljust(30)
    assert segment_n[87:95] == b"18122026"
    assert segment_n[95:110] == b"000000000010500"
    assert segment_n[110:116] == b"000561"
    assert segment_n[116:132] == b"02" + b"00001234567890"
    assert segment_n[132:142] == b"1630112026"
    assert segment_n[142:159] == b"00000000000000042"
    assert segment_n[159:174] == b"000000000010000"
    assert segment_n[174:189] == b"000000000000200"
    assert segment_n[189:204] == b"000000000000300"
    assert segment_n[204:212] == b"20122026"
    assert segment_n[212:] == b" " * 18 + b"0" * 10
    assert subtotal[17:23] == b"000003"
    assert subtotal[23:41] == b"000000000000010500"
    assert trailer[17:29] == b"000001000005"
    assert batch[:17] == b"00100011C9816003 "


def test_two_darfs_count_physical_records_and_sum_cents(remittance, darf):
    second = replace(
        darf, taxpayer_tax_id="01234567000189", principal_amount=Decimal("7.010"),
        penalty_amount=Decimal("0"), interest_amount=Decimal("0"),
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(darf, second)))
    assert result.errors == ()
    _, _, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert first_line[8:17] == b"00001N000"
    assert second_line[8:17] == b"00002N000"
    assert second_line[95:110] == b"000000000000701"
    assert second_line[116:132] == b"01" + b"01234567000189"
    assert second_line[174:204] == b"0" * 30
    assert subtotal[17:41] == b"000004000000000000011201"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "05A1"), ("revenue_code", "1234567"),
    ("reference", "42A"), ("reference", "1" * 18), ("reference", "４２"),
    ("taxpayer_tax_id", "12345"), ("taxpayer_tax_id", "1" * 15),
    ("taxpayer_tax_id", "0123456789X"), ("taxpayer_tax_id", "012.345.678-90"),
    ("taxpayer_tax_id", None),
    ("taxpayer_name", "X" * 31), ("our_number", ""),
    ("period", "30112026"), ("payment_date", None), ("due_date", "20122026"),
    ("principal_amount", Decimal("0")), ("principal_amount", Decimal("-0.01")),
    ("principal_amount", Decimal("100.001")), ("principal_amount", Decimal("10000000000000")),
    ("penalty_amount", Decimal("-0.01")), ("penalty_amount", Decimal("2.001")),
    ("penalty_amount", Decimal("NaN")),
    ("interest_amount", Decimal("-0.01")), ("interest_amount", Decimal("3.001")),
    ("interest_amount", Decimal("Infinity")),
])
def test_invalid_darf_returns_field_and_payer_reference(remittance, darf, field, value):
    payment = replace(darf, **{field: value}, payer_reference="darf-invalido")
    assert_error(replace(remittance, payments=(darf, payment)), field, payment.payer_reference)


def test_darf_total_must_fit_amount_field(remittance, darf):
    payment = replace(darf, principal_amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,)), "total", payment.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto"])
@pytest.mark.parametrize("darf_first", [True, False])
def test_mixing_darf_with_other_payment_types_returns_diagnostic(
    remittance, darf, boleto, other_kind, darf_first,
):
    if other_kind == "account":
        other = remittance.payments[0]
        other_reference = other.reference
    else:
        other = boleto
        other_reference = other.payer_reference
    payments = (darf, other) if darf_first else (other, darf)
    rejected_reference = other_reference if darf_first else darf.payer_reference
    assert_error(replace(remittance, payments=payments), "payments", rejected_reference)


@pytest.fixture
def gps():
    return GpsPayment(
        revenue_code="2100", contributor_type="CNPJ", contributor_id="01234567000189",
        contributor_name="Contribuições Ceará", competence="112026", tax_amount=Decimal("100.11"),
        other_entities_amount=Decimal("2.22"), monetary_update_amount=Decimal("3.33"),
        payment_date=date(2026, 12, 18), payer_reference="gps-01", our_number="123456",
    )


def test_gps_complement_is_part_of_one_cnab_n_record(remittance, gps):
    result = PagForGenerator().generate(replace(remittance, payments=(gps,)))
    assert result.errors == ()
    header, batch, segment_n, subtotal, trailer, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert all(len(line) == 240 and line.isascii() for line in (header, batch, segment_n, subtotal, trailer))
    assert header[:8] == b"00100000"
    assert batch[:17] == b"00100011C9817003 "
    assert segment_n[:17] == b"0010001300001N000"
    assert segment_n[17:37] == b"GPS-01".ljust(20)
    assert segment_n[37:57] == b"123456".ljust(20)
    assert segment_n[57:87] == b"CONTRIBUICOES CEARA".ljust(30)
    assert segment_n[87:95] == b"18122026"
    assert segment_n[95:110] == b"000000000010566"
    assert segment_n[110:116] == b"002100"
    assert segment_n[116:118] == b"01"
    assert segment_n[118:132] == b"01234567000189"
    assert segment_n[132:134] == b"17"
    assert segment_n[134:140] == b"112026"
    assert segment_n[140:155] == b"000000000010011"
    assert segment_n[155:170] == b"000000000000222"
    assert segment_n[170:185] == b"000000000000333"
    assert segment_n[185:230] == b" " * 45
    assert segment_n[230:240] == b"0" * 10
    assert subtotal[:41] == b"00100015" + b" " * 9 + b"000003000000000000010566"
    assert trailer[:29] == b"00199999" + b" " * 9 + b"000001000005"


def test_two_gps_payments_count_physical_records_and_sum_cents(remittance, gps):
    second = replace(
        gps, contributor_type="CPF", contributor_id="01234567890", competence="012027",
        tax_amount=Decimal("0.990"), other_entities_amount=Decimal("0"), monetary_update_amount=Decimal("0"),
        payer_reference="gps-02",
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(gps, second)))
    assert result.errors == ()
    _, _, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert first_line[8:17] == b"00001N000"
    assert second_line[8:17] == b"00002N000"
    assert second_line[95:110] == b"000000000000099"
    assert second_line[116:140] == b"020000123456789017012027"
    assert second_line[155:185] == b"0" * 30
    assert subtotal[17:41] == b"000004000000000000010665"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("kind, code", [
    ("CNPJ", b"01"), ("CPF", b"02"), ("NIT_PIS_PASEP", b"03"), ("CEI", b"04"),
    ("NB", b"06"), ("TITLE", b"07"), ("DEBCAD", b"08"), ("REFERENCE", b"09"),
])
def test_gps_maps_each_contributor_type(remittance, gps, kind, code):
    payment = replace(gps, contributor_type=kind, contributor_id="42")
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    assert result.content.splitlines()[2][116:132] == code + b"00000000000042"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "21A0"), ("revenue_code", "1234567"),
    ("contributor_type", "05"), ("contributor_type", "cpf"), ("contributor_type", ["CPF"]),
    ("contributor_id", ""), ("contributor_id", "42A"), ("contributor_id", "４２"),
    ("contributor_id", "1" * 15),
    ("contributor_name", "X" * 31), ("our_number", ""), ("payment_date", None),
    ("competence", "002026"), ("competence", "132026"), ("competence", "12202"),
    ("competence", "18122026"), ("competence", "12/2026"), ("competence", "１２２０２６"),
    ("tax_amount", Decimal("0")), ("tax_amount", Decimal("-0.01")),
    ("tax_amount", Decimal("100.111")), ("tax_amount", Decimal("10000000000000")),
    ("other_entities_amount", Decimal("-0.01")), ("other_entities_amount", Decimal("2.221")),
    ("other_entities_amount", Decimal("NaN")),
    ("monetary_update_amount", Decimal("-0.01")), ("monetary_update_amount", Decimal("3.331")),
    ("monetary_update_amount", Decimal("Infinity")),
])
def test_invalid_gps_returns_field_and_payer_reference(remittance, gps, field, value):
    payment = replace(gps, **{field: value}, payer_reference="gps-invalida")
    assert_error(replace(remittance, payments=(gps, payment)), field, payment.payer_reference)


def test_gps_total_must_fit_amount_field(remittance, gps):
    payment = replace(gps, tax_amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,)), "total", payment.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto", "pix", "darf"])
@pytest.mark.parametrize("gps_first", [True, False])
def test_mixing_gps_with_other_payment_types_returns_diagnostic(
    remittance, gps, boleto, darf, other_kind, gps_first,
):
    others = {
        "account": remittance.payments[0],
        "boleto": boleto,
        "pix": replace(boleto, pix_key="chave@example.com", pix_txid="TXID"),
        "darf": darf,
    }
    other = others[other_kind]
    payments = (gps, other) if gps_first else (other, gps)
    other_reference = other.reference if isinstance(other, AccountPayment) else other.payer_reference
    rejected_reference = other_reference if gps_first else gps.payer_reference
    assert_error(replace(remittance, payments=payments), "payments", rejected_reference)


@pytest.fixture
def darf_simples():
    return DarfSimplesPayment(
        taxpayer_tax_id="01234567000189", taxpayer_name="Comércio Ceará", period=date(2026, 11, 30),
        gross_revenue=Decimal("123456.78"), percentage=Decimal("7.25"), principal_amount=Decimal("4321.09"),
        penalty_amount=Decimal("12.30"), interest_amount=Decimal("0.61"), payment_date=date(2026, 12, 18),
        payer_reference="simples-01", our_number="123456",
    )


def test_darf_simples_complement_is_part_of_one_cnab_n_record(remittance, darf_simples):
    result = PagForGenerator().generate(replace(remittance, payments=(darf_simples,)))
    assert result.errors == ()
    header, batch, segment_n, subtotal, trailer, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert all(len(line) == 240 and line.isascii() for line in (header, batch, segment_n, subtotal, trailer))
    assert header[:8] == b"00100000"
    assert batch[:17] == b"00100011C9818003 "
    assert segment_n[:17] == b"0010001300001N000"
    assert segment_n[17:37] == b"SIMPLES-01".ljust(20)
    assert segment_n[37:57] == b"123456".ljust(20)
    assert segment_n[57:87] == b"COMERCIO CEARA".ljust(30)
    assert segment_n[87:95] == b"18122026"
    assert segment_n[95:110] == b"000000000433400"
    assert segment_n[110:116] == b"006106"
    assert segment_n[116:118] == b"01"
    assert segment_n[118:132] == b"01234567000189"
    assert segment_n[132:134] == b"18"
    assert segment_n[134:142] == b"30112026"
    assert segment_n[142:157] == b"000000012345678"
    assert segment_n[157:164] == b"0000725"
    assert segment_n[164:179] == b"000000000432109"
    assert segment_n[179:194] == b"000000000001230"
    assert segment_n[194:209] == b"000000000000061"
    assert segment_n[209:230] == b" " * 21
    assert segment_n[230:240] == b"0" * 10
    assert subtotal[:41] == b"00100015" + b" " * 9 + b"000003000000000000433400"
    assert trailer[:29] == b"00199999" + b" " * 9 + b"000001000005"


def test_two_darf_simples_payments_count_physical_records_and_sum_cents(remittance, darf_simples):
    second = replace(
        darf_simples, taxpayer_tax_id="01234567890", payer_reference="simples-02", gross_revenue=Decimal("0"),
        percentage=Decimal("99999.990"), principal_amount=Decimal("0.95"),
        penalty_amount=Decimal("0"), interest_amount=Decimal("0"),
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(darf_simples, second)))
    assert result.errors == ()
    _, _, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert first_line[8:17] == b"00001N000"
    assert second_line[8:17] == b"00002N000"
    assert second_line[95:110] == b"000000000000095"
    assert second_line[116:132] == b"0200001234567890"
    assert second_line[142:157] == b"0" * 15
    assert second_line[157:164] == b"9999999"
    assert second_line[179:209] == b"0" * 30
    assert subtotal[17:41] == b"000004000000000000433495"
    assert trailer[17:29] == b"000001000006"


def test_darf_simples_encodes_a_zero_percentage(remittance, darf_simples):
    payment = replace(darf_simples, percentage=Decimal("0"))
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    assert result.content.splitlines()[2][157:164] == b"0000000"


@pytest.mark.parametrize("field, value", [
    ("taxpayer_tax_id", "0123456789"), ("taxpayer_tax_id", "012345678901234"),
    ("taxpayer_tax_id", "012.345.678-90"), ("taxpayer_tax_id", "０1234567890"),
    ("taxpayer_name", "X" * 31), ("payer_reference", "X" * 21), ("our_number", ""),
    ("period", "30112026"), ("payment_date", None),
    ("percentage", "7.25"), ("percentage", Decimal("-0.01")), ("percentage", Decimal("7.251")),
    ("percentage", Decimal("100000")), ("percentage", Decimal("sNaN")), ("percentage", Decimal("Infinity")),
    ("gross_revenue", Decimal("-0.01")), ("gross_revenue", Decimal("0.001")),
    ("gross_revenue", Decimal("10000000000000")), ("gross_revenue", Decimal("Infinity")),
    ("principal_amount", Decimal("0")), ("principal_amount", Decimal("-0.01")),
    ("principal_amount", Decimal("4321.091")), ("principal_amount", Decimal("10000000000000")),
    ("penalty_amount", Decimal("-0.01")), ("penalty_amount", Decimal("12.301")),
    ("penalty_amount", Decimal("10000000000000")), ("penalty_amount", Decimal("NaN")),
    ("interest_amount", Decimal("-0.01")), ("interest_amount", Decimal("0.611")),
    ("interest_amount", Decimal("10000000000000")), ("interest_amount", Decimal("Infinity")),
])
def test_invalid_darf_simples_returns_field_and_payer_reference(remittance, darf_simples, field, value):
    changes = {"payer_reference": "simples-invalida", field: value}
    payment = replace(darf_simples, **changes)
    assert_error(replace(remittance, payments=(darf_simples, payment)), field, payment.payer_reference)


def test_darf_simples_total_must_fit_amount_field(remittance, darf_simples):
    payment = replace(darf_simples, principal_amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,)), "total", payment.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto", "pix", "darf", "gps"])
@pytest.mark.parametrize("simples_first", [True, False])
def test_mixing_darf_simples_with_other_payment_types_returns_diagnostic(
    remittance, darf_simples, boleto, darf, gps, other_kind, simples_first,
):
    others = {
        "account": remittance.payments[0],
        "boleto": boleto,
        "pix": replace(boleto, pix_key="chave@example.com", pix_txid="TXID"),
        "darf": darf,
        "gps": gps,
    }
    other = others[other_kind]
    payments = (darf_simples, other) if simples_first else (other, darf_simples)
    other_reference = other.reference if isinstance(other, AccountPayment) else other.payer_reference
    rejected_reference = other_reference if simples_first else darf_simples.payer_reference
    assert_error(replace(remittance, payments=payments), "payments", rejected_reference)


@pytest.fixture
def gare_sp():
    return GareSpPayment(
        tax_type="ICMS", revenue_code="0462", taxpayer_tax_id="01234567000189", taxpayer_name="Comércio Ceará",
        due_date=date(2026, 12, 15), state_registration="123456789012", label_number="54321", reference="112026",
        installment_number="3", revenue_amount=Decimal("1234.56"), penalty_amount=Decimal("7.89"),
        interest_amount=Decimal("0.42"), payment_date=date(2026, 12, 18), payer_reference="gare-01", our_number="123456",
    )


@pytest.mark.parametrize("tax_type, code", [("ICMS", b"22"), ("DR", b"23"), ("ITCMD", b"24")])
def test_gare_sp_is_one_cnab_n_record_with_the_tax_code_in_the_header_and_detail(remittance, gare_sp, tax_type, code):
    payment = replace(gare_sp, tax_type=tax_type)
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    header, batch, segment_n, subtotal, trailer, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert all(len(line) == 240 and line.isascii() for line in (header, batch, segment_n, subtotal, trailer))
    assert header[:8] == b"00100000"
    assert batch[:17] == b"00100011C98" + code + b"003 "
    assert segment_n[:17] == b"0010001300001N000"
    assert segment_n[17:37] == b"GARE-01".ljust(20)
    assert segment_n[37:57] == b"123456".ljust(20)
    assert segment_n[57:87] == b"COMERCIO CEARA".ljust(30)
    assert segment_n[87:95] == b"18122026"
    assert segment_n[95:110] == b"000000000124287"
    assert segment_n[110:116] == b"000462"
    assert segment_n[116:118] == b"01"
    assert segment_n[118:132] == b"01234567000189"
    assert segment_n[132:134] == code
    assert segment_n[134:142] == b"15122026"
    assert segment_n[142:154] == b"123456789012"
    assert segment_n[154:167] == b"0000000054321"
    assert segment_n[167:173] == b"112026"
    assert segment_n[173:186] == b"0000000000003"
    assert segment_n[186:201] == b"000000000123456"
    assert segment_n[201:215] == b"00000000000042"
    assert segment_n[215:229] == b"00000000000789"
    assert segment_n[229:] == b" 0000000000"
    assert subtotal[:41] == b"00100015" + b" " * 9 + b"000003000000000000124287"
    assert trailer[:29] == b"00199999" + b" " * 9 + b"000001000005"


def test_two_gare_sp_payments_count_records_and_sum_cents(remittance, gare_sp):
    second = replace(
        gare_sp, taxpayer_tax_id="01234567890", payer_reference="gare-02", reference="012027",
        revenue_amount=Decimal("0.950"), penalty_amount=Decimal("0"), interest_amount=Decimal("0"),
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(gare_sp, second)))
    assert result.errors == ()
    _, _, first_line, second_line, subtotal, trailer = result.content.splitlines()
    assert first_line[8:17] == b"00001N000"
    assert second_line[8:17] == b"00002N000"
    assert second_line[95:110] == b"000000000000095"
    assert second_line[116:132] == b"0200001234567890"
    assert second_line[167:173] == b"012027"
    assert second_line[201:229] == b"0" * 28
    assert subtotal[17:41] == b"000004000000000000124382"
    assert trailer[17:29] == b"000001000006"


def test_gare_sp_accepts_full_width_interest_and_penalty(remittance, gare_sp):
    payment = replace(
        gare_sp, revenue_amount=Decimal("0.02"),
        interest_amount=Decimal("999999999999.99"), penalty_amount=Decimal("999999999999.99"),
    )
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))
    assert result.errors == ()
    segment_n = result.content.splitlines()[2]
    assert segment_n[95:110] == b"200000000000000"
    assert segment_n[201:229] == b"9" * 28


@pytest.mark.parametrize("field, value", [
    ("tax_type", "ICMs"), ("tax_type", []),
    ("revenue_code", "0462A"), ("revenue_code", "1234567"),
    ("taxpayer_tax_id", "0123456789"), ("taxpayer_tax_id", "012345678901234"),
    ("taxpayer_tax_id", "012.345.678-90"), ("taxpayer_tax_id", "０1234567890"),
    ("taxpayer_name", "X" * 31), ("payer_reference", "X" * 21), ("our_number", ""),
    ("due_date", "15122026"), ("payment_date", None),
    ("state_registration", "123X"), ("state_registration", "1" * 13), ("state_registration", ""),
    ("label_number", "5432X"), ("label_number", "1" * 14),
    ("reference", "12026"), ("reference", "1120260"), ("reference", "1120A6"),
    ("reference", "002026"), ("reference", "132026"), ("reference", "110000"),
    ("installment_number", "1X"), ("installment_number", "1" * 14),
    ("revenue_amount", Decimal("0")), ("revenue_amount", Decimal("-0.01")),
    ("revenue_amount", Decimal("1234.561")), ("revenue_amount", Decimal("10000000000000")),
    ("revenue_amount", "1234.56"),
    ("penalty_amount", Decimal("-0.01")), ("penalty_amount", Decimal("7.891")),
    ("penalty_amount", Decimal("1000000000000")), ("penalty_amount", Decimal("NaN")),
    ("interest_amount", Decimal("-0.01")), ("interest_amount", Decimal("0.421")),
    ("interest_amount", Decimal("1000000000000")), ("interest_amount", Decimal("Infinity")),
])
def test_invalid_gare_sp_returns_field_and_payer_reference(remittance, gare_sp, field, value):
    changes = {"payer_reference": "gare-invalida", field: value}
    payment = replace(gare_sp, **changes)
    assert_error(replace(remittance, payments=(gare_sp, payment)), field, payment.payer_reference)


def test_invalid_gare_sp_tax_type_in_first_payment_returns_payer_reference(remittance, gare_sp):
    payment = replace(gare_sp, tax_type="IPVA")
    assert_error(replace(remittance, payments=(payment,)), "tax_type", payment.payer_reference)


def test_bb_gare_rejects_unsupported_receipt_messages(remittance, gare_sp):
    payment = replace(gare_sp, receipt_messages=("Comprovante",))
    assert_error(replace(remittance, payments=(payment,)), "receipt_messages", payment.payer_reference)


def test_gare_sp_total_must_fit_payment_amount_field(remittance, gare_sp):
    payment = replace(gare_sp, revenue_amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,)), "total", payment.payer_reference)


@pytest.mark.parametrize("other_tax_type", ["DR", "ITCMD"])
def test_different_gare_sp_tax_types_require_distinct_batches(remittance, gare_sp, other_tax_type):
    other = replace(gare_sp, tax_type=other_tax_type, payer_reference="gare-02")
    assert_error(replace(remittance, payments=(gare_sp, other)), "payments", other.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto", "pix", "darf", "simples", "gps"])
@pytest.mark.parametrize("gare_first", [True, False])
def test_mixing_gare_sp_with_other_payment_types_returns_diagnostic(
    remittance, gare_sp, boleto, darf, darf_simples, gps, other_kind, gare_first,
):
    others = {
        "account": remittance.payments[0],
        "boleto": boleto,
        "pix": replace(boleto, pix_key="chave@example.com", pix_txid="TXID"),
        "darf": darf,
        "simples": darf_simples,
        "gps": gps,
    }
    other = others[other_kind]
    payments = (gare_sp, other) if gare_first else (other, gare_sp)
    other_reference = other.reference if isinstance(other, AccountPayment) else other.payer_reference
    rejected_reference = other_reference if gare_first else gare_sp.payer_reference
    assert_error(replace(remittance, payments=payments), "payments", rejected_reference)


def test_darj_payment_model_exposes_state_registration():
    payment = DarjPayment(
        "123456", "01234567000189", "Empresa", "12345678", "1",
        Decimal("10.00"), Decimal("0"), Decimal("0"), Decimal("0"),
        date(2026, 12, 20), "122026", date(2026, 12, 18), "DARJ-1", "1",
    )
    assert payment.state_registration == "12345678"


@pytest.fixture
def darj():
    return DarjPayment(
        revenue_code="1234", taxpayer_tax_id="01234567000189", taxpayer_name="Comércio José",
        state_registration="01234567", origin_document="98765", principal_amount=Decimal("10.00"),
        monetary_update_amount=Decimal("0"), mora_amount=Decimal("0"), penalty_amount=Decimal("0"),
        due_date=date(2026, 12, 20), period_or_installment="122026", payment_date=date(2026, 12, 18),
        payer_reference="darj-01", our_number="num-01",
    )


def test_darj_layout_with_cnpj_and_zero_additions(remittance, darj):
    result = PagForGenerator().generate(replace(remittance, payments=(darj,)))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines(keepends=True)
    assert len(lines) == 5
    assert all(len(line) == 242 and line.endswith("\r\n") for line in lines)
    _, batch, detail, subtotal, trailer = lines
    assert batch[:17] == "00100011C9821003 "
    assert detail[:17] == "0010001300001N000"
    assert detail[17:37] == "DARJ-01".ljust(20)
    assert detail[37:57] == "NUM-01".ljust(20)
    assert detail[57:87] == "COMERCIO JOSE".ljust(30)
    assert detail[87:95] == "18122026"
    assert detail[95:110] == "000000000001000"
    assert detail[110:116] == "001234"
    assert detail[116:118] == "01"
    assert detail[118:132] == "01234567000189"
    assert detail[132:140] == "01234567"
    assert detail[140:156] == "0000000000098765"
    assert detail[156:171] == "000000000001000"
    assert detail[171:216] == "0" * 45
    assert detail[216:224] == "20122026"
    assert detail[224:230] == "122026"
    assert detail[230:240] == "0" * 10
    assert subtotal[17:41] == "000003000000000000001000"
    assert trailer[17:29] == "000001000005"


def test_darj_example_writes_complete_remittance(tmp_path, monkeypatch):
    example = Path(__file__).resolve().parents[1] / "examples" / "pagfor_bb_darj.py"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(example)])
    runpy.run_path(str(example), run_name="__main__")

    lines = (tmp_path / "pagfor_bb_darj.rem").read_bytes().splitlines()
    assert [line[7:8] for line in lines] == [b"0", b"1", b"3", b"5", b"9"]
    assert lines[1][9:13] == b"9821"
    assert lines[2][13:14] == b"N"


def test_two_darj_payments_use_physical_sequence_and_sum_cents(remittance, darj):
    second = replace(
        darj, taxpayer_tax_id="01234567890", payer_reference="darj-02", period_or_installment="012027",
        principal_amount=Decimal("1234.56"), monetary_update_amount=Decimal("1.23"),
        mora_amount=Decimal("4.56"), penalty_amount=Decimal("7.89"),
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(darj, second)))
    assert result.errors == ()
    _, _, first_detail, detail, subtotal, trailer = result.content.splitlines()
    assert first_detail[8:17] == b"00001N000"
    assert detail[8:17] == b"00002N000"
    assert detail[17:37] == b"DARJ-02".ljust(20)
    assert detail[95:110] == b"000000000124824"
    assert detail[116:132] == b"0200001234567890"
    assert detail[156:171] == b"000000000123456"
    assert detail[171:186] == b"000000000000123"
    assert detail[186:201] == b"000000000000456"
    assert detail[201:216] == b"000000000000789"
    assert detail[224:230] == b"012027"
    assert subtotal[17:41] == b"000004000000000000125824"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "12X4"), ("revenue_code", "1234567"), ("taxpayer_tax_id", "012.345.678-90"),
    ("state_registration", "1234567"), ("state_registration", "123456789"), ("state_registration", "1234567X"),
    ("origin_document", "12X4"), ("origin_document", "1" * 17),
    ("period_or_installment", "12026"), ("period_or_installment", "12202X"),
    ("period_or_installment", "002026"), ("period_or_installment", "132026"),
    ("principal_amount", Decimal("0")), ("principal_amount", Decimal("0.001")),
    ("monetary_update_amount", Decimal("-0.01")), ("mora_amount", Decimal("NaN")),
    ("penalty_amount", Decimal("10000000000000")), ("due_date", "20122026"), ("payment_date", None),
])
def test_invalid_darj_returns_field_and_payer_reference(remittance, darj, field, value):
    invalid = replace(darj, payer_reference="darj-invalido", **{field: value})
    assert_error(replace(remittance, payments=(darj, invalid)), field, invalid.payer_reference)


def test_darj_total_must_fit_payment_amount_field(remittance, darj):
    payment = replace(darj, principal_amount=Decimal("9999999999999.99"), mora_amount=Decimal("0.01"))
    assert_error(replace(remittance, payments=(payment,)), "total", payment.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto", "darf", "simples", "gps", "gare_sp"])
@pytest.mark.parametrize("darj_first", [True, False])
def test_darj_requires_exclusive_batch(
    remittance, darj, boleto, darf, darf_simples, gps, gare_sp, other_kind, darj_first,
):
    other = {
        "account": remittance.payments[0], "boleto": boleto, "darf": darf, "simples": darf_simples,
        "gps": gps, "gare_sp": gare_sp,
    }[other_kind]
    payments = (darj, other) if darj_first else (other, darj)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    assert [(error.field, error.reference, error.message) for error in result.errors] == [
        ("payments", darj.payer_reference, "Guias DARJ exigem um lote exclusivo."),
    ]


@pytest.fixture
def ipva():
    return IpvaPayment(
        revenue_code="1234", taxpayer_tax_id="01234567890", taxpayer_name="João da Silva",
        exercise="2026", renavam="12345678", state="ce", municipality="1234", plate="abc1d23",
        payment_option="1", new_renavam="123456789", amount=Decimal("123.45"),
        payment_date=date(2026, 12, 8), payer_reference="ipva-01", our_number="num-01",
    )


def test_ipva_layout_embeds_n5_in_single_n_with_cpf(remittance, ipva):
    result = PagForGenerator().generate(replace(remittance, payments=(ipva,)))
    assert result.errors == ()
    *lines, terminator = result.content.decode("ascii").split("\r\n")
    assert terminator == ""
    assert [line[7] for line in lines] == ["0", "1", "3", "5", "9"]
    assert all(len(line) == 240 for line in lines)
    _, batch, detail, subtotal, trailer = lines
    assert batch[:17] == "00100011C9825003 "
    assert detail[:17] == "0010001300001N000"
    assert detail[17:37] == "IPVA-01".ljust(20)
    assert detail[37:57] == "NUM-01".ljust(20)
    assert detail[57:87] == "JOAO DA SILVA".ljust(30)
    assert detail[87:95] == "08122026"
    assert detail[95:110] == "000000000012345"
    assert detail[110:116] == "001234"
    assert detail[116:132] == "0200001234567890"
    assert detail[132:134] == "25"
    assert detail[134:138] == "2026"
    assert detail[138:147] == "012345678"
    assert detail[147:149] == "CE"
    assert detail[149:154] == "01234"
    assert detail[154:161] == "ABC1D23"
    assert detail[161:162] == "1"
    assert detail[162:174] == "000123456789"
    assert detail[174:229] == " " * 55
    assert detail[229] == " "
    assert detail[230:240] == "0" * 10
    assert subtotal[17:41] == "000003000000000000012345"
    assert trailer[17:29] == "000001000005"


def test_two_ipva_payments_keep_cnpj_and_total_exact_cents(remittance, ipva):
    second = replace(
        ipva, taxpayer_tax_id="01234567000189", payer_reference="ipva-02", amount=Decimal("876.56"),
        payment_option="2", renavam="987654321", new_renavam="123456789012",
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(ipva, second)))
    assert result.errors == ()
    _, batch, first_detail, second_detail, subtotal, trailer = result.content.splitlines()
    assert batch[9:13] == b"9825"
    assert first_detail[8:17] == b"00001N000"
    assert second_detail[8:17] == b"00002N000"
    assert second_detail[95:110] == b"000000000087656"
    assert second_detail[116:132] == b"0101234567000189"
    assert second_detail[138:147] == b"987654321"
    assert second_detail[161:174] == b"2123456789012"
    assert subtotal[17:41] == b"000004000000000000100001"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "1234567"), ("revenue_code", "12X4"),
    ("taxpayer_tax_id", "0123456789"), ("taxpayer_tax_id", "012.345.678-90"),
    ("taxpayer_name", ""), ("exercise", "202"), ("exercise", "20261"), ("exercise", "202A"),
    ("renavam", "1234567890"), ("renavam", "12345678A"),
    ("state", "CEA"), ("state", ""), ("municipality", "123456"), ("municipality", "1234A"),
    ("plate", "ABC-1234"), ("plate", "ABC\n123"), ("payment_option", "12"), ("payment_option", " "),
    ("new_renavam", "1234567890123"), ("new_renavam", "12345678901A"), ("new_renavam", ""),
    ("amount", Decimal("0")), ("amount", Decimal("-0.01")), ("amount", Decimal("1.001")),
    ("amount", Decimal("NaN")), ("amount", Decimal("10000000000000")), ("amount", 10),
    ("payment_date", "08122026"), ("our_number", "x" * 21),
])
def test_invalid_ipva_diagnoses_field_without_partial_content(remittance, ipva, field, value):
    invalid = replace(ipva, payer_reference="ipva-invalido", **{field: value})
    assert_error(replace(remittance, payments=(ipva, invalid)), field, invalid.payer_reference)


@pytest.mark.parametrize("other_kind", ["account", "boleto", "darf", "darf_simples", "darj", "gps", "gare_sp"])
@pytest.mark.parametrize("ipva_first", [True, False])
def test_ipva_requires_exclusive_batch(remittance, ipva, request, other_kind, ipva_first):
    other = remittance.payments[0] if other_kind == "account" else request.getfixturevalue(other_kind)
    payments = (ipva, other) if ipva_first else (other, ipva)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    (error,) = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", ipva.payer_reference)
    assert "IPVA" in error.message


@pytest.fixture
def dpvat():
    return DpvatPayment(
        revenue_code="1234", taxpayer_tax_id="01234567890", taxpayer_name="João da Silva",
        exercise="2026", renavam="12345678", state="ce", municipality="1234", plate="abc1d23",
        new_renavam="123456789", amount=Decimal("43.21"), payment_date=date(2026, 12, 8),
        payer_reference="dpvat-01", our_number="num-01",
    )


def test_dpvat_layout_embeds_n6_in_single_n_with_cpf(remittance, dpvat):
    result = PagForGenerator().generate(replace(remittance, payments=(dpvat,)))
    assert result.errors == ()
    assert result.warnings == ()
    *lines, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert [line[7:8] for line in lines] == [b"0", b"1", b"3", b"5", b"9"]
    assert all(len(line) == 240 for line in lines)
    _, batch, detail, subtotal, trailer = lines
    assert batch[:17] == b"00100011C9827003 "
    assert detail[:17] == b"0010001300001N000"
    assert detail[17:37] == b"DPVAT-01".ljust(20)
    assert detail[37:57] == b"NUM-01".ljust(20)
    assert detail[57:87] == b"JOAO DA SILVA".ljust(30)
    assert detail[87:95] == b"08122026"
    assert detail[95:110] == b"000000000004321"
    assert detail[110:116] == b"001234"
    assert detail[116:132] == b"0200001234567890"
    assert detail[132:134] == b"27"
    assert detail[134:138] == b"2026"
    assert detail[138:147] == b"012345678"
    assert detail[147:149] == b"CE"
    assert detail[149:154] == b"01234"
    assert detail[154:161] == b"ABC1D23"
    assert detail[161:162] == b"5"
    assert detail[162:174] == b"000123456789"
    assert detail[174:230] == b" " * 56
    assert detail[230:240] == b"0" * 10
    assert subtotal[17:41] == b"000003000000000000004321"
    assert trailer[17:29] == b"000001000005"


def test_two_dpvat_payments_keep_cnpj_and_total_exact_cents(remittance, dpvat):
    second = replace(
        dpvat, taxpayer_tax_id="01234567000189", payer_reference="dpvat-02", amount=Decimal("56.80"),
        renavam="987654321", new_renavam="123456789012",
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(dpvat, second)))
    assert result.errors == ()
    _, _, first_detail, second_detail, subtotal, trailer = result.content.splitlines()
    assert first_detail[8:17] == b"00001N000"
    assert second_detail[8:17] == b"00002N000"
    assert second_detail[95:110] == b"000000000005680"
    assert second_detail[116:132] == b"0101234567000189"
    assert second_detail[138:147] == b"987654321"
    assert second_detail[161:174] == b"5123456789012"
    assert subtotal[17:41] == b"000004000000000000010001"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "1234567"), ("revenue_code", "12X4"),
    ("taxpayer_tax_id", "0123456789"), ("taxpayer_tax_id", "012.345.678-90"),
    ("taxpayer_name", ""), ("exercise", "202"), ("exercise", "202A"),
    ("renavam", "1234567890"), ("renavam", "12345678A"),
    ("state", "CEA"), ("state", ""), ("municipality", "123456"), ("municipality", "1234A"),
    ("plate", "ABC-1234"), ("plate", "ABC\n123"),
    ("new_renavam", "1234567890123"), ("new_renavam", "12345678901A"), ("new_renavam", ""),
    ("amount", Decimal("0")), ("amount", Decimal("-0.01")), ("amount", Decimal("1.001")),
    ("amount", Decimal("NaN")), ("amount", Decimal("10000000000000")), ("amount", 10),
    ("payment_date", "08122026"), ("our_number", "x" * 21), ("payer_reference", "x" * 21),
])
def test_invalid_dpvat_diagnoses_field_without_partial_content(remittance, dpvat, field, value):
    invalid = replace(dpvat, payer_reference="dpvat-invalido")
    invalid = replace(invalid, **{field: value})
    result = PagForGenerator().generate(replace(remittance, payments=(dpvat, invalid)))
    assert result.content is None
    (error,) = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, invalid.payer_reference)


def test_dpvat_batch_total_must_fit_trailer(remittance, dpvat):
    payment = replace(dpvat, amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,) * 1001), "total")


@pytest.mark.parametrize("other_kind", ["account", "boleto", "darf", "darf_simples", "darj", "gps", "gare_sp", "ipva"])
@pytest.mark.parametrize("dpvat_first", [True, False])
def test_dpvat_requires_exclusive_batch(remittance, dpvat, request, other_kind, dpvat_first):
    other = remittance.payments[0] if other_kind == "account" else request.getfixturevalue(other_kind)
    payments = (dpvat, other) if dpvat_first else (other, dpvat)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    (error,) = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", dpvat.payer_reference)
    assert "DPVAT" in error.message


@pytest.fixture
def licensing():
    return LicensingPayment(
        revenue_code="1234", taxpayer_tax_id="01234567890", taxpayer_name="João da Silva",
        exercise="2026", renavam="12345678", state="ce", municipality="1234", plate="abc1d23",
        withdrawal_option="2", new_renavam="123456789", amount=Decimal("43.21"),
        payment_date=date(2026, 12, 8), payer_reference="lic-01", our_number="num-01",
    )


def test_licensing_layout_puts_withdrawal_option_before_new_renavam(remittance, licensing):
    result = PagForGenerator().generate(replace(remittance, payments=(licensing,)))
    assert result.errors == ()
    assert result.warnings == ()
    assert result.content.isascii()
    *lines, terminator = result.content.split(b"\r\n")
    assert terminator == b""
    assert [len(line) for line in lines] == [240] * 5
    assert [line[7:8] for line in lines] == [b"0", b"1", b"3", b"5", b"9"]
    _, batch, detail, subtotal, trailer = lines
    assert batch[:17] == b"00100011C9826003 "
    assert detail[:17] == b"0010001300001N000"
    assert detail[17:37] == b"LIC-01".ljust(20)
    assert detail[37:57] == b"NUM-01".ljust(20)
    assert detail[57:87] == b"JOAO DA SILVA".ljust(30)
    assert detail[87:95] == b"08122026"
    assert detail[95:110] == b"000000000004321"
    assert detail[110:116] == b"001234"
    assert detail[116:132] == b"0200001234567890"
    assert detail[132:134] == b"26"
    assert detail[134:138] == b"2026"
    assert detail[138:147] == b"012345678"
    assert detail[147:149] == b"CE"
    assert detail[149:154] == b"01234"
    assert detail[154:161] == b"ABC1D23"
    assert detail[161:175] == b"52000123456789"
    assert detail[175:230] == b" " * 55
    assert detail[230:240] == b"0" * 10
    assert subtotal[17:41] == b"000003000000000000004321"
    assert trailer[17:29] == b"000001000005"


def test_two_licensing_payments_keep_cnpj_and_total_exact_cents(remittance, licensing):
    second = replace(
        licensing, taxpayer_tax_id="01234567000189", payer_reference="lic-02", amount=Decimal("56.80"),
        renavam="987654321", withdrawal_option="1", new_renavam="123456789012",
    )
    with localcontext() as context:
        context.prec = 3
        result = PagForGenerator().generate(replace(remittance, payments=(licensing, second)))
    assert result.errors == ()
    _, _, first_detail, second_detail, subtotal, trailer = result.content.splitlines()
    assert first_detail[8:17] == b"00001N000"
    assert second_detail[8:17] == b"00002N000"
    assert second_detail[95:110] == b"000000000005680"
    assert second_detail[116:132] == b"0101234567000189"
    assert second_detail[138:147] == b"987654321"
    assert second_detail[161:175] == b"51123456789012"
    assert subtotal[17:41] == b"000004000000000000010001"
    assert trailer[17:29] == b"000001000006"


@pytest.mark.parametrize("field, value", [
    ("revenue_code", "12X4"), ("taxpayer_tax_id", "012.345.678-90"), ("taxpayer_name", ""),
    ("exercise", "202"), ("renavam", "1234567890"), ("state", "CEA"), ("municipality", "1234A"),
    ("plate", "ABC-1234"), ("withdrawal_option", ""), ("withdrawal_option", " "),
    ("withdrawal_option", "12"), ("withdrawal_option", "\n"), ("withdrawal_option", "🚗"),
    ("withdrawal_option", 2), ("new_renavam", "1234567890123"), ("new_renavam", "12345678901A"),
    ("amount", Decimal("0")), ("amount", Decimal("1.001")), ("payment_date", "08122026"),
    ("our_number", "x" * 21),
])
def test_invalid_licensing_diagnoses_field_without_partial_content(remittance, licensing, field, value):
    invalid = replace(licensing, payer_reference="lic-invalido", **{field: value})
    assert_error(replace(remittance, payments=(licensing, invalid)), field, invalid.payer_reference)


def test_licensing_batch_total_must_fit_trailer(remittance, licensing):
    payment = replace(licensing, amount=Decimal("9999999999999.99"))
    assert_error(replace(remittance, payments=(payment,) * 1001), "total")


@pytest.mark.parametrize("other_kind", ["account", "boleto", "darf", "darf_simples", "darj", "gps", "gare_sp", "ipva", "dpvat"])
@pytest.mark.parametrize("licensing_first", [True, False])
def test_licensing_requires_exclusive_batch(remittance, licensing, request, other_kind, licensing_first):
    other = remittance.payments[0] if other_kind == "account" else request.getfixturevalue(other_kind)
    payments = (licensing, other) if licensing_first else (other, licensing)
    result = PagForGenerator().generate(replace(remittance, payments=payments))
    assert result.content is None
    (error,) = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", "payments", licensing.payer_reference)
    assert "licenciamento" in error.message


def account_payment_variant(payment, kind):
    if kind == "internal":
        return internal_payment(payment)
    if kind == "DOC":
        return replace(payment, clearing_house_code="700", transfer_method="DOC", transfer_code="07")
    if kind == "ISPB":
        return replace(payment, clearing_house_code="988", ispb="12345678")
    return payment


@pytest.mark.parametrize(("kind", "baseline"), [
    ("internal", "0e130b6fa130cc8fcc9e4db8c284b8be27676a352ab932632ba386298b638c3a"),
    ("TED", "6d6a2d5fb8ed6b10f9bd20a5984507ac68cb1b2f714e0c046cf3a539bf5a72d6"),
    ("DOC", "4c39bcdf2226c25e4df4c614e96b2f6d738fa76567b929e8edaac01a4e6f2681"),
    ("ISPB", "f7a4768fc92d5b51e345953030710fff7a1f27cdd52a05f28fa6aae77f2dc1a3"),
])
def test_bb_conventional_b_false_keeps_original_bytes(remittance, kind, baseline):
    payment = account_payment_variant(remittance.payments[0], kind)
    generator = PagForGenerator()
    default = generator.generate(replace(remittance, payments=(payment,)))
    assert default.errors == ()
    assert sha256(default.content).hexdigest() == baseline

    payment = replace(payment, bb_conventional_b=False)
    explicit = generator.generate(replace(remittance, payments=(payment,)))
    assert explicit == default


@pytest.mark.parametrize(("kind", "form", "chamber"), [
    ("internal", b"01", b"000"),
    ("TED", b"03", b"018"),
    ("DOC", b"03", b"700"),
])
@pytest.mark.parametrize(("tax_id", "registration"), [
    ("01234567890", b"100001234567890"),
    ("01234567000189", b"201234567000189"),
])
def test_bb_conventional_b_layout(remittance, kind, form, chamber, tax_id, registration):
    payment = account_payment_variant(remittance.payments[0], kind)
    payment = replace(
        payment, bb_conventional_b=True, beneficiary=replace(payment.beneficiary, tax_id=tax_id),
    )
    result = PagForGenerator().generate(replace(remittance, payments=(payment,)))

    assert result.errors == ()
    _, batch, detail, identification, subtotal, trailer = result.content.splitlines()
    assert batch[11:13] == form
    assert detail[8:20] == b"00001A000" + chamber
    assert len(identification) == 240
    assert identification == (
        b"0010001300002B   " + registration + b" " * 30 + b"0" * 5
        + b" " * 50 + b"0" * 5 + b" " * 5 + b"0" * 83
        + b" " * 15 + b"0000000" + b" " * 8
    )
    assert subtotal[17:41] == b"000004000000000000012345"
    assert trailer[17:29] == b"000001000006"


def test_bb_conventional_b_mixed_with_plain_ted_and_ispb(remittance):
    plain = remittance.payments[0]
    conventional = replace(plain, bb_conventional_b=True)
    ispb = replace(plain, reference="ted-ispb", clearing_house_code="988", ispb="12345678",
                   amount=Decimal("2.50"))
    plain = replace(plain, reference="ted-plain", amount=Decimal("1.01"))
    result = PagForGenerator().generate(replace(remittance, payments=(conventional, plain, ispb)))

    assert result.errors == ()
    _, batch, *details, subtotal, trailer = result.content.splitlines()
    assert batch[11:13] == b"03"
    assert [line[8:14] for line in details] == [b"00001A", b"00002B", b"00003A", b"00004A", b"00005B"]
    assert details[1][232:240] == b" " * 8
    assert details[4][232:240] == b"12345678"
    assert subtotal[17:41] == b"000007000000000000012696"
    assert trailer[17:29] == b"000001000009"


@pytest.mark.parametrize("invalid", [None, 0, 1, "false"])
def test_bb_conventional_b_rejects_non_boolean_after_valid_payment(remittance, invalid):
    first = remittance.payments[0]
    bad = replace(first, reference="invalid-flag", bb_conventional_b=invalid)
    assert_error(replace(remittance, payments=(first, bad)), "bb_conventional_b", bad.reference)


def test_bb_conventional_b_rejects_ispb_conflict_after_valid_payment(remittance):
    first = remittance.payments[0]
    bad = replace(first, reference="invalid-ispb", clearing_house_code="988", ispb="12345678",
                  bb_conventional_b=True)
    assert_error(replace(remittance, payments=(first, bad)), "bb_conventional_b", bad.reference)


def test_bb_conventional_b_physical_limit_precedes_formatting(remittance, monkeypatch):
    first = remittance.payments[0]
    follow_up = replace(first, reference="limite", bb_conventional_b=True)
    batch = replace(remittance, payments=(first, follow_up))

    monkeypatch.setattr(banco_do_brasil, "_MAX_DETAIL_RECORDS", 3, raising=False)
    assert PagForGenerator().generate(batch).errors == ()

    monkeypatch.setattr(banco_do_brasil, "_MAX_DETAIL_RECORDS", 2)
    follow_up = replace(follow_up, amount=Decimal("-1"))
    assert_error(replace(batch, payments=(first, follow_up)), "payments", follow_up.reference)


@pytest.fixture
def bb_retention():
    return Cnab240Retention(
        income_tax=Decimal("1.23"), service_tax=Decimal("4.56"), financial_operations_tax=Decimal("7.89"),
        other_deductions=Decimal("10.11"), other_additions=Decimal("12.13"),
        substitute_account=BankAccount("237", "321", "Z", "654", "Y", "X"),
        social_security=Decimal("14.15"),
    )


def test_bb_retention_payment_writes_c_without_credited_payment_account(remittance, bb_retention):
    """Catches BB C writing the Bradesco credited-account area or entering C in the total."""
    payment, = remittance.payments
    result = PagForGenerator().generate(replace(remittance, payments=(BBRetentionPayment(payment, (bb_retention,)),)))

    assert result.errors == ()
    _, batch, a, c, subtotal, trailer = result.content.splitlines()
    assert batch[:17] == b"00100011C2003003 "
    assert [row[8:14] for row in (a, c)] == [b"00001A", b"00002C"]
    assert c[17:127] == (
        b"000000000000123000000000000456000000000000789000000000001011000000000001213"
        b"00321Z000000000654YX000000000001415"
    )
    assert c[127:240] == b" " * 113
    assert subtotal[17:41] == b"000004000000000000012345"
    assert trailer[17:29] == b"000001000006"


def test_bb_retention_payment_keeps_a_b_c_sequence_and_total(remittance, bb_retention):
    """Catches C skipping a following A or changing its financial total."""
    payment, = remittance.payments
    wrapped = BBRetentionPayment(payment=replace(payment, bb_conventional_b=True), retentions=(
        bb_retention, replace(bb_retention, income_tax=Decimal("2.00")),
    ))
    simple = replace(payment, reference="fatura-02", amount=Decimal("1.00"))

    result = PagForGenerator().generate(replace(remittance, payments=(wrapped, simple)))

    assert result.errors == ()
    _, _, *details, subtotal, trailer = result.content.splitlines()
    assert [row[8:14] for row in details] == [b"00001A", b"00002B", b"00003C", b"00004C", b"00005A"]
    assert details[-1][73:93] == b"FATURA-02".ljust(20)
    assert subtotal[17:41] == b"000007000000000000012445"
    assert trailer[17:29] == b"000001000009"


@pytest.mark.parametrize(("wrapped", "field", "reference"), [
    (lambda payment, retention: BBRetentionPayment(payment, ()), "retentions", "fatura-01"),
    (lambda _payment, retention: BBRetentionPayment(None, (retention,)), "payment", None),
    (
        lambda payment, retention: BBRetentionPayment(
            payment, (replace(retention, payment_account="CRED-001"),),
        ),
        "retention.payment_account", "fatura-01",
    ),
])
def test_bb_retention_payment_rejects_invalid_wrapper_atomically(remittance, bb_retention, wrapped, field, reference):
    """Catches malformed C wrappers serializing a partial BB remittance."""
    payment, = remittance.payments
    result = PagForGenerator().generate(replace(remittance, payments=(wrapped(payment, bb_retention),)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_bb_retention_payment_rejects_cancellation_and_mixed_lot(remittance, bb_retention, boleto):
    """Catches a BB retention C being silently discarded by unsupported operations."""
    payment, = remittance.payments
    wrapped = BBRetentionPayment(payment, (bb_retention,))

    cancelled = PagForGenerator().generate(replace(remittance, payments=(wrapped,)), cancel_scheduled=True)
    mixed = PagForGenerator().generate(replace(remittance, payments=(wrapped, boleto)))

    assert cancelled.content is None
    assert cancelled.errors[0].field == "payments"
    assert mixed.content is None
    assert mixed.errors[0].field == "payments"


def test_bb_retention_payment_checks_physical_limit_before_formatting(remittance, bb_retention, monkeypatch):
    """Catches a C-driven limit error after the BB header has started formatting."""
    payment, = remittance.payments
    wrapped = BBRetentionPayment(payment, (bb_retention,))

    def unexpected_company_fields(*args):
        pytest.fail("O lote acima do limite iniciou a formatação")

    monkeypatch.setattr(banco_do_brasil, "_MAX_DETAIL_RECORDS", 1)
    monkeypatch.setattr(banco_do_brasil, "_company_fields", unexpected_company_fields)
    result = PagForGenerator().generate(replace(remittance, payments=(wrapped,)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", payment.reference)]
