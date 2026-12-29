from dataclasses import replace

import pagfor
import pytest

from test_pagfor_cresol import boleto, concession, remittance
from test_pagfor_cresol_return import _return_data


@pytest.mark.parametrize("kind", ["account", "boleto", "concession"])
def test_cresol_company_header_accepts_alphanumeric_cnpj(remittance, boleto, concession, kind):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    payment = {"account": remittance.payments[0], "boleto": boleto, "concession": concession}[kind]
    options = ({"concession_profile": "acbr_compatibility", "concession_service": "22",
                "concession_form": "11"} if kind == "concession" else {})
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, company=company, payments=(payment,)), **options)

    assert result.errors == ()
    header, batch, *_ = result.content.decode("ascii").splitlines()
    assert header[17:32] == batch[17:32] == "2" + company.tax_id


@pytest.mark.parametrize("rich", [False, True])
def test_cresol_b_transmits_alphanumeric_beneficiary_and_rich_b_warning(remittance, rich):
    payment = remittance.payments[0]
    beneficiary = replace(payment.beneficiary, tax_id="12ABC34501DE35")
    payment = replace(payment, beneficiary=beneficiary)
    if rich:
        address = pagfor.PostalAddress("Rua", "1", "Cidade", "12345678", "SP")
        segment = pagfor.AcbrSupplierSegmentB(beneficiary.tax_id, address)
        entry = pagfor.AcbrSupplierSegmentBPayment(payment, (segment,))
    else:
        entry = payment
    result = pagfor.CresolPagForGenerator().generate(replace(remittance, payments=(entry,)))

    assert result.errors == ()
    assert result.warnings == ()
    b = result.content.decode("ascii").splitlines()[3]
    assert b[17:32] == "2" + beneficiary.tax_id


def test_cresol_rich_b_reports_different_beneficiary_document(remittance):
    payment = remittance.payments[0]
    beneficiary = replace(payment.beneficiary, tax_id="12ABC34501DE35")
    payment = replace(payment, beneficiary=beneficiary)
    address = pagfor.PostalAddress("Rua", "1", "Cidade", "12345678", "SP")
    segment = pagfor.AcbrSupplierSegmentB("12DEF34501AB35", address)
    result = pagfor.CresolPagForGenerator().generate(
        replace(remittance, payments=(pagfor.AcbrSupplierSegmentBPayment(payment, (segment,)),))
    )

    assert result.errors == ()
    assert [warning.code for warning in result.warnings] == ["beneficiary_document_not_transmitted"]


def test_mixed_return_preserves_alphanumeric_documents_without_settling(remittance, boleto, concession):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    payment = remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="12DEF34501AB35"))
    batch = replace(remittance, company=company, payments=(payment,))

    returned = pagfor.parse_cresol_return(_return_data(batch, boleto, concession))

    assert returned.raw_header[18:32] == company.tax_id
    assert returned.batches[0].payments[0].beneficiaries[0].registration_number == payment.beneficiary.tax_id
    assert all(not entry.is_settled for lot in returned.batches for entry in lot.payments)
