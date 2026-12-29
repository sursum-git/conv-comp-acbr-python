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
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, IdentifiedParty,
    PaymentRemittance, PostalAddress,
)


def remittance(*payments):
    origin = BankAccount("422", "112", " ", "45", "3", "X", account_type="27")
    return PaymentRemittance(Company("Indústria", "12345678000195", origin, "Saf-123"),
                             8, datetime(2026, 12, 10, 9, 8, 7), payments)


def payment(method=None, **changes):
    bank, chamber, purpose = {None: ("422", "000", None), "TED": ("341", "018", "00010"),
                              "DOC": ("341", "700", "07")}[method]
    account = BankAccount(bank, "4567", "9", "987654321012", "8", "Y")
    supplier = Beneficiary("João", "01234567890", account)
    return replace(AccountPayment(supplier, date(2026, 12, 15), Decimal("19.95"), "NF-1",
                                  chamber, method, purpose), **changes)


def generate(value):
    return pagfor.SafraPagForGenerator().generate(value)


def payroll_remittance(*payments):
    origin = BankAccount("422", "112", " ", "45", "3")
    return PaymentRemittance(Company("Indústria", "12345678000195", origin, "Folha-123"),
                             8, datetime(2026, 12, 10, 9, 8, 7), payments)


def payroll_payment(**changes):
    account = BankAccount("422", "4567", " ", "987654321012", "8")
    employee = Beneficiary("Ana", "01234567890", account)
    account_payment = AccountPayment(
        employee, date(2026, 12, 15), Decimal("19.95"), "FOLHA-1", "000",
    )
    value = pagfor.SafraPayrollPayment(
        account_payment,
        PostalAddress("Rua do Sol", "123", "São Paulo", "01001001", "SP", "Apto 4", "Centro"),
        "MAT-1", "ana@example.com", "11987654321",
    )
    return replace(value, **changes)


def generate_payroll(value):
    return pagfor.SafraPagForGenerator().generate_payroll(value)


@pytest.mark.parametrize("field,value", [("account_type", "03"), ("payment_account_number", "123456789")])
@pytest.mark.parametrize("owner", ["company", "employee"])
def test_payroll_rejects_unrepresented_account_data(field, value, owner):
    entry = payroll_payment()
    remittance = payroll_remittance(entry)
    if owner == "company":
        account = replace(remittance.company.bank_account, **{field: value})
        remittance = replace(remittance, company=replace(remittance.company, bank_account=account))
    else:
        beneficiary = entry.payment.beneficiary
        account = replace(beneficiary.bank_account, **{field: value})
        payment = replace(entry.payment, beneficiary=replace(beneficiary, bank_account=account))
        remittance = replace(remittance, payments=(replace(entry, payment=payment),))

    result = generate_payroll(remittance)
    assert result.content is None
    assert result.errors[0].field == field


def test_payroll_accepts_explicit_current_account_type_without_changing_bytes():
    entry = payroll_payment()
    remittance = payroll_remittance(entry)
    company = replace(remittance.company, bank_account=replace(remittance.company.bank_account, account_type="01"))
    beneficiary = entry.payment.beneficiary
    employee = replace(beneficiary, bank_account=replace(beneficiary.bank_account, account_type="01"))
    updated_entry = replace(entry, payment=replace(entry.payment, beneficiary=employee))
    updated = replace(remittance, company=company, payments=(updated_entry,))
    assert generate_payroll(updated).content == generate_payroll(remittance).content


