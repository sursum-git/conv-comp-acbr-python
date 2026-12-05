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
                ipi_cst="50",
                ipi_enq_code="999",
                pis_value=Decimal("0.17"),
                cofins_value=Decimal("0.78"),
                fcp_value=Decimal("0.20"),
                difal_value=Decimal("0.60"),
            ),
        ),
        adjustments=(DocumentAdjustment("CE000001", "Ajuste documental", observation_code="OBS",
                                        observation_text="Ajuste da nota"),),
        total=Decimal("10.50"),
    )

    records = build_block_c(base_input(document))

    assert codes(records) == ["C001", "C100", "C101", "C170", "C190", "C191", "C195", "C197", "C990"]
    assert records[1].fields[0] == "0"
    assert len(records[1].fields) == 28
    assert records[1].fields[14:26] == (
        Decimal("10"), "9", None, None, None, Decimal("10"), Decimal("1.80"), None,
        None, Decimal("0.50"), Decimal("0.17"), Decimal("0.78"),
    )
    assert records[2].fields == (None, Decimal("0.60"), None)
    assert len(records[3].fields) == 37
    assert records[3].fields[:5] == ("1", "SKU-1", None, Decimal("2"), "UN")
    assert records[4].fields[:3] == ("00", "1202", Decimal("18"))
    assert records[4].fields[9] == Decimal("0.50")
    assert records[3].fields[11:14] == (Decimal("10"), Decimal("18"), Decimal("1.80"))
    assert records[3].fields[18:23] == ("50", "999", Decimal("10"), Decimal("5"), Decimal("0.50"))
    assert records[5].fields == (Decimal("0.20"), None, None)
    assert records[6].fields[0] == "OBS"
    assert records[7].fields[:2] == ("CE000001", "Ajuste documental")
