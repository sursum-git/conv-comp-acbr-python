from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import contents
from test_pagfor_bb_account_return import account as bb_account, b as bb_b, batch as bb_batch
from test_pagfor_caixa_account_return import a as caixa_a, b as caixa_b, batch as caixa_batch, content as caixa_content, change
from test_pagfor_bb_boleto_tax_return import boleto as bb_j, j52 as bb_j52, lot as bb_j_lot
from test_pagfor_banco_do_brasil import boleto as bb_boleto
from test_pagfor_caixa_boleto_return import j as caixa_j, j52 as caixa_j52, batch as caixa_j_lot
from test_pagfor_caixa_concession_return import content as caixa_j_content, z as caixa_z


CNPJ = "12ABC34501DE35"


def remittance(bank):
    company = pagfor.Company("Empresa", CNPJ, pagfor.BankAccount(bank, "123", "4", "45678", "9"),
                             "23456" if bank == "001" else "001234010098")
    account = pagfor.BankAccount("237", "12", "3", "456", "7") if bank == "001" else pagfor.BankAccount("104", "12", "3", "456", "7")
    beneficiary = pagfor.Beneficiary("Favorecido", CNPJ, account)
    payment = pagfor.AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"),
                                    "28", "018" if bank == "001" else "000",
                                    "TED" if bank == "001" else None, "00010" if bank == "001" else None)
    return pagfor.PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), (payment,), bank == "104")


def test_bb_company_and_beneficiary_cnpj_are_serialized_in_account_and_cancellation():
    batch = remittance("001")
    payment = replace(batch.payments[0], bb_conventional_b=True)
    batch = replace(batch, payments=(payment,))
    generator = pagfor.PagForGenerator()
    for entry in (payment, pagfor.BBAccountScheduleCancellation(payment)):
        result = generator.generate(replace(batch, payments=(entry,)))
        assert not result.errors
        header, lot, _, b, *_ = result.content.splitlines()
        assert header[17:32] == lot[17:32] == b"2" + CNPJ.encode()
        assert b[17:32] == b"2" + CNPJ.encode()


def test_bb_alphanumeric_beneficiary_requires_b_to_prevent_silent_omission():
    result = pagfor.PagForGenerator().generate(remittance("001"))
    assert result.content is None and result.errors[0].field == "bb_conventional_b"


@pytest.mark.parametrize("mixed", ["pix_only", "pix_first", "pix_last"])
def test_bb_pix_boleto_requires_numeric_company_even_in_mixed_batch(bb_boleto, mixed):
    pix = replace(bb_boleto, pix_key="chave@example.com", pix_txid="TXID")
    payments = {"pix_only": (pix,), "pix_first": (pix, bb_boleto), "pix_last": (bb_boleto, pix)}[mixed]
    result = pagfor.PagForGenerator().generate(replace(remittance("001"), payments=payments))
    assert result.content is None and result.errors[0].field == "tax_id"


def test_bb_pix_boleto_rejects_alphanumeric_payer(bb_boleto):
    payment = replace(bb_boleto, pix_key="chave@example.com", pix_txid="TXID",
                      payer=pagfor.IdentifiedParty("Pagador", CNPJ))
    batch = remittance("001")
    batch = replace(batch, company=replace(batch.company, tax_id="12345678000195"), payments=(payment,))
    result = pagfor.PagForGenerator().generate(batch)
    assert result.content is None and result.errors[0].field == "payer.tax_id"


def test_caixa_company_and_beneficiary_cnpj_are_serialized_in_account_and_cancellation():
    batch = remittance("104")
    generator = pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T"))
    for result in (generator.generate(batch), generator.generate_account_cancellation(
        batch, original_agreement_code=batch.company.agreement_code, last_file_sequence=6
    )):
        assert not result.errors
        header, lot, _, b, *_ = result.content.splitlines()
        assert header[17:32] == lot[17:32] == b"2" + CNPJ.encode()
        assert b[17:32] == b"2" + CNPJ.encode()


def test_bb_return_keeps_alphanumeric_company_or_beneficiary_for_manual_review():
    original = contents(bb_batch(bb_account(), bb_b()), stage="PROCESSAMEN")
    assert pagfor.parse_bb_account_return(original).batches[0].payments[0].is_settled
    rows = original.split(b"\r\n")
    rows[0] = rows[0][:17] + b"2" + CNPJ.encode() + rows[0][32:]
    assert not pagfor.parse_bb_account_return(b"\r\n".join(rows)).batches[0].payments[0].is_settled
    rows = original.split(b"\r\n")
    rows[3] = rows[3][:17] + b"2" + CNPJ.encode() + rows[3][32:]
    payment = pagfor.parse_bb_account_return(b"\r\n".join(rows)).batches[0].payments[0]
    assert payment.registration_number == CNPJ and not payment.is_settled


def test_caixa_return_keeps_alphanumeric_company_or_beneficiary_for_manual_review():
    base = caixa_content(caixa_batch(caixa_a(), caixa_b()))
    assert pagfor.parse_caixa_account_return(base, production=True).batches[0].payments[0].is_settled
    rows = base.split(b"\r\n")
    rows[0] = change(rows[0], 18, "2" + CNPJ)
    rows[1] = change(rows[1], 18, "2" + CNPJ)
    payment = pagfor.parse_caixa_account_return(b"\r\n".join(rows), production=True).batches[0].payments[0]
    assert not payment.is_settled
    rows = base.split(b"\r\n")
    rows[3] = change(rows[3], 18, "2" + CNPJ)
    payment = pagfor.parse_caixa_account_return(b"\r\n".join(rows), production=True).batches[0].payments[0]
    assert payment.beneficiary_document == CNPJ and not payment.is_settled


