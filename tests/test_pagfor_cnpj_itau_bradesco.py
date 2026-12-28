from dataclasses import replace

import pytest
import pagfor

from pagfor import (
    BradescoPagForGenerator, IdentifiedParty, ItauAccountSegmentBPayment, ItauPagForGenerator,
    PostalAddress, parse_bradesco_account_return, parse_bradesco_boleto_return,
    parse_itau_account_return, parse_itau_boleto_return,
)
from test_pagfor_itau import boleto as itau_boleto, remittance as itau_remittance
from test_pagfor_bradesco import boleto as bradesco_boleto, remittance as bradesco_remittance
from test_pagfor_itau_account_return import a as itau_a, change as itau_change, file as itau_file, lot as itau_lot
from test_pagfor_bradesco_account_return import a as bradesco_a, b as bradesco_b, batch as bradesco_batch
from test_pagfor_bradesco_account_return import change as bradesco_change, content as bradesco_content
from test_pagfor_itau_boleto_tax_return import batch as itau_boleto_batch, j as itau_j, j52 as itau_j52, z as itau_z
from test_pagfor_bradesco_boleto_return import batch as bradesco_boleto_batch, contents as bradesco_boleto_contents
from test_pagfor_bradesco_boleto_return import j as bradesco_j, j52 as bradesco_j52, z as bradesco_z


ALPHA_CNPJ = "12ABC34501DE35"


@pytest.mark.parametrize("bank", ["itau", "bradesco"])
def test_account_alphanumeric_company_and_beneficiary_and_ted_same_owner(request, bank):
    remittance = request.getfixturevalue(bank + "_remittance")
    payment = remittance.payments[0]
    other_bank = "237" if bank == "itau" else "341"
    account = replace(payment.beneficiary.bank_account, bank_code=other_bank)
    beneficiary = replace(payment.beneficiary, tax_id=ALPHA_CNPJ, bank_account=account)
    payment = replace(payment, beneficiary=beneficiary, transfer_method="TED", transfer_code="00010",
                      clearing_house_code="000" if bank == "itau" else "018")
    remittance = replace(remittance, company=replace(remittance.company, tax_id=ALPHA_CNPJ), payments=(payment,))
    generator = ItauPagForGenerator() if bank == "itau" else BradescoPagForGenerator()
    result = generator.generate(remittance)
    assert result.errors == ()
    header, batch, a, b, *_ = result.content.splitlines()
    assert header[17:32] == batch[17:32] == ("2" + ALPHA_CNPJ).encode()
    assert batch[11:13] == b"43"
    assert b[17:32] == ("2" + ALPHA_CNPJ).encode()
    if bank == "itau":
        assert a[203:217] == ALPHA_CNPJ.encode()


def test_itau_detailed_account_b_writes_alphanumeric_document(itau_remittance):
    payment = itau_remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id=ALPHA_CNPJ))
    address = PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP")
    remittance = replace(itau_remittance, payments=(ItauAccountSegmentBPayment(payment, address),))
    result = ItauPagForGenerator().generate(remittance)
    assert result.errors == ()
    assert result.content.splitlines()[3][17:32] == ("2" + ALPHA_CNPJ).encode()


@pytest.mark.parametrize("bank", ["itau", "bradesco"])
def test_conventional_boleto_j52_writes_alphanumeric_parties(request, bank):
    remittance = request.getfixturevalue(bank + "_remittance")
    boleto = request.getfixturevalue(bank + "_boleto")
    boleto = replace(boleto, payer=IdentifiedParty("Pagador", ALPHA_CNPJ),
                     beneficiary=IdentifiedParty("Beneficiario", ALPHA_CNPJ),
                     sacador_avalista=IdentifiedParty("Avalista", ALPHA_CNPJ))
    remittance = replace(remittance, company=replace(remittance.company, tax_id=ALPHA_CNPJ), payments=(boleto,))
    generator = ItauPagForGenerator() if bank == "itau" else BradescoPagForGenerator()
    result = generator.generate(remittance)
    assert result.errors == ()
    header, _, _, j52, *_ = result.content.splitlines()
    assert header[17:32] == ("2" + ALPHA_CNPJ).encode()
    for start in (19, 75, 131):
        assert j52[start:start + 16] == ("20" + ALPHA_CNPJ).encode()


def test_itau_alphanumeric_return_requires_manual_review_even_without_b():
    original = itau_file(itau_lot(itau_a()))
    assert parse_itau_account_return(original, production=True).batches[0].payments[0].is_settled
    changed = itau_change(itau_a(), 204, ALPHA_CNPJ)
    result = parse_itau_account_return(itau_file(itau_lot(changed)), production=True)
    assert result.batches[0].payments[0].registration_number == ALPHA_CNPJ
    assert not result.batches[0].payments[0].is_settled


def test_bradesco_alphanumeric_b_return_requires_manual_review():
    result = parse_bradesco_account_return(
        bradesco_content(bradesco_batch(bradesco_a(), bradesco_b(doc="2" + ALPHA_CNPJ))), production=True,
    )
    payment = result.batches[0].payments[0]
    assert payment.beneficiary_document == ALPHA_CNPJ and not payment.is_settled


def test_itau_alphanumeric_origin_return_requires_manual_review():
    lot = itau_lot(itau_a())
    lot[0] = itau_change(lot[0], 19, ALPHA_CNPJ)
    rows = itau_file(lot).splitlines()
    rows[0] = itau_change(rows[0], 19, ALPHA_CNPJ)
    result = parse_itau_account_return(b"\r\n".join(rows) + b"\r\n", production=True)
    assert result.batches[0].company_tax_id == ALPHA_CNPJ
    assert not result.batches[0].payments[0].is_settled


