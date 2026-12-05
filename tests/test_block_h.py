from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from efd_fiscal.models import EfdInput, Establishment, InventoryItem, InventorySnapshot, Product, Unit
from efd_fiscal.records import serialize_bytes


def _input():
    return EfdInput(
        Establishment("12345678000190", "Empresa", "CE", "060000015", "2304400", "A"),
        date(2027, 1, 1),
        date(2027, 1, 31),
        (),
        None,
    )


def _with_inventory():
    from efd_fiscal import AccountingAccount

    data = _input()
    product = Product("SKU", "Mercadoria", Unit("UN", "Unidade"), "00")
    account = AccountingAccount("1.1.03", "Estoques", date(2027, 1, 1), "01", "A", 3)
    item = InventoryItem("SKU", "UN", Decimal("2.500"), Decimal("4.123456"), Decimal("10.31"), account_code=account.code)
    return replace(
        data,
        products=(product,),
        accounts=(account,),
        inventory=InventorySnapshot(data.period_end, Decimal("10.31"), "01", (item,)),
    )


def test_inventory_snapshot_groups_h010_under_h005():
    from efd_fiscal.blocks.base import build_block_0
    from efd_fiscal.blocks.inventory import build_block_h

    data = _with_inventory()
    records = build_block_h(data)

    assert [record.code for record in records] == ["H001", "H005", "H010", "H990"]
    assert serialize_bytes(records) == (
        b"|H001|0|\r\n"
        b"|H005|31012027|10,31|01|\r\n"
        b"|H010|SKU|UN|2,500|4,123456|10,31|0|||1.1.03||\r\n"
        b"|H990|4|\r\n"
    )
    master = serialize_bytes(build_block_0(data))
    assert b"|0190|UN|Unidade|\r\n" in master
    assert b"|0200|SKU|Mercadoria|||UN|" in master
    assert b"|0500|01012027|01|A|3|1.1.03|Estoques|\r\n" in master


def test_no_inventory_uses_empty_block():
    from efd_fiscal.blocks.inventory import build_block_h

    assert serialize_bytes(build_block_h(_input())) == b"|H001|1|\r\n|H990|2|\r\n"


def test_empty_inventory_is_distinct_from_no_inventory():
    from efd_fiscal.blocks.inventory import build_block_h

    data = _input()
    snapshot = InventorySnapshot(data.period_end, Decimal("0.00"), "01", ())
    records = build_block_h(replace(data, inventory=snapshot))

    assert serialize_bytes(records) == b"|H001|0|\r\n|H005|31012027|0,00|01|\r\n|H990|3|\r\n"


@pytest.mark.parametrize(
    "field, value, expected_field",
    [
        ("product_code", "UNKNOWN", "COD_ITEM"),
        ("unit_code", "KG", "UNID"),
        ("account_code", "9.9", "COD_CTA"),
        ("account_code", None, "COD_CTA"),
        ("quantity", Decimal("0.0001"), "QTD"),
        ("unit_value", Decimal("Infinity"), "VL_UNIT"),
        ("total", Decimal("-1"), "VL_ITEM"),
    ],
)
def test_inventory_rejects_invalid_item(field, value, expected_field):
    from efd_fiscal.blocks.inventory import InventoryError, build_block_h

    data = _with_inventory()
    item = replace(data.inventory.items[0], **{field: value})
    with pytest.raises(InventoryError) as failure:
        build_block_h(replace(data, inventory=replace(data.inventory, items=(item,))))

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("H010", expected_field)


@pytest.mark.parametrize(
    "field, value, expected_field",
    [
        ("date", date(2027, 1, 30), "DT_INV"),
        ("total", Decimal("10.32"), "VL_INV"),
        ("total", Decimal("0"), "VL_INV"),
        ("reason_code", "99", "MOT_INV"),
        ("reason_code", "02", "MOT_INV"),
        ("reason_code", "06", "MOT_INV"),
    ],
)
def test_inventory_rejects_invalid_snapshot(field, value, expected_field):
    from efd_fiscal.blocks.inventory import InventoryError, build_block_h

    data = _with_inventory()
    with pytest.raises(InventoryError) as failure:
        build_block_h(replace(data, inventory=replace(data.inventory, **{field: value})))

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("H005", expected_field)


def test_february_requires_an_inventory_snapshot():
    from efd_fiscal.blocks.inventory import InventoryError, build_block_h

    data = replace(_input(), period_start=date(2027, 2, 1), period_end=date(2027, 2, 28))
    with pytest.raises(InventoryError) as failure:
        build_block_h(data)

    assert (failure.value.diagnostic.record, failure.value.diagnostic.field) == ("H005", "DT_INV")
