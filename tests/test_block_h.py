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


@pytest.mark.parametrize(
    "field, value, expected_field",
    [
        ("effective_date", date(2027, 2, 1), "DT_ALT"),
        ("nature_code", "07", "COD_NAT_CC"),
        ("account_type", "X", "IND_CTA"),
    ],
)
def test_block_0_rejects_invalid_account_before_emitting_0500(field, value, expected_field):
    from efd_fiscal.blocks import base

    data = _with_inventory()
    with pytest.raises(ValueError) as failure:
        base.build_block_0(replace(data, accounts=(replace(data.accounts[0], **{field: value}),)))

    diagnostic = failure.value.diagnostic
    assert (diagnostic.record, diagnostic.field) == ("0500", expected_field)


def test_0500_rejects_duplicate_code_and_date():
    from efd_fiscal.blocks.base import build_block_0

    data = _with_inventory()
    duplicate = replace(data.accounts[0], name="Outro nome")
    with pytest.raises(ValueError) as failure:
        build_block_0(replace(data, accounts=(*data.accounts, duplicate)))

    assert failure.value.diagnostic.code == "DUPLICATE_ACCOUNT"


def test_0500_keeps_account_updates_on_distinct_dates():
    from efd_fiscal.blocks.base import build_block_0

    data = _with_inventory()
    update = replace(data.accounts[0], name="Estoques atualizados", effective_date=data.period_end)
    records = build_block_0(replace(data, accounts=(*data.accounts, update)))

    assert [record.fields[0] for record in records if record.code == "0500"] == [
        date(2027, 1, 1), date(2027, 1, 31),
    ]


def test_catalog_only_emits_products_referenced_in_the_efd():
    from efd_fiscal.blocks.base import build_block_0
    from efd_fiscal.models import DocumentDirection, DocumentStatus, FiscalDocument, FiscalItem

    data = _with_inventory()
    product, = data.products
    unused = replace(product, code="UNUSED", unit=Unit("KG", "Quilograma"))
    active = replace(product, code="ACTIVE")
    cancelled = replace(product, code="CANCELLED")
    document = FiscalDocument(
        "1" * 44, "1", "001", data.period_start, DocumentDirection.ENTRY,
        items=(FiscalItem(active, Decimal(1), Decimal(1), "1102", "000"),),
    )
    cancelled_document = replace(
        document, status=DocumentStatus.CANCELLED, items=(replace(document.items[0], product=cancelled, unit=unused.unit),),
    )
    records = build_block_0(replace(
        data, products=(product, unused), documents=(document, cancelled_document),
    ))

    assert [record.fields[0] for record in records if record.code == "0200"] == ["SKU", "ACTIVE"]
    assert [record.fields[0] for record in records if record.code == "0190"] == ["UN"]


def test_inventory_rejects_duplicate_product_even_when_total_matches():
    from efd_fiscal.blocks.inventory import InventoryError, build_block_h

    data = _with_inventory()
    item, = data.inventory.items
    snapshot = replace(data.inventory, items=(item, item), total=Decimal("20.62"))
    with pytest.raises(InventoryError) as failure:
        build_block_h(replace(data, inventory=snapshot))

    diagnostic = failure.value.diagnostic
    assert (diagnostic.code, diagnostic.record, diagnostic.field) == ("DUPLICATE_INVENTORY_ITEM", "H010", "COD_ITEM")


def test_h010_can_reference_a_product_known_only_from_a_cancelled_document():
    from efd_fiscal.blocks.base import build_block_0
    from efd_fiscal.blocks.inventory import build_block_h
    from efd_fiscal.models import DocumentDirection, DocumentStatus, FiscalDocument, FiscalItem

    data = _with_inventory()
    product, = data.products
    document = FiscalDocument(
        "1" * 44, "1", "001", data.period_start, DocumentDirection.ENTRY,
        status=DocumentStatus.CANCELLED,
        items=(FiscalItem(product, Decimal(1), Decimal(1), "1102", "000"),),
    )
    data = replace(data, products=(), documents=(document,))

    records = build_block_0(data)
    assert [record.fields[:2] for record in records if record.code == "0200"] == [("SKU", "Mercadoria")]
    assert [record.fields[0] for record in records if record.code == "0190"] == ["UN"]
    assert [record.fields[:2] for record in build_block_h(data) if record.code == "H010"] == [("SKU", "UN")]