def test_bradesco_alphanumeric_origin_return_requires_manual_review():
    lot = list(bradesco_batch(bradesco_a(), bradesco_b()))
    lot[0] = bradesco_change(lot[0], 19, ALPHA_CNPJ)
    rows = bradesco_content(lot).splitlines()
    rows[0] = bradesco_change(rows[0], 19, ALPHA_CNPJ)
    result = parse_bradesco_account_return(b"\r\n".join(rows) + b"\r\n", production=True)
    assert result.batches[0].company_tax_id == ALPHA_CNPJ
    assert not result.batches[0].payments[0].is_settled


def test_itau_alphanumeric_j52_remains_manual():
    supplement = itau_change(itau_j52(), 76, "20" + ALPHA_CNPJ)
    result = parse_itau_boleto_return(
        itau_file(itau_boleto_batch(itau_j(), supplement, itau_z())), production=True,
    )
    payment = result.batches[0].payments[0]
    assert payment.j52.beneficiary.registration_number == "0" + ALPHA_CNPJ
    assert not payment.is_settled


def test_bradesco_alphanumeric_j52_remains_manual():
    supplement = bradesco_j52(beneficiary="20" + ALPHA_CNPJ + "Loja do Sul")
    result = parse_bradesco_boleto_return(
        bradesco_boleto_contents(bradesco_boleto_batch(bradesco_j(), supplement, bradesco_z(3))),
        production=True,
    )
    payment = result.batches[0].payments[0]
    assert payment.j52.beneficiary.registration_number == "0" + ALPHA_CNPJ
    assert not payment.is_settled


@pytest.mark.parametrize("bank", ["itau", "bradesco"])
def test_invalid_alphanumeric_beneficiary_returns_diagnostic(request, bank):
    remittance = request.getfixturevalue(bank + "_remittance")
    payment = remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="12ABC34501DE3X"))
    generator = ItauPagForGenerator() if bank == "itau" else BradescoPagForGenerator()
    result = generator.generate(replace(remittance, payments=(payment,)))
    assert result.content is None and result.errors[0].field == "tax_id"
@pytest.mark.parametrize("reader", [pagfor.parse_bradesco_account_return, pagfor.parse_bradesco_return])
def test_bradesco_optional_b_requirement_for_settlement(reader):
    from test_pagfor_bradesco_account_return import a, b, batch, content, z

    missing_b = content(batch(a(), z()))
    valid_b = content(batch(a(), b(), z(3)))
    alpha_b = content(batch(a(), b(doc="212ABC34501DE35"), z(3)))
    def settled(data, **kwargs):
        return reader(data, production=True, **kwargs).batches[0].payments[0].is_settled

    assert settled(missing_b)
    assert not settled(missing_b, require_identification=True)
    assert settled(valid_b, require_identification=True)
    assert not settled(alpha_b, require_identification=True)
    with pytest.raises(TypeError):
        reader(missing_b, require_identification="sim")


@pytest.mark.parametrize("reader", [pagfor.parse_itau_account_return, pagfor.parse_itau_return])
def test_itau_account_optional_identification(reader):
    from test_pagfor_itau_account_return import b

    without_a_document = itau_change(itau_a(), 204, "0" * 14)
    def settled(*rows, **kwargs):
        return reader(itau_file(itau_lot(*rows)), production=True, **kwargs).batches[0].payments[0].is_settled

    assert settled(without_a_document)
    assert not settled(without_a_document, require_identification=True)
    assert settled(itau_a(), require_identification=True)
    assert settled(without_a_document, b(), require_identification=True)
    malformed_cpf_b = itau_change(b(), 18, "112345678901234")
    valid_cpf_b = itau_change(b(), 18, "100012345678901")
    assert settled(without_a_document, malformed_cpf_b)
    assert not settled(without_a_document, malformed_cpf_b, require_identification=True)
    assert settled(without_a_document, valid_cpf_b, require_identification=True)
    malformed_cpf_matches_a = itau_change(b(), 18, "112345678000195")
    assert settled(itau_a(), malformed_cpf_matches_a)
    assert not settled(itau_a(), malformed_cpf_matches_a, require_identification=True)
    assert not settled(itau_change(itau_a(), 204, ALPHA_CNPJ), require_identification=True)
    assert not settled(without_a_document, itau_change(b(), 19, ALPHA_CNPJ), require_identification=True)
    with pytest.raises(TypeError):
        reader(itau_file(itau_lot(itau_a())), require_identification="sim")


@pytest.mark.parametrize("reader", [pagfor.parse_itau_boleto_return, pagfor.parse_itau_return])
def test_itau_boleto_optional_payer_identification(reader):
    missing_payer = itau_change(itau_j52(), 20, "2" + "0" * 15)
    alpha_payer = itau_change(itau_j52(), 20, "20" + ALPHA_CNPJ)
    def settled(supplement, **kwargs):
        data = itau_file(itau_boleto_batch(itau_j(), supplement))
        return reader(data, production=True, **kwargs).batches[0].payments[0].is_settled

    assert settled(missing_payer)
    assert not settled(missing_payer, require_identification=True)
    assert settled(itau_j52(), require_identification=True)
    assert not settled(alpha_payer, require_identification=True)
