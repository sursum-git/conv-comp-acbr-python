from datetime import date
from decimal import Decimal

from efd_fiscal.blocks.documents import build_block_c
from efd_fiscal.models import (
    Assessment,
    DocumentDirection,
    DocumentStatus,
    DocumentAdjustment,
    EfdInput,
    Establishment,
    FiscalDocument,
    FiscalItem,
    OperationPurpose,
    Participant,
    Product,
    Unit,
)


def codes(records):
    return [record.code for record in records]


def base_input(document: FiscalDocument) -> EfdInput:
    return EfdInput(
        establishment=Establishment(
            "12345678000190", "Empresa Ceará", "CE", "060000015", "2304400", "A"
        ),
        period_start=date(2027, 1, 1),
        period_end=date(2027, 1, 31),
        documents=(document,),
        assessment=Assessment(no_movement=False),
    )


def cancelled_document() -> FiscalDocument:
    return FiscalDocument(
        access_key="2" * 44,
        number="2",
        series="1",
        issue_date=date(2027, 1, 2),
        direction=DocumentDirection.EXIT,
        status=DocumentStatus.CANCELLED,
    )


def test_cancelled_nfe_emits_c100_without_c170_or_c190():
    records = build_block_c(base_input(cancelled_document()))

    assert codes(records) == ["C001", "C100", "C990"]
    assert records[1].fields[4] == "02"


def test_regular_nfe_emits_items_analytics_and_adjustments_in_date_order():
    unit = Unit("UN", "Unidade")
    product = Product("SKU-1", "Café", unit, "00")
    participant = Participant("FOR-1", "Fornecedor", "1058", cnpj="98765432000190")
    document = FiscalDocument(
        access_key="3" * 44,
        number="3",
        series="1",
        issue_date=date(2027, 1, 3),
        direction=DocumentDirection.ENTRY,
        purpose=OperationPurpose.RETURN,
        participant=participant,
        items=(
            FiscalItem(
                product,
                Decimal("2"),
                Decimal("10"),
                "1202",
                "00",
                icms_base=Decimal("10"),
                icms_rate=Decimal("18"),
                icms_value=Decimal("1.80"),
                ipi_base=Decimal("10"),
                ipi_rate=Decimal("5"),
                ipi_value=Decimal("0.50"),
            ),
        ),
        adjustments=(DocumentAdjustment("CE000001", "Ajuste documental"),),
        total=Decimal("10"),
    )

    records = build_block_c(base_input(document))

    assert codes(records) == ["C001", "C100", "C170", "C190", "C197", "C990"]
    assert records[1].fields[0] == "0"
    assert records[2].fields[:4] == ("1", "SKU-1", Decimal("2"), "UN")
    assert records[3].fields[:3] == ("00", "1202", Decimal("18"))
    assert records[2].fields[10:13] == (Decimal("10"), Decimal("18"), Decimal("1.80"))
    assert records[2].fields[18:21] == (Decimal("10"), Decimal("5"), Decimal("0.50"))
    assert records[4].fields[:2] == ("CE000001", "Ajuste documental")
