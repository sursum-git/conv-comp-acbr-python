from datetime import date
from dataclasses import replace
from decimal import Decimal

from efd_fiscal.blocks.base import build_block_0
from efd_fiscal.models import (
    Assessment,
    Accountant,
    DocumentDirection,
    EfdInput,
    Establishment,
    FiscalDocument,
    FiscalItem,
    Participant,
    Product,
    Unit,
)


def codes(records):
    return [record.code for record in records]


def input_with_master_data() -> EfdInput:
    unit = Unit("UN", "Unidade")
    product = Product("SKU-1", "Café", unit, "00", ncm="09012100")
    participant = Participant("CLI-1", "Ceará Comércio", "1058", cnpj="12345678000190")
    document = FiscalDocument(
        access_key="1" * 44,
        number="1",
        series="1",
        issue_date=date(2027, 1, 2),
        direction=DocumentDirection.EXIT,
        participant=participant,
        items=(FiscalItem(product, Decimal("2"), Decimal("10"), "5102", "00"),),
    )
    return EfdInput(
        establishment=Establishment(
            "12345678000190",
            "Empresa Ceará",
            "CE",
            "060000015",
            "2304400",
            "A",
            trade_name="Ceará Fiscal",
            postal_code="60000000",
            address="Rua Fiscal",
            address_number="100",
        ),
        period_start=date(2027, 1, 1),
        period_end=date(2027, 1, 31),
        documents=(document,),
        assessment=Assessment(no_movement=False),
        accountant=Accountant(
            "Contabilista", "12345678901", "CE-12345", cnpj="11222333000144", postal_code="60100000"
        ),
    )


def test_block_0_emits_required_master_records_and_deduplicates_references():
    records = build_block_0(input_with_master_data())

    assert codes(records) == ["0000", "0005", "0100", "0150", "0190", "0200", "0990"]
    assert records[0].fields[0] == "021"
    assert records[0].fields[2:4] == (date(2027, 1, 1), date(2027, 1, 31))
    assert records[3].fields[0] == "CLI-1"
    assert records[4].fields == ("UN", "Unidade")
    assert records[5].fields[0] == "SKU-1"
    assert records[1].fields[:4] == ("Ceará Fiscal", "60000000", "Rua Fiscal", "100")
    assert records[2].fields[:5] == (
        "Contabilista",
        "12345678901",
        "CE-12345",
        "11222333000144",
        "60100000",
    )


def test_block_0_declares_an_item_unit_that_overrides_its_product_unit():
    data = input_with_master_data()
    alternative_unit = Unit("KG", "Quilograma")
    item = data.documents[0].items[0]
    document = replace(
        data.documents[0],
        items=(FiscalItem(item.product, item.quantity, item.total, item.cfop, item.icms_cst, unit=alternative_unit),),
    )
    records = build_block_0(
        EfdInput(
            data.establishment,
            data.period_start,
            data.period_end,
            (document,),
            data.assessment,
        )
    )

    assert [(record.fields[0], record.fields[1]) for record in records if record.code == "0190"] == [
        ("UN", "Unidade"),
        ("KG", "Quilograma"),
    ]
