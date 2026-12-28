"""Composição de lotes Safra a partir dos geradores unitários existentes."""

from dataclasses import replace

import pagfor
from test_pagfor_acbr_federal_taxes import _gps
from test_pagfor_safra import boleto, payment, payroll_payment, payroll_remittance, remittance


def _renumber(rows, number):
    return [row[:3] + f"{number:04d}" + row[7:] for row in rows]


def test_supplier_batches_preserve_account_boleto_and_optional_tax():
    generator = pagfor.SafraPagForGenerator()
    batches = (remittance(payment()), remittance(boleto()), remittance(_gps()))
    options = ({}, {"dda": True}, {"tax_profile": "acbr_compatibility"})
    originals = [generator.generate(batch, **option) for batch, option in zip(batches, options)]
    assert all(not result.errors for result in originals)

    result = generator.generate_batches(batches, batch_options=options)

    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    originals = [result.content.decode("ascii").splitlines() for result in originals]
    assert rows[0] == originals[0][0]
    assert rows[1:-1] == sum((_renumber(original[1:-1], n) for n, original in enumerate(originals, 1)), [])
    assert rows[-1][17:29] == f"{len(batches):06d}{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)


def test_single_supplier_and_payroll_batches_preserve_original_file():
    generator = pagfor.SafraPagForGenerator()
    supplier = remittance(payment())
    payroll = payroll_remittance(payroll_payment())
    assert generator.generate_batches((supplier,)).content == generator.generate(supplier).content
    result = generator.generate_batches((payroll,), batch_options=({"operation": "payroll"},))
    assert result.content == generator.generate_payroll(payroll).content
    assert result.content.endswith(b"\r\n\x1a")


def test_two_payroll_batches_preserve_physical_records_and_eof():
    generator = pagfor.SafraPagForGenerator()
    first = payroll_remittance(payroll_payment())
    employee = payroll_payment()
    second = replace(first, payments=(replace(employee, payment=replace(employee.payment, reference="FOLHA-2")),))
    originals = [generator.generate_payroll(value).content[:-1].decode("ascii").splitlines() for value in (first, second)]
    result = generator.generate_batches((first, second), batch_options=({"operation": "payroll"},) * 2)
    assert not result.errors and result.content.endswith(b"\r\n\x1a")
    rows = result.content[:-1].decode("ascii").splitlines()
    assert rows[1:-1] == _renumber(originals[0][1:-1], 1) + _renumber(originals[1][1:-1], 2)
    assert rows[-1][17:29] == f"000002{len(rows):06d}"


def test_rejects_invalid_later_batch_atomically_and_inconsistent_context():
    generator = pagfor.SafraPagForGenerator()
    supplier = remittance(payment())
    invalid = remittance(replace(payment(), amount=0))
    result = generator.generate_batches((supplier, invalid))
    assert result.content is None and result.errors
    different = replace(supplier, sequence=supplier.sequence + 1)
    result = generator.generate_batches((supplier, different))
    assert result.content is None and result.errors[0].field == "sequence"


def test_rejects_incompatible_payroll_header_and_bad_batch_options():
    generator = pagfor.SafraPagForGenerator()
    payroll = payroll_remittance(payroll_payment())
    supplier = remittance(payment())
    supplier = replace(supplier, company=replace(payroll.company, bank_account=replace(
        payroll.company.bank_account, account_type="27")))
    payroll = replace(payroll, company=supplier.company)
    result = generator.generate_batches((supplier, payroll), batch_options=({}, {"operation": "payroll"}))
    assert result.content is None and result.errors[0].field == "remittances"
    for options in (({},), ({}, {"unknown": True}), ({}, {"operation": "payroll", "dda": True})):
        result = generator.generate_batches((supplier, supplier), batch_options=options)
        assert result.content is None and result.errors[0].field == "batch_options"