def test_payroll_writes_a_b_trailers_and_final_sub():
    """Catches a supplier-layout fallback or a missing Safra EOF marker."""
    first = payroll_payment()
    second = replace(
        first,
        payment=replace(first.payment, amount=Decimal("0.05"), reference="FOLHA-2"),
        employee_registration="", email="", mobile_phone="",
    )

    result = generate_payroll(payroll_remittance(first, second))

    assert result.errors == ()
    assert result.content.endswith(b"\r\n\x1a")
    lines = result.content[:-1].decode("ascii").splitlines()
    assert [len(line) for line in lines] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = lines
    assert header[:17] == "42200000" + " " * 9
    assert header[17:72] == "212345678000195" + "Folha-123".ljust(20) + "00112 0000000000453 "
    assert header[72:102] == "INDUSTRIA".ljust(30)
    assert header[102:142] == "BANCO SAFRA S/A".ljust(30) + " " * 10
    assert header[142:] == "11012202609080700000810300000" + " " * 69
    assert batch[:17] == "42200011C3001046 "
    assert batch[17:102] == header[17:102]
    assert batch[102:106] == "HD01"
    assert batch[106:222] == " " * 116
    assert batch[222:224] == "01"
    assert batch[224:] == " " * 16
    assert a[:43] == "4220001300001A00000042204567 9876543210128 "
    assert a[43:93] == "ANA".ljust(30) + "FOLHA-1".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert a[134:] == (
        " " * 20 + "0" * 8 + "0" * 15 + " " * 4 + " " * 30 + " " * 6 + " " * 2
        + "0" * 5 + " " * 5 + "0" + " " * 10
    )
    assert b[:32] == "4220001300002B   100001234567890"
    assert b[32:] == (
        "RUA DO SOL".ljust(30) + "00123" + "APTO 4".ljust(15) + "CENTRO".ljust(15)
        + "SAO PAULO".ljust(20) + "01001" + "001" + "SP" + "MAT-1".ljust(10)
        + " " * 10 + "ana@example.com".ljust(50) + " " * 10 + "11987654321" + "0" * 14 + "0" * 8
    )
    assert a2[8:14] == "00003A" and b2[8:14] == "00004B"
    assert b2[127:137] == " " * 10 and b2[147:197] == " " * 50 and b2[207:218] == " " * 11
    assert subtotal == "42200015" + " " * 9 + "000006000000000000002000" + " " * 199
    assert trailer == "42299999" + " " * 9 + "000001000008000000" + " " * 205


@pytest.mark.parametrize("invalid,field,reference", [
    (lambda first: replace(first, payment=replace(first.payment, clearing_house_code="018", reference="CAMARA")),
     "clearing_house_code", "CAMARA"),
    (lambda first: replace(first, payment=replace(first.payment, transfer_method="TED", reference="TED")),
     "transfer_method", "TED"),
    (lambda first: replace(first, payment=replace(first.payment, ispb="12345678", reference="ISPB")), "ispb", "ISPB"),
    (lambda first: replace(first, payment=replace(first.payment, bb_conventional_b=True, reference="BB-B")),
     "bb_conventional_b", "BB-B"),
    (lambda first: replace(first, address=replace(first.address, number="12A")), "number", "FOLHA-2"),
    (lambda first: replace(first, address=replace(first.address, complement="")), "complement", "FOLHA-2"),
    (lambda first: replace(first, address=replace(first.address, neighborhood="")), "neighborhood", "FOLHA-2"),
    (lambda first: replace(first, mobile_phone="1198765432"), "mobile_phone", "FOLHA-2"),
])
def test_payroll_rejects_unserializable_second_employee_atomically(invalid, field, reference):
    first = payroll_payment()
    second = replace(first, payment=replace(first.payment, reference="FOLHA-2"))
    result = generate_payroll(payroll_remittance(first, invalid(second)))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [(field, reference)]


def test_payroll_rejects_non_wrapper_and_its_own_employee_limit():
    first = payroll_payment()
    raw = first.payment

    result = generate_payroll(payroll_remittance(raw))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", "FOLHA-1")]
    result = generate_payroll(payroll_remittance(*((first,) * 50000)))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payments", None)]


def test_payroll_rejects_duplicate_company_reference_on_the_same_payment_date():
    """Catches the N-42 uniqueness rule for the company's payment reference."""
    first = payroll_payment()
    duplicate = replace(first, payment=replace(first.payment, amount=Decimal("0.05")))

    result = generate_payroll(payroll_remittance(first, duplicate))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("reference", "FOLHA-1")]


