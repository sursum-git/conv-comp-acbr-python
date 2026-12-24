from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_bradesco_account_return import complement, z
from test_pagfor_bradesco_boleto_return import contents
from test_pagfor_bradesco_concession_return import batch


def n(form="16", *fields, seq=1):
    base = [(15, "000"), (18, "NF" * 10 + "BR" * 10), (58, "CONTRIBUINTE"),
            (88, "15122026" + f"{12345:015d}"),
            (111, "0017080112345678000195" + form), (231, "00")]
    if form == "17":
        variable = [(135, "112026" + f"{12000:015d}{200:015d}{145:015d}")]
    elif form == "16":
        variable = [(135, "30112026" + "0" * 13 + "0075" + f"{12000:015d}{200:015d}{145:015d}" + "18122026")]
    elif form == "18":
        variable = [(111, "006106"), (135, "30112026" + f"{500000:015d}{250:07d}{12000:015d}{200:015d}{145:015d}")]
    else:
        variable = [(135, "18122026" + "000123456789" + "0" * 13 + "112026" + "0000000000001"
                     + f"{12000:015d}{145:014d}{200:014d}")]
    return complement("N", seq, *base, *variable, *fields)


def read(*details, form="16", **kwargs):
    data = contents(batch(*details, form=form, total=12345, **kwargs))
    return pagfor.parse_bradesco_tax_return(data, production=True).batches[0].payments[0]


@pytest.mark.parametrize("form", ["16", "17", "22", "23", "24"])
def test_identified_tax_guides_with_receipt(form):
    item = read(n(form), z(), form=form)
    assert item.is_settled and item.payment_date == date(2026,12,15) and item.payment_amount == Decimal("123.45")
    assert (item.payer_reference, item.our_number, item.taxpayer_name) == ("NF"*10, "BR"*10, "CONTRIBUINTE")
    assert (item.guide.tax_code, item.guide.revenue_code, item.guide.registration_type, item.guide.registration_number) == (
        form, "001708", "01", "12345678000195")
    assert item.guide.principal == Decimal("120.00") and item.authentication.protocol == "0Protocolo"
    if form == "16":
        assert (item.guide.period, item.guide.reference, item.guide.due_date) == ("30112026", "0"*13+"0075", date(2026,12,18))
    elif form == "17":
        assert (item.guide.period, item.guide.other_entities, item.guide.monetary_update) == ("112026", Decimal("2"), Decimal("1.45"))
    else:
        assert (item.guide.state_identifier, item.guide.period, item.guide.installment) == ("000123456789", "112026", "0000000000001")
    if form != "17":
        assert (item.guide.interest, item.guide.penalty) == (Decimal("1.45"), Decimal("2"))
    assert len(item.raw_complement) == 120


def test_darf_simples_preserves_conflicting_period_description_for_review():
    item = read(n("18"), z(), form="18")
    assert not item.is_settled and item.guide.period == "30112026"
    assert (item.guide.revenue_code, item.guide.gross_revenue, item.guide.percentage) == ("006106", Decimal("5000"), Decimal("2.50"))


def test_darf_accepts_cpf_and_left_aligned_revenue():
    item = read(n("16", (111, "1708  02"), (119, "00012345678909")), z())
    assert item.is_settled and item.guide.revenue_code == "1708  "


@pytest.mark.parametrize("revenue", ["006106", "6106  "])
def test_darf_with_simples_revenue_preserves_the_guide_for_review(revenue):
    row = n("16", (111, revenue))
    item = read(row, z())
    assert item.guide.tax_code == "16" and item.guide.revenue_code == revenue
    assert item.raw_complement == row[110:230].decode("latin-1")
    assert item.authentication.protocol == "0Protocolo" and not item.is_settled


