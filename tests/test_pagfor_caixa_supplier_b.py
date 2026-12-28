from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from pagfor import (
    AcbrSupplierSegmentB, AcbrSupplierSegmentBPayment, CaixaPagForConfig, CaixaPagForGenerator,
    CaixaRetentionPayment, PostalAddress,
)
from test_pagfor_caixa import generate, remittance, retention
from test_pagfor_caixa_account_return import a, b, c_retention, change, read


@pytest.fixture
def rich(remittance):
    payment = remittance.payments[0]
    address = PostalAddress("Rua Um", "42", "Sao Paulo", "01001000", "SP", "Sala 1", "Centro")
    return AcbrSupplierSegmentB(payment.beneficiary.tax_id, address, date(2026, 12, 18),
                                Decimal("20"), Decimal("1.50"), Decimal("0.25"), Decimal("0.10"),
                                Decimal("0.05"), "NF-42")


def test_caixa_b_rico_com_retencao_e_proximo_pagamento(remittance, retention, rich):
    payment = remittance.payments[0]
    wrapped = AcbrSupplierSegmentBPayment(payment, (rich, replace(rich, document_code="NF-43")))
    payments = (CaixaRetentionPayment(wrapped, (retention,)), replace(payment, reference="29", amount=Decimal("1")))
    result = generate(replace(remittance, payments=payments))
    assert not result.errors, result.errors
    rows = result.content.decode("ascii").splitlines()
    assert [row[8:14] for row in rows[2:-2]] == ["00001A", "00002B", "00003B", "00004C", "00005A", "00006B"]
    first = rows[3]
    assert first[17:32] == "1" + payment.beneficiary.tax_id.zfill(14)
    assert first[32:127] == ("RUA UM".ljust(30) + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
                             + "SAO PAULO".ljust(20) + "01001000SP")
    assert first[127:210] == ("18122026" + "000000000002000" + "000000000000150" + "000000000000025"
                              + "000000000000010" + "000000000000005")
    assert first[210:240] == "NF-42".ljust(15) + " " * 15
    assert rows[-2][17:41] == "000008000000000000012445"


@pytest.mark.parametrize("case,field", [("empty", "segments_b"), ("wrong_id", "tax_id"),
                                        ("ispb", "ispb"), ("notice", "beneficiary_notice"),
                                        ("unit", "government_unit_code")])
def test_caixa_b_rico_rejeita_campos_incompativeis(remittance, rich, case, field):
    changes = {"wrong_id": {"tax_id": "12345678000195"}, "ispb": {"ispb": "12345678"},
               "notice": {"beneficiary_notice": "1"}, "unit": {"government_unit_code": 1}}
    segments = () if case == "empty" else (replace(rich, **changes[case]),)
    result = generate(replace(remittance, payments=(AcbrSupplierSegmentBPayment(remittance.payments[0], segments),)))
    assert result.content is None and result.errors[0].field == field


def test_caixa_retorno_b_rico_ou_repetido_exige_conferencia():
    first, second = b(), b(sequence=3)
    item = read(a(), first, second)
    assert item.raw_b_complements == (first.decode("latin-1"), second.decode("latin-1"))
    assert not item.is_settled
    item = read(a(), first, second, c_retention(sequence=4))
    assert len(item.raw_b_complements) == 2 and len(item.retentions) == 1 and not item.is_settled
    address = change(first, 33, "RUA UM")
    item = read(a(), address)
    assert item.raw_b_complements == (address.decode("latin-1"),)
    assert not item.is_settled


def test_caixa_exclusao_rejeita_b_rico(remittance, rich):
    wrapped = AcbrSupplierSegmentBPayment(remittance.payments[0], (rich,))
    result = CaixaPagForGenerator(CaixaPagForConfig("07", "T")).generate_account_cancellation(
        replace(remittance, payments=(wrapped,)), original_agreement_code="001234010098", last_file_sequence=6,
    )
    assert result.content is None and result.errors[0].field == "payments"