@pytest.mark.parametrize("bank", ["001", "104"])
@pytest.mark.parametrize("cancel", [False, True])
def test_boleto_j52_serializes_alphanumeric_payer_beneficiary_and_guarantor(bank, cancel):
    batch = remittance(bank)
    party = pagfor.IdentifiedParty("Favorecido", CNPJ)
    boleto = pagfor.BoletoPayment(
        barcode="23793373700000001000500940144816060680935031", beneficiary_name="Favorecido",
        due_date=date(2026, 12, 20), title_amount=Decimal("100.00"), discount=Decimal("0"),
        addition=Decimal("0"), payment_date=date(2026, 12, 15), payment_amount=Decimal("100.00"),
        payer_reference="28", our_number="" if bank == "104" else "01",
        payer=party, beneficiary=party, sacador_avalista=party,
    )
    batch = replace(batch, payments=(boleto,))
    if bank == "001":
        result = pagfor.PagForGenerator().generate(batch, cancel_scheduled=cancel)
    else:
        generator = pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T"))
        result = generator.generate_boleto_cancellation(
            batch, original_agreement_code=batch.company.agreement_code, last_file_sequence=6,
        ) if cancel else generator.generate(batch)
    assert not result.errors
    header, lot, _, j52, *_ = result.content.splitlines()
    assert header[17:32] == lot[17:32] == b"2" + CNPJ.encode()
    expected = b"20" + CNPJ.encode()
    assert j52[19:35] == j52[75:91] == j52[131:147] == expected


def test_boleto_return_retains_alphanumeric_parties_for_manual_review():
    bb = bytearray(bb_j52())
    bb[19:35] = bb[75:91] = bb[131:147] = b"20" + CNPJ.encode()
    result = pagfor.parse_bb_boleto_return(contents(bb_j_lot(bb_j(), bytes(bb)), stage="PROCESSAMEN"))
    item = result.batches[0].payments[0]
    assert item.j52.payer.registration_number == item.j52.beneficiary.registration_number == "0" + CNPJ
    assert item.j52.sacador_avalista.registration_number == "0" + CNPJ and not item.is_settled
    beneficiary = "20" + CNPJ + "LOJA DO SUL".ljust(40)
    result = pagfor.parse_caixa_boleto_return(
        caixa_j_content(caixa_j_lot(caixa_j(), caixa_j52(beneficiary=beneficiary), caixa_z(3))), production=True,
    )
    item = result.batches[0].payments[0]
    assert item.j52.beneficiary.registration_number == "0" + CNPJ and not item.is_settled


@pytest.mark.parametrize("bad", ["12abc34501de35", "12ABC34501DE3X", "12ABC34501DE3"])
def test_invalid_alphanumeric_cnpj_is_not_silently_accepted(bad):
    batch = remittance("104")
    payment = replace(batch.payments[0], beneficiary=replace(batch.payments[0].beneficiary, tax_id=bad))
    result = pagfor.CaixaPagForGenerator(pagfor.CaixaPagForConfig("07", "T")).generate(
        replace(batch, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "tax_id"


@pytest.mark.parametrize("reader", [pagfor.parse_bb_account_return, pagfor.parse_bb_return])
@pytest.mark.parametrize("document,expected", [(None, False), (b"200123456000199", True),
                                               (b"200000000000000", False), (b"2" + CNPJ.encode(), False)])
def test_bb_account_optional_identification_requires_valid_numeric_document(reader, document, expected):
    detail = () if document is None else (bb_b()[:17] + document + bb_b()[32:],)
    data = contents(bb_batch(bb_account(), *detail), stage="PROCESSAMEN")
    result = reader(data, require_identification=True)
    assert result.batches[0].payments[0].is_settled is expected
    if document is None:
        assert reader(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("reader", [pagfor.parse_bb_boleto_return, pagfor.parse_bb_return])
@pytest.mark.parametrize("with_j52", [False, True])
def test_bb_boleto_optional_identification_requires_j52(reader, with_j52):
    data = contents(bb_j_lot(bb_j(), *((bb_j52(),) if with_j52 else ())), stage="PROCESSAMEN")
    assert reader(data, require_identification=True).batches[0].payments[0].is_settled is with_j52
    assert reader(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("reader,lot", [
    (pagfor.parse_bb_account_return, bb_batch(bb_account(), bb_b())),
    (pagfor.parse_bb_boleto_return, bb_j_lot(bb_j(), bb_j52())),
    (pagfor.parse_bb_return, bb_batch(bb_account(), bb_b())),
    (pagfor.parse_bb_return, bb_j_lot(bb_j(), bb_j52())),
])
def test_bb_alphanumeric_company_in_lot_remains_for_review(reader, lot):
    data = contents(lot, stage="PROCESSAMEN")
    assert reader(data).batches[0].payments[0].is_settled
    rows = data.split(b"\r\n")
    rows[1] = rows[1][:17] + b"2" + CNPJ.encode() + rows[1][32:]
    assert not reader(b"\r\n".join(rows)).batches[0].payments[0].is_settled
