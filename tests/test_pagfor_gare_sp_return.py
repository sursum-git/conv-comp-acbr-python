from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_caixa_tax_return import file as caixa_file, n4 as caixa_n4
from test_pagfor_santander_tax_return import batch as santander_batch, content as santander_content
from test_pagfor_santander_tax_return import n as santander_n


def n4_data(form):
    return (
        "1234  " + "01" + "11222333000181" + form + "18122026" + "123456789012"
        + "0001234567890" + "112026" + "0000000000013" + f"{10000:015d}"
        + f"{2000:014d}" + f"{345:014d}" + " "
    )


@pytest.mark.parametrize("form", ("22", "23", "24"))
@pytest.mark.parametrize("bank", ("caixa", "santander"))
def test_gare_sp_fields_are_decoded_for_manual_review(bank, form):
    tax_data = n4_data(form)
    assert len(tax_data) == 120
    if bank == "caixa":
        row = caixa_n4(form=form, p111=tax_data)
        item = pagfor.parse_caixa_tax_return(caixa_file(row, form=form), production=True).batches[0].payments[0]
        assert item.raw_guide == tax_data
        assert item.guide is None
    else:
        row = santander_n((111, tax_data), form=form)
        item = pagfor.parse_santander_tax_return(
            santander_content(santander_batch(row, form=form)), production=True
        ).batches[0].payments[0]
        assert item.raw_tax_data == tax_data

    guide = item.gare_sp
    assert isinstance(guide, pagfor.GareSpReturnGuide)
    assert (guide.revenue_code, guide.registration_type, guide.registration_number, guide.tax_code) == (
        "1234  ", "01", "11222333000181", form,
    )
    assert (guide.due_date, guide.state_registration, guide.label_number, guide.reference, guide.installment_number) == (
        date(2026, 12, 18), "123456789012", "0001234567890", "112026", "0000000000013",
    )
    assert (guide.revenue_amount, guide.penalty_amount, guide.interest_amount) == (
        Decimal("100.00"), Decimal("20.00"), Decimal("3.45"),
    )
    assert not item.is_settled


@pytest.mark.parametrize("bank", ("caixa", "santander"))
def test_gare_sp_invalid_date_and_amount_remain_available_as_raw(bank):
    tax_data = list(n4_data("22"))
    tax_data[24:32] = "99999999"
    tax_data[76:91] = "X" * 15
    tax_data = "".join(tax_data)
    if bank == "caixa":
        row = caixa_n4(p111=tax_data)
        item = pagfor.parse_caixa_tax_return(caixa_file(row, form="22")).batches[0].payments[0]
        assert item.raw_guide == tax_data
    else:
        row = santander_n((111, tax_data), form="22")
        item = pagfor.parse_santander_tax_return(
            santander_content(santander_batch(row, form="22"))
        ).batches[0].payments[0]
        assert item.raw_tax_data == tax_data
    assert item.gare_sp.due_date is None and item.gare_sp.revenue_amount is None
    assert not item.is_settled


def test_santander_does_not_decode_n4_when_detail_form_diverges():
    row = santander_n((111, n4_data("23")), form="22")
    item = pagfor.parse_santander_tax_return(
        santander_content(santander_batch(row, form="22")), production=True
    ).batches[0].payments[0]
    assert item.gare_sp is None and not item.is_settled
