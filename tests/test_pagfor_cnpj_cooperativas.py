from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
import test_pagfor_sicoob_account_return as sicoob_return
import test_pagfor_sicredi_account_return as sicredi_return
import test_pagfor_santander_account_return as santander_return
import test_pagfor_sicoob_boleto_return as sicoob_boleto_return
import test_pagfor_sicredi_boleto_return as sicredi_boleto_return
import test_pagfor_santander_boleto_return as santander_boleto_return
import test_pagfor_sicoob_concession_return as sicoob_concession
import test_pagfor_sicredi_concession_return as sicredi_concession
import test_pagfor_santander_concession_return as santander_concession
from test_pagfor_caixa_boleto_return import barcode


CNPJ = "AB345678000195"


def remittance(bank):
    agreement = {"756": "3984", "748": "0a42", "033": "00331234000000003984"}[bank]
    branch_digit = " " if bank == "748" else "5"
    company = pagfor.Company("Empresa", CNPJ, pagfor.BankAccount(bank, "1234", branch_digit, "318", "9"), agreement)
    beneficiary = pagfor.Beneficiary("Favorecido", CNPJ, pagfor.BankAccount(bank, "123", "4", "4567", "8"))
    payment = pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "NF-1", "000")
    return pagfor.PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (payment,))


@pytest.mark.parametrize("bank", ["756", "748", "033"])
def test_company_and_beneficiary_cnpj_are_written_in_current_account_layout(bank):
    generators = {"756": pagfor.SicoobPagForGenerator, "748": pagfor.SicrediPagForGenerator,
                  "033": pagfor.SantanderPagForGenerator}
    options = {"account_layout": "current_089_045"} if bank == "748" else {}
    result = generators[bank]().generate(remittance(bank), **options)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[0][17:32] == rows[1][17:32] == "2" + CNPJ
    assert rows[3][17:32] == "2" + CNPJ
    assert all(len(row) == 240 for row in rows)


def test_sicredi_legacy_still_rejects_alphanumeric_cnpj():
    result = pagfor.SicrediPagForGenerator().generate(remittance("748"))
    assert result.content is None and result.errors[0].field == "tax_id"


@pytest.mark.parametrize("bank", ["756", "748", "033"])
def test_lowercase_or_invalid_cnpj_is_rejected_atomically(bank):
    generators = {"756": pagfor.SicoobPagForGenerator, "748": pagfor.SicrediPagForGenerator,
                  "033": pagfor.SantanderPagForGenerator}
    payment_file = remittance(bank)
    payment_file = replace(payment_file, company=replace(payment_file.company, tax_id=CNPJ.lower()))
    options = {"account_layout": "current_089_045"} if bank == "748" else {}
    result = generators[bank]().generate(payment_file, **options)
    assert result.content is None and result.errors[0].field == "tax_id"


@pytest.mark.parametrize("banking", [False, True])
def test_sicredi_current_pix_accepts_alphanumeric_beneficiary(banking):
    payment_file = remittance("748")
    beneficiary = payment_file.payments[0].beneficiary
    if banking:
        beneficiary = replace(beneficiary, bank_account=replace(beneficiary.bank_account, account_type="01"))
    pix = pagfor.PixTransferPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), "PIX-1",
                                    None if banking else CNPJ, ispb="12345678" if banking else None)
    result = pagfor.SicrediPagForGenerator().generate(replace(payment_file, payments=(pix,)),
                                                      account_layout="current_089_045")
    assert not result.errors
    b = result.content.decode("ascii").splitlines()[3]
    assert b[14:16] == ("05" if banking else "03") and b[17:32] == "2" + CNPJ
    if banking:
        assert b[67:81] == CNPJ


def test_sicoob_returns_keep_alphanumeric_documents_for_manual_review():
    beneficiary = sicoob_return.b((18, "2" + CNPJ))
    item = sicoob_return.payment(sicoob_return.a(), beneficiary)
    assert item.beneficiary_document == CNPJ and not item.is_settled
    origin = "2" + CNPJ + sicoob_return.ORIGIN[15:]
    lot = sicoob_return.batch(sicoob_return.a(), sicoob_return.b(), header=((18, origin),))
    source = sicoob_return.contents(lot, header=((18, origin),))
    assert not pagfor.parse_sicoob_account_return(source, production=True).batches[0].payments[0].is_settled


def test_sicredi_returns_keep_alphanumeric_documents_for_manual_review():
    source = sicredi_return.return_file(sicredi_return.batch(sicredi_return.a(), sicredi_return.b(document="2" + CNPJ),
                                                            sicredi_return.z()))
    payment = pagfor.parse_sicredi_account_return(source, production=True).batches[0].payments[0]
    assert payment.beneficiary_document == CNPJ and not payment.is_settled


def test_santander_returns_keep_alphanumeric_documents_for_manual_review():
    b = record((1, "0330001300002B"), (18, "2" + CNPJ))
    source = santander_return.make_file(santander_return.make_batch(santander_return.detail(), b))
    payment = pagfor.parse_santander_account_return(source, production=True).batches[0].payments[0]
    assert payment.beneficiary_document == CNPJ and not payment.is_settled


