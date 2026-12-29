"""CNPJ alfanumérico em tributos federais Itaú conforme writer ACBr."""

from dataclasses import replace
from datetime import datetime

import pytest

from pagfor import BankAccount, Company, ItauPagForGenerator, ItauScheduleInstruction, ItauTaxSegmentBPayment, PaymentRemittance, parse_itau_tax_return
from test_pagfor_itau_tributos import GPS, DARF, SIMPLES, GARE, CNPJ, DUE, tax_segment_b
from test_pagfor_itau_boleto_tax_return import GPS as GPS_RETURN, batch, change, darf, file, z


ALPHA = "12ABC34501DE35"
COMPANY = Company("Empresa", CNPJ, BankAccount("341", "1234", " ", "67891", "2"), "")


def remittance(payment):
    return PaymentRemittance(COMPANY, 1, datetime(2026, 12, 1), (payment,))


@pytest.mark.parametrize("guide,field,location", [
    (replace(GPS, revenue_code="2003", contributor_type="CNPJ", contributor_id=CNPJ), "contributor_id", slice(29, 43)),
    (replace(DARF, taxpayer_tax_id=CNPJ), "taxpayer_tax_id", slice(24, 38)),
    (replace(SIMPLES, due_date=DUE), "taxpayer_tax_id", slice(24, 38)),
])
def test_numeric_unchanged_and_alpha_preserved(guide, field, location):
    generator = ItauPagForGenerator()
    numeric = remittance(guide)
    default = generator.generate(numeric)
    compatible = generator.generate(numeric, tax_profile="acbr_compatibility")
    assert not default.errors and compatible.content == default.content

    alpha = remittance(replace(guide, **{field: ALPHA}))
    assert generator.generate(alpha).errors
    result = generator.generate(alpha, tax_profile="acbr_compatibility")
    assert not result.errors
    assert result.content.splitlines()[2][location] == ALPHA.encode("ascii")
    multi = generator.generate_batches((alpha,), tax_profile="acbr_compatibility")
    assert multi.content == result.content


def test_gps_rejects_cpf_for_cnpj_revenue():
    guide = replace(GPS, revenue_code="2003", contributor_type="CNPJ", contributor_id="12345678901")
    result = ItauPagForGenerator().generate(remittance(guide), tax_profile="acbr_compatibility")
    assert result.content is None and result.errors[0].field == "contributor_id"


def test_maintenance_uses_bank_number_and_is_unchanged_by_profile():
    command = ItauScheduleInstruction("16", "NUMERO-123", "cancel")
    generator = ItauPagForGenerator()
    default = generator.generate(remittance(command))
    compatible = generator.generate(remittance(command), tax_profile="acbr_compatibility")
    assert not default.errors and compatible.content == default.content


def test_optional_tax_segment_b_accepts_alpha_only_for_federal_guides():
    segment = tax_segment_b(tax_id=ALPHA)
    federal = ItauTaxSegmentBPayment(replace(DARF, taxpayer_tax_id=ALPHA), (segment,))
    generator = ItauPagForGenerator()
    result = generator.generate(remittance(federal), tax_profile="acbr_compatibility")
    assert not result.errors
    assert result.content.splitlines()[3][17:32] == b"2" + ALPHA.encode("ascii")
    non_federal = ItauTaxSegmentBPayment(GARE, (segment,))
    assert generator.generate(remittance(non_federal), tax_profile="acbr_compatibility").errors


@pytest.mark.parametrize("form,row,totals", [
    ("17", change(GPS_RETURN, 30, ALPHA), (12000, 200, 145, 12345)),
    ("16", change(darf(), 24, "2" + ALPHA), (12000, 0, 345, 12345)),
    ("18", change(darf("03"), 24, "2" + ALPHA), (12000, 0, 345, 12345)),
])
def test_alpha_return_is_preserved_without_automatic_settlement(form, row, totals):
    returned = parse_itau_tax_return(file(batch(row, z(), form=form, totals=totals)), production=True)
    payment, = returned.batches[0].payments
    assert payment.taxpayer_document == ALPHA and not payment.is_settled