def test_header_and_batch_split_origin_but_keep_twelve_digit_destination():
    first = payment(ispb="01234567")
    second = payment(reference="NF-2", amount=Decimal("0.05"))
    result = generate(remittance(first, second))
    assert result.errors == ()
    *lines, end = result.content.decode("ascii").split("\r\n")
    assert end == ""
    assert [len(line) for line in lines] == [240] * 8
    header, batch, a, b, a2, b2, subtotal, trailer = lines
    assert header[:17] == "42200000" + " " * 9
    assert batch[:17] == "42200011C2001000 "
    for line in (header, batch):
        assert line[17:72] == "212345678000195" + "Saf-123".ljust(20) + "00112 0000270000453X"
        assert line[72:102] == "INDUSTRIA".ljust(30)
    assert header[102:] == "BANCO SAFRA S.A".ljust(40) + "11012202609080700000810301600" + " " * 69
    assert batch[102:] == " " * 70 + "00000" + " " * 35 + "00000000" + " " * 20
    assert a[:43] == "4220001300001A0000004220456799876543210128Y"
    assert a[43:93] == "JOAO".ljust(30) + "NF-1".ljust(20)
    assert a[93:134] == "15122026BRL" + "0" * 15 + "000000000001995"
    assert b[:32] == "4220001300002B   100001234567890"
    assert b[225:] == " 00000001234567"
    assert (a2[8:14], b2[8:14], b2[225:]) == ("00003A", "00004B", " " + "0" * 14)
    assert subtotal[0:41] == "42200015" + " " * 9 + "000006000000000000002000"
    assert trailer[0:29] == "42299999" + " " * 9 + "000001000008"


@pytest.mark.parametrize("method,wire,purpose", [("TED", "018341", "  00010"), ("DOC", "700341", "07     ")])
def test_form_03_omits_ispb(method, wire, purpose):
    result = generate(remittance(payment(method, amount=Decimal("4999.99"))))
    assert result.errors == ()
    _, batch, a, b, *_ = result.content.decode("ascii").splitlines()
    assert batch[9:16] == "2003000"
    assert a[17:23] == wire
    assert a[217:224] == purpose
    assert b[225:] == " 000000" + " " * 8


@pytest.mark.parametrize("method", ["TED", "DOC"])
def test_form_03_rejects_ispb_instead_of_silently_dropping_it(method):
    result = generate(remittance(payment(method, ispb="01234567")))
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("ispb", "NF-1")]


@pytest.mark.parametrize("field,value", [
    ("account_type", None), ("account_type", "1234567"), ("account_type", "A01"),
    ("account_number", "1234567"), ("account_number", "12-345"), ("bank_code", "001"),
])
def test_rejects_invalid_origin_account(field, value):
    value_rem = remittance(payment())
    origin = replace(value_rem.company.bank_account, **{field: value})
    result = generate(replace(value_rem, company=replace(value_rem.company, bank_account=origin)))
    assert result.content is None
    assert [error.field for error in result.errors] == [field]


@pytest.mark.parametrize("first_method,second_method,changes,field", [
    ("TED", "DOC", {}, "transfer_method"), (None, "TED", {}, "transfer_method"),
    ("DOC", "DOC", {"amount": Decimal("5000")}, "amount"),
    ("TED", "TED", {"clearing_house_code": "700"}, "clearing_house_code"),
    (None, None, {"ispb": "A2345678"}, "ispb"), (None, None, {"ispb": "123456789"}, "ispb"),
])
def test_invalid_second_payment_is_atomic(first_method, second_method, changes, field):
    result = generate(remittance(payment(first_method), payment(second_method, reference="NF-2", **changes)))
    assert result.content is None
    error, = result.errors
    assert (error.code, error.field, error.reference) == ("invalid_field", field, "NF-2")