@pytest.mark.parametrize("bank", ["756", "748", "033"])
def test_j52_writes_alphanumeric_parties_for_boleto(bank):
    generators = {"756": pagfor.SicoobPagForGenerator, "748": pagfor.SicrediPagForGenerator,
                  "033": pagfor.SantanderPagForGenerator}
    party = pagfor.IdentifiedParty("Empresa", CNPJ)
    payment = pagfor.BoletoPayment(
        barcode=barcode(bank), beneficiary_name="Empresa", due_date=date(2026, 12, 18),
        title_amount=Decimal("123.45"), discount=Decimal("0"), addition=Decimal("0"),
        payment_date=date(2026, 12, 15), payment_amount=Decimal("123.45"), payer_reference="NF-1",
        our_number="", payer=party, beneficiary=party, sacador_avalista=party,
    )
    options = {"boleto_layout": "current_089_040"} if bank == "748" else {}
    result = generators[bank]().generate(replace(remittance(bank), payments=(payment,)), **options)
    assert not result.errors
    j52 = result.content.decode("ascii").splitlines()[3]
    assert j52[19:35] == j52[75:91] == j52[131:147] == "20" + CNPJ


def test_sicoob_boleto_alphanumeric_beneficiary_is_manual():
    j52 = sicoob_boleto_return.j52((76, "20" + CNPJ + "LOJA DO SUL"))
    item = sicoob_boleto_return.parse(sicoob_boleto_return.batch(
        sicoob_boleto_return.j(), j52, sicoob_return.z())).batches[0].payments[0]
    assert item.j52.beneficiary.registration_number == "0" + CNPJ and not item.is_settled


def test_sicredi_boleto_alphanumeric_beneficiary_is_manual():
    j52 = sicredi_boleto_return.j52((76, "20" + CNPJ + "LOJA DO SUL"))
    item = sicredi_boleto_return.parse(sicredi_boleto_return.batch(
        sicredi_boleto_return.j(), j52, sicredi_return.z())).batches[0].payments[0]
    assert item.j52.beneficiary.registration_number == "0" + CNPJ and not item.is_settled


def test_santander_boleto_alphanumeric_beneficiary_is_manual():
    j52 = santander_boleto_return.j52((76, "20" + CNPJ + "LOJA DO SUL"))
    item = santander_boleto_return.read(santander_boleto_return.j(), j52, santander_boleto_return.z())
    assert item.j52.beneficiary.registration_number == "0" + CNPJ and not item.is_settled


@pytest.mark.parametrize("bank", ["756", "748", "033"])
def test_alphanumeric_company_keeps_concession_return_for_manual_review(bank):
    if bank == "756":
        content = sicoob_return.contents(sicoob_concession.batch(sicoob_concession.o(), sicoob_return.z(seq=2)))
        reader = pagfor.parse_sicoob_concession_return
    elif bank == "748":
        content = sicredi_return.return_file(sicredi_concession.batch(sicredi_concession.o(), sicredi_return.z(sequence=2)))
        reader = pagfor.parse_sicredi_concession_return
    else:
        content = santander_boleto_return.content(santander_concession.batch(santander_concession.o(),
                                                                            santander_boleto_return.z(seq=2)))
        reader = pagfor.parse_santander_concession_return
    assert reader(content, production=True).batches[0].payments[0].is_settled
    rows = content.splitlines()
    for index in (0, 1):
        rows[index] = rows[index][:18] + CNPJ.encode("ascii") + rows[index][32:]
    payment = reader(b"\r\n".join(rows) + b"\r\n", production=True).batches[0].payments[0]
    assert not payment.is_settled


@pytest.mark.parametrize("reader", [pagfor.parse_santander_account_return, pagfor.parse_santander_return])
def test_santander_optional_identification_requires_real_beneficiary_document(reader):
    absent = santander_return.make_file(santander_return.make_batch(santander_return.detail()))
    assert reader(absent, production=True).batches[0].payments[0].is_settled
    assert not reader(absent, production=True, require_identification=True).batches[0].payments[0].is_settled
    for kind, document, settled in [("0", "0" * 14, False), ("1", "00012345678909", True),
                                     ("1", CNPJ, False), ("2", CNPJ, False)]:
        b = record((1, "0330001300002B"), (18, kind + document))
        content = santander_return.make_file(santander_return.make_batch(santander_return.detail(), b))
        assert reader(content, production=True, require_identification=True).batches[0].payments[0].is_settled is settled
    with pytest.raises(TypeError):
        reader(absent, require_identification="sim")


@pytest.mark.parametrize("reader", [pagfor.parse_santander_boleto_return, pagfor.parse_santander_return])
def test_santander_optional_identification_requires_j52_payer(reader):
    no_payer = santander_boleto_return.j52((20, " " * 56), (92, " " * 40))
    content = santander_boleto_return.content(santander_boleto_return.batch(
        santander_boleto_return.j(), no_payer, santander_boleto_return.z()))
    assert reader(content, production=True).batches[0].payments[0].is_settled
    assert not reader(content, production=True, require_identification=True).batches[0].payments[0].is_settled
    complete = santander_boleto_return.content(santander_boleto_return.batch(
        santander_boleto_return.j(), santander_boleto_return.j52(), santander_boleto_return.z()))
    assert reader(complete, production=True, require_identification=True).batches[0].payments[0].is_settled