@pytest.mark.parametrize("form,changes", [
    ("16", ((15,"300"),)), ("16", ((231,"BD"),)), ("16", ((18," "*20),)), ("16", ((38,"0"*20),)),
    ("16", ((58," "*30),)), ("16", ((88,"31122026"),)), ("16", ((88,"01010001"),)),
    ("16", ((111,"000000"),)), ("16", ((117,"02"),)), ("16", ((119,"0"*14),)), ("16", ((117,"09"),)),
    ("16", ((111," 1708 "),)), ("16", ((119,"12345678000196"),)), ("16", ((117,"02"), (119,"00012345678908"))),
    ("16", ((133,"17"),)), ("16", ((135,"01010001"),)), ("16", ((143,"X"),)), ("16", ((143,"0"*17),)), ("16", ((205,"30112000"),)),
    ("16", ((175,f"{0:015d}"),)), ("16", ((213,"X"),)), ("17", ((135,"132026"),)), ("17", ((135,"110001"),)),
    ("17", ((156,"X"),)), ("17", ((186,"X"),)), ("22", ((135,"01010001"),)), ("23", ((143,"0"*12),)),
    ("24", ((168,"132026"),)), ("22", ((174,"X"),)), ("24", ((230,"X"),)),
])
def test_bad_tax_identities_dates_fields_and_sums_remain_readable(form, changes):
    row = n(form, *changes)
    item = read(row,z(),form=form)
    assert not item.is_settled and item.raw_complement == row[110:230].decode("latin-1")


def test_extra_records_and_receipt_profile():
    assert not read(n()).is_settled
    item = read(n(), complement("W",2,(15,"0")), complement("B",3), complement("5",4), z(5))
    assert not item.is_settled and len(item.raw_w_complements) == 1 and item.debit_list is not None
    assert item.raw_b_complement[13] == "B" and item.authentication.sequence == 5
    obb = read(n(),complement("Z",2,(15,"CODIGO"),(79,"PROTOCOLO"),(193,"OBB")))
    assert not obb.is_settled and obb.authentication.obb_description == "OBB"
    assert not read(n(),z(),tail=((60,"000000"),)).is_settled
    assert not read(n(),z(),head=((223,"02"),)).is_settled


def test_debit_list_preserves_tax_tail():
    debit = complement(
        "5", 2, (33, "00123"), (38, "00456"), (43, "USO EMPRESA".ljust(50)),
        (136, "001" + "123456" + "1708  " + "3550" + "ABC1234" + "123456789" + "0001234567890"
         + "2026" + "0000000010"),
    )

    item = read(n(), debit, z(3))

    assert item.debit_list is not None
    assert (
        item.debit_list.entry_code,
        item.debit_list.statement_second_line,
        item.debit_list.company_usage,
    ) == ("00123", "00456", "USO EMPRESA".ljust(50))
    assert (
        item.debit_list.tax_version,
        item.debit_list.tax_effective_time,
        item.debit_list.tax_revenue_code,
        item.debit_list.tax_municipality_code,
        item.debit_list.tax_plate,
        item.debit_list.tax_aiim_number,
        item.debit_list.tax_active_debt,
        item.debit_list.tax_exercise,
        item.debit_list.tax_single_installment,
    ) == (
        "001", "123456", "1708  ", "3550", "ABC1234", "123456789", "0001234567890", "2026", "0000000010",
    )
    assert not item.is_settled


@pytest.mark.parametrize("revenue", ["001708", "1708  "])
def test_duplicate_guides_with_independent_receipts_need_review(revenue):
    different_ids = n("16", (18, "OUTRA NF".ljust(20)), (38,"OUTRO BANCO".ljust(20)), (111, revenue))
    first = batch(n(),z(),form="16",total=12345)
    second = batch(different_ids, complement("Z",2,(15,"OUTRA AUT"),(79,"OUTRO PROTOCOLO")), number=2, form="16",total=12345)
    items = pagfor.parse_bradesco_tax_return(contents(first,second),production=True).batches
    assert not any(group.payments[0].is_settled for group in items)
    assert not pagfor.parse_bradesco_tax_return(contents(first)).batches[0].payments[0].is_settled


@pytest.mark.parametrize("data", [
    contents(), contents(batch(form="16")), contents(batch(n(),z(),form="21")), contents(batch(n(),z(),form="25")),
    contents(batch(n(),z(),form="16",version="040")), contents(batch(n(),z(3),form="16")),
    contents(batch(z(1),form="16")), contents(batch(n(),z(),z(3),form="16")), contents(batch(n(),complement("J",2),form="16")),
])
def test_rejects_unconfirmed_layouts_and_invalid_sequences(data):
    with pytest.raises(ValueError):
        pagfor.parse_bradesco_tax_return(data)
