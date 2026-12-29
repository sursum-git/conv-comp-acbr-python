from dataclasses import replace
from datetime import timedelta

import pytest

from pagfor import Beneficiary, ItauPagForGenerator, ItauPayrollPayment, PostalAddress
from test_pagfor_cnab240_multilot import _itau_account, _itau_pix, _itau_remittance, _renumber


def group_remittances():
    payroll = _itau_remittance((ItauPayrollPayment(_itau_account("FOLHA-A")),))
    company_a = replace(payroll.company, name="FILIAL A", tax_id="12345678000195")
    company_b = replace(
        payroll.company,
        name="FILIAL B",
        tax_id="98765432000198",
        bank_account=replace(payroll.company.bank_account, account_number="78902"),
    )
    parent = replace(
        payroll.company,
        name="MATRIZ",
        tax_id="11122233000181",
        bank_account=replace(payroll.company.bank_account, account_number="78903"),
    )
    payroll = replace(payroll, company=company_a)
    payment = _itau_account("FORNECEDOR-B")
    payment = replace(payment, beneficiary=Beneficiary(
        "FILIAL B", company_b.tax_id, payment.beneficiary.bank_account,
    ))
    supplier = replace(_itau_remittance((payment,)), company=company_b)
    return parent, payroll, supplier


def test_itau_group_file_preserves_parent_and_each_debiting_company():
    parent, payroll, supplier = group_remittances()
    generator = ItauPagForGenerator()
    address = PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    result = generator.generate_batches((payroll, supplier), file_company=parent, batch_addresses=(address, None))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()

    parent_file = generator.generate(replace(payroll, company=parent)).content.decode("ascii").splitlines()
    first_file = generator.generate(payroll, batch_address=address).content.decode("ascii").splitlines()
    second_file = generator.generate(supplier).content.decode("ascii").splitlines()
    assert rows[0] == parent_file[0]
    assert rows[0][17:32] == "2" + parent.tax_id
    assert rows[1:-1] == _renumber(first_file[1:-1], 1) + _renumber(second_file[1:-1], 2)
    assert rows[1][17:32] == "2" + payroll.company.tax_id
    second_batch = 1 + len(first_file[1:-1])
    assert rows[second_batch][17:32] == "2" + supplier.company.tax_id
    # Mesmo titular é calculado pela empresa debitada do lote, não pela matriz do arquivo.
    assert rows[second_batch][11:13] == "06"
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)


def test_itau_distinct_companies_require_explicit_file_company():
    _, payroll, supplier = group_remittances()
    result = ItauPagForGenerator().generate_batches((payroll, supplier))
    assert result.content is None
    assert result.errors[0].field == "company"


@pytest.mark.parametrize("change,field", [
    ({"sequence": 10}, "sequence"),
    ({"generated_at": timedelta(minutes=1)}, "generated_at"),
])
def test_itau_group_rejects_mismatched_file_context(change, field):
    parent, payroll, supplier = group_remittances()
    change = dict(change)
    if field == "generated_at":
        change[field] = supplier.generated_at + change[field]
    result = ItauPagForGenerator().generate_batches((payroll, replace(supplier, **change)), file_company=parent)
    assert result.content is None
    assert result.errors[0].field == field


def test_itau_group_rejects_invalid_later_batch_atomically():
    parent, payroll, supplier = group_remittances()
    invalid_payment = replace(supplier.payments[0], amount=-supplier.payments[0].amount)
    result = ItauPagForGenerator().generate_batches(
        (payroll, replace(supplier, payments=(invalid_payment,))), file_company=parent,
    )
    assert result.content is None
    assert result.errors[0].field == "amount"
    assert result.errors[0].reference == "FORNECEDOR-B"


def test_itau_group_rejects_parent_from_other_bank():
    parent, payroll, supplier = group_remittances()
    invalid_parent = replace(parent, bank_account=replace(parent.bank_account, bank_code="001"))
    result = ItauPagForGenerator().generate_batches((payroll, supplier), file_company=invalid_parent)
    assert result.content is None
    assert result.errors[0].field == "bank_code"


@pytest.mark.parametrize(("changes", "field"), [
    ({"account_type": "02"}, "account_type"),
    ({"account_type": "03"}, "account_type"),
    ({"payment_account_number": "12345678901234567890"}, "payment_account_number"),
])
def test_itau_group_rejects_unrepresented_origin_in_parent_and_batches(changes, field):
    parent, payroll, supplier = group_remittances()
    generator = ItauPagForGenerator()
    invalid_parent = replace(parent, bank_account=replace(parent.bank_account, **changes))
    invalid_payroll = replace(payroll, company=replace(
        payroll.company, bank_account=replace(payroll.company.bank_account, **changes),
    ))
    invalid_supplier = replace(supplier, company=replace(
        supplier.company, bank_account=replace(supplier.company.bank_account, **changes),
    ))
    for layout in ("080", "081"):
        results = (
            generator.generate(invalid_payroll, file_layout=layout),
            generator.generate_batches((payroll, supplier), file_company=invalid_parent, file_layout=layout),
            generator.generate_batches((invalid_payroll, supplier), file_company=parent, file_layout=layout),
            generator.generate_batches((payroll, invalid_supplier), file_company=parent, file_layout=layout),
            generator.generate(replace(invalid_supplier, payments=(_itau_pix(),)), file_layout=layout),
        )
        assert all(result.content is None and result.errors[0].field == field for result in results)


def test_itau_group_accepts_explicit_checking_origin():
    parent, payroll, supplier = group_remittances()
    def current(company):
        return replace(company, bank_account=replace(company.bank_account, account_type="01"))
    result = ItauPagForGenerator().generate_batches(
        (replace(payroll, company=current(payroll.company)), replace(supplier, company=current(supplier.company))),
        file_company=current(parent),
    )
    assert not result.errors


def test_itau_group_alphanumeric_parent_obeys_each_batch_profile():
    parent, payroll, supplier = group_remittances()
    parent = replace(parent, tax_id="12ABC34501DE35")
    first_account = replace(payroll, payments=(_itau_account("CONTA-A"),))
    generator = ItauPagForGenerator()
    result = generator.generate_batches((first_account, supplier), file_company=parent)
    assert not result.errors
    assert result.content.splitlines()[0][17:32] == b"212ABC34501DE35"

    incompatible = generator.generate_batches((first_account, payroll), file_company=parent)
    assert incompatible.content is None
    assert incompatible.errors[0].field == "tax_id"


def test_itau_group_does_not_mix_pix_and_non_pix():
    parent, payroll, supplier = group_remittances()
    pix = replace(supplier, payments=(_itau_pix(),))
    result = ItauPagForGenerator().generate_batches((payroll, pix), file_company=parent)
    assert result.content is None
    assert result.errors[0].field == "remittances"