def test_test_mode_rejected():
    result = generate(replace(remittance(payment()), test_mode=True))
    assert result.content is None
    assert [error.field for error in result.errors] == ["test_mode"]


def boleto(bank="422", **changes):
    first = BoletoPayment(bank + "9" + "2" * 40, "Comércio", date(2026, 12, 18),
                          Decimal("12.34"), Decimal("0.15"), Decimal("0.01"), date(2026, 12, 15),
                          Decimal("12.20"), "nf-a", "Ab12", IdentifiedParty("José", "01234567890"),
                          IdentifiedParty("Comércio", "12345678000195"))
    return replace(first, **changes)


@pytest.mark.parametrize("bank,form", [("422", "30"), ("341", "31")])
def test_boleto_uses_origin_and_two_details_per_payment(bank, form):
    first = boleto(bank, sacador_avalista=IdentifiedParty("João", "01234567890"))
    result = generate(remittance(first, boleto(bank, payer_reference="", our_number="")))
    assert result.errors == ()
    header, batch, j, j52, second, complement, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert header[163:166] == "103"
    assert batch[:17] == "42200011C20" + form + "000 "
    assert batch[58:72] == "0000270000453X"
    assert j[:91] == "4220001300001J000" + first.barcode + "COMERCIO".ljust(30)
    assert j[91:167] == ("18122026" + "000000000001234000000000000015000000000000001" +
                         "15122026" + "000000000001220")
    assert j[182:] == "NF-A".ljust(20) + "Ab12".ljust(20) + "09" + " " * 16
    parties = "1" + "01234567890".zfill(15) + "JOSE".ljust(40)
    parties += "2" + "12345678000195".zfill(15) + "COMERCIO".ljust(40)
    assert j52 == ("4220001300002J 0052" + parties + "1" + "01234567890".zfill(15)
                   + "JOAO".ljust(40) + " " * 53)
    assert second[8:14] == "00003J" and second[182:222] == " " * 40
    assert complement[8:19] == "00004J 0052" and complement[131:] == "0" * 16 + " " * 93
    assert subtotal[17:41] == "000006000000000000002440"
    assert trailer[17:29] == "000001000008"


@pytest.mark.parametrize("key,txid", [("fornecedor@example.com", None), ("pix.example.com/qr/AbC", "qrAbC9")])
def test_pix_qr_emits_both_j52s_and_preserves_case(key, txid):
    qr = boleto(barcode="", due_date=None, title_amount=Decimal(0), discount=Decimal(0), addition=Decimal(0),
                pix_key=key, pix_txid=txid)
    result = generate(remittance(qr, qr))
    assert result.errors == ()
    lines = result.content.decode("ascii").splitlines()
    assert [len(line) for line in lines] == [240] * 10
    assert lines[1][:17] == "42200011C2047000 "
    assert [line[8:13] for line in lines[2:8]] == ["00001", "00002", "00003", "00004", "00005", "00006"]
    assert lines[2][17:61] == " " * 44 and lines[2][91:144] == "0" * 53
    for conventional, pix in [(lines[3], lines[4]), (lines[6], lines[7])]:
        assert pix[13:131] == conventional[13:131]
        assert conventional[131:] == "0" * 16 + " " * 93
        assert pix[131:] == key.ljust(79) + (txid or "").ljust(30)
    assert lines[-2][17:41] == "000008000000000000002440"


@pytest.mark.parametrize("first,second,field", [
    (payment(), boleto(), "payments"), (boleto(), payment(), "payments"),
    (boleto(), boleto("104"), "barcode"), (boleto(), boleto(barcode="", pix_key="pix@example.com"), "barcode"),
    (boleto(), boleto(barcode="4221" + "0"*40), "barcode"),
    (boleto(), boleto(pix_txid="A1"), "pix_key"),
    (boleto(), boleto(barcode="", pix_key="inválida"), "pix_key"),
    (boleto(), boleto(barcode="", pix_key="pix@example.com", pix_txid="X"*31), "pix_txid"),
])
def test_boleto_diagnostics_discard_the_entire_file(first, second, field):
    reference = second.payer_reference if isinstance(second, BoletoPayment) else second.reference
    result = generate(remittance(first, second))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == (field, reference)


