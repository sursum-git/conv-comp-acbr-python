from dataclasses import replace
from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_sicoob_account_return import a, b, batch, contents, pix_b
from test_pagfor_sicoob_supplier_b import sample
from test_pagfor_sicoob import pix


def test_g101_generator_handles_full_fields_multilot_and_nested_retention(sample):
    remittance, payment, segment = sample
    address = replace(segment.address, street="R" * 35, city="C" * 15)
    entry = pagfor.AcbrSupplierSegmentBPayment(payment, (replace(segment, address=address),))
    nested = pagfor.AcbrSupplierSegmentCPayment(entry, (pagfor.Cnab240Retention(income_tax=Decimal("1.23")),))
    remittance = replace(remittance, payments=(nested,))
    generator = pagfor.SicoobPagForGenerator()
    result = generator.generate(remittance, supplier_b_layout="sicoob_g101")
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    record = rows[3]
    assert record[32:67] == "R" * 35
    assert record[67:72] == "00042"
    assert record[72:87] == "SALA 1".ljust(15)
    assert record[87:102] == "CENTRO".ljust(15)
    assert record[102:117] == "C" * 15
    assert record[117:127] == "01001000SP"
    assert record[127:135] == "18122026"
    assert rows[4][13] == "C"
    combined = generator.generate_batches((remittance, remittance), supplier_b_layout="sicoob_g101")
    assert not combined.errors
    records = [row for row in combined.content.decode("ascii").splitlines() if row[7] == "3" and row[13] == "B"]
    assert len(records) == 2 and all(row[32:127] == record[32:127] for row in records)


def test_generator_keeps_acbr_default_and_rejects_g101_city_overflow(sample):
    remittance, payment, segment = sample
    generator = pagfor.SicoobPagForGenerator()
    remittance = replace(remittance, payments=(pagfor.AcbrSupplierSegmentBPayment(payment, (segment,)),))
    assert generator.generate(remittance).content == generator.generate(
        remittance, supplier_b_layout="acbr_compatibility").content
    too_long = replace(segment, address=replace(segment.address, city="C" * 16))
    invalid = replace(remittance, payments=(pagfor.AcbrSupplierSegmentBPayment(payment, (too_long,)),))
    result = generator.generate(invalid, supplier_b_layout="sicoob_g101")
    assert result.content is None and result.errors[0].field == "address.city"
    assert generator.generate(remittance, supplier_b_layout="unknown").errors[0].field == "supplier_b_layout"


def test_both_readers_require_explicit_layout_for_structured_address():
    address = ("R" * 35 + "00042" + "SALA 1".ljust(15) + "CENTRO".ljust(15)
               + "C" * 15 + "01001000SP")
    row = b((33, address), (128, "18122026" + "000000000002000"))
    file = contents(batch(a(), row))
    for reader in (pagfor.parse_sicoob_account_return, pagfor.parse_sicoob_return):
        raw_only = reader(file).batches[0].payments[0]
        assert raw_only.beneficiaries == () and raw_only.beneficiary_layout is None
        assert raw_only.raw_b_complement == row[14:].decode("latin-1")
        payment = reader(file, supplier_b_layout="sicoob_g101").batches[0].payments[0]
        beneficiary, = payment.beneficiaries
        assert payment.beneficiary_layout == "sicoob_g101"
        assert beneficiary.street == "R" * 35 and beneficiary.address_number == "00042"
        assert (beneficiary.address_complement, beneficiary.district, beneficiary.city) == ("SALA 1", "CENTRO", "C" * 15)
        assert (beneficiary.postal_code, beneficiary.state) == ("01001000", "SP")
        assert beneficiary.due_date == date(2026, 12, 18) and beneficiary.nominal_amount == Decimal("20.00")
        assert payment.raw_b_complement == row[14:].decode("latin-1")
        legacy = reader(file, supplier_b_layout="acbr_compatibility").batches[0].payments[0]
        assert legacy.beneficiary_layout == "acbr_compatibility" and legacy.beneficiaries[0].street == "R" * 30
        with pytest.raises(ValueError, match="supplier_b_layout"):
            reader(file, supplier_b_layout="unknown")


def test_g101_option_does_not_change_pix_or_payroll(sample, pix):
    remittance, payment, _ = sample
    generator = pagfor.SicoobPagForGenerator()
    assert generator.generate_payroll(remittance, payroll_name="FOLHA").content is not None
    pix_remittance = replace(remittance, payments=(pix,))
    assert generator.generate(pix_remittance).content == generator.generate(
        pix_remittance, supplier_b_layout="sicoob_g101").content
    neutral = generator.generate(remittance, supplier_b_layout="sicoob_g101")
    neutral_b = neutral.content.decode("ascii").splitlines()[3]
    assert neutral_b[32:67] == " " * 35 and neutral_b[67:72] == "00000"
    pix_file = contents(batch(a((18, "009756")), pix_b(), form="45"))
    payroll = contents(batch(a(), b(), service="30", header=((103, "FOLHA".ljust(40)),)))
    for file in (pix_file, payroll):
        item = pagfor.parse_sicoob_return(file, supplier_b_layout="acbr_compatibility").batches[0].payments[0]
        assert item.beneficiaries == () and item.beneficiary_layout is None