def test_pix_sequence_limit_accounts_for_both_j52s():
    qr = boleto(barcode="", pix_key="pix@example.com")
    result = generate(remittance(*((qr,) * 33334)))
    assert result.content is None
    assert [error.field for error in result.errors] == ["payments"]


@pytest.mark.parametrize("txid,expected", [
    (None, ""), ("", ""), ("***", ""), ("a", "a"), ("Aa123" * 5, "Aa123" * 5),
])
def test_static_pix_txid_preserves_identifiers_and_leaves_absence_blank(txid, expected):
    qr = boleto(barcode="", pix_key="pix@example.com", pix_txid=txid)
    result = generate(remittance(qr))
    assert result.errors == ()
    assert result.content.splitlines()[4][210:240] == expected.encode("ascii").ljust(30)


@pytest.mark.parametrize("txid", ["x y", "x" * 26, "é", "a-b", "**", 123])
def test_invalid_static_txid_discards_previous_valid_pix(txid):
    qr = boleto(barcode="", pix_key="pix@example.com", pix_txid="Ab1")
    result = generate(remittance(qr, replace(qr, payer_reference="NF-2", pix_txid=txid)))
    assert result.content is None
    error, = result.errors
    assert (error.field, error.reference) == ("pix_txid", "NF-2")


def test_dynamic_pix_keeps_thirty_position_txid():
    txid = "Ab123" * 6
    result = generate(remittance(boleto(barcode="", pix_key="pix.example.com/qr/1", pix_txid=txid)))
    assert result.errors == ()
    assert result.content.splitlines()[4][210:240] == txid.encode("ascii")


@pytest.mark.parametrize("args,service,form,version,count,sub", [
    ([], "20", "01", "000", 6, False), (["--boleto"], "20", "30", "000", 6, False),
    (["--pix"], "20", "47", "000", 7, False), (["--folha"], "30", "01", "046", 6, True),
    (["--concessionaria"], "22", "11", "000", 5, False),
    (["--concessionaria", "--servico", "20", "--forma", "13"], "20", "13", "000", 5, False),
    (["--darj-acbr"], "22", "21", "000", 5, False),
])
def test_example_writes_a_safra_remittance(tmp_path, args, service, form, version, count, sub):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "safra.rem"
    run = subprocess.run([sys.executable, str(root / "examples/generate_pagfor_safra.py"), str(output), *args],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "src")}, capture_output=True)
    assert run.returncode == 0, run.stderr
    content = output.read_bytes()
    assert content.endswith(b"\r\n\x1a") is sub
    lines = content[:-1].splitlines() if sub else content.splitlines()
    assert [len(line) for line in lines] == [240] * count
    assert lines[1][:17] == ("42200011C" + service + form + version + " ").encode("ascii")


@pytest.mark.parametrize("dda", [False, True])
def test_dda_adds_one_j53_per_selected_boleto(dda):
    plain = boleto()
    linked = replace(plain, dda_linked=True, payer=IdentifiedParty("Agregador", "01234567890"))
    envelope = remittance(linked, plain)
    result = pagfor.SafraPagForGenerator().generate(envelope, dda=dda)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    details = rows[2:-2]
    assert all(len(row) == 240 for row in rows)
    codes = ["J000", "J 0052", "J 0053", "J000", "J 0052"] + (["J 0053"] if dda else [])
    assert len(details) == len(codes)
    for sequence, (row, code) in enumerate(zip(details, codes), 1):
        assert row.startswith(f"42200013{sequence:05d}{code}")
    company = "2012345678000195" + "INDUSTRIA".ljust(40)
    assert details[2][19:] == company + "1000001234567890" + "AGREGADOR".ljust(40) + " " * 109
    if dda:
        assert details[5][19:] == company + details[4][19:75] + " " * 109
    assert rows[-2][17:41] == f"{len(details) + 2:06d}000000000000002440"
    assert rows[-1][17:29] == f"000001{len(rows):06d}"


def concession(**changes):
    return replace(
        ConcessionPayment(
            "82680000000180700010000000000000000000000001", "Águas do Sul",
            date(2026, 12, 18), date(2026, 12, 15), Decimal("18.07"), "guia-1", "nosso-1",
        ),
        **changes,
    )


def acbr_concession(value, **options):
    settings = {
        "concession_profile": "acbr_compatibility",
        "concession_service": "22",
        "concession_form": "11",
    }
    settings.update(options)
    return pagfor.SafraPagForGenerator().generate(value, **settings)


@pytest.mark.parametrize("service,form", [("22", "11"), ("20", "13"), ("30", "16"), ("98", "31")])
def test_acbr_compatibility_concession_serializes_generic_o(service, form):
    first = concession()
    second = concession(
        barcode="82600000000000500010000000000000000000000001",
        payer_reference="guia-2", payment_amount=Decimal("0.05"), our_number="",
    )
    result = acbr_concession(remittance(first, second), concession_service=service, concession_form=form)

    assert result.errors == ()
    header, batch, detail, other, subtotal, trailer, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and all(len(line) == 240 for line in (header, batch, detail, other, subtotal, trailer))
    assert header[163:166] == "103"
    assert batch[:17] == f"42200011C{service}{form}000 "
    assert batch[222:224] == "  "
    assert detail == (
        "4220001300001O000" + first.barcode + "AGUAS DO SUL".ljust(30) +
        "1812202615122026000000000001807" + "guia-1".ljust(20) + "nosso-1".ljust(20) + " " * 78
    )
    assert other[8:17] == "00002O000"
    assert other[107:] == "000000000000005" + "guia-2".ljust(20) + " " * 98
    assert subtotal[17:41] == "000004000000000000001812"
    assert trailer[17:29] == "000001000006"


@pytest.mark.parametrize("profile,service,form,indicator,field", [
    (None, "22", "11", None, "concession_profile"),
    ("outro", "22", "11", None, "concession_profile"),
    ("acbr_compatibility", None, "11", None, "concession_service"),
    ("acbr_compatibility", "99", "11", None, "concession_service"),
    ("acbr_compatibility", {}, "11", None, "concession_service"),
    ("acbr_compatibility", "22", None, None, "concession_form"),
    ("acbr_compatibility", "22", "99", None, "concession_form"),
    ("acbr_compatibility", "22", [], None, "concession_form"),
    ("acbr_compatibility", "22", "11", "01", "concession_debit_indicator"),
])
def test_acbr_compatibility_validates_its_options(profile, service, form, indicator, field):
    result = pagfor.SafraPagForGenerator().generate(
        remittance(concession()),
        concession_profile=profile,
        concession_service=service,
        concession_form=form,
        concession_debit_indicator=indicator,
    )
    assert result.content is None
    assert result.errors[0].field == field


def test_concession_without_the_opt_in_profile_remains_rejected():
    result = pagfor.SafraPagForGenerator().generate(remittance(concession()))
    assert result.content is None
    assert result.errors[0].field == "payments"


def test_acbr_compatibility_requires_an_o_only_lot_and_rejects_dda():
    first = concession()
    account = payment()
    options = {"concession_profile": "acbr_compatibility", "concession_service": "22", "concession_form": "11"}
    for payments, reference in [((account,), account.reference), ((first, account), account.reference)]:
        result = pagfor.SafraPagForGenerator().generate(remittance(*payments), **options)
        assert result.content is None
        assert (result.errors[0].field, result.errors[0].reference) == ("payments", reference)
    result = pagfor.SafraPagForGenerator().generate(remittance(first), dda=True, **options)
    assert result.content is None
    assert result.errors[0].field == "payments"
