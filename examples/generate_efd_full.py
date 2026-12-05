"""Gera uma EFD ICMS/IPI com dados fictícios para inspeção.

Com o pacote deste repositório instalado, execute
`python examples/generate_efd_full.py` a partir da raiz do projeto.
O arquivo é gravado no diretório corrente.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

from efd_fiscal import (
    Accountant,
    AccountingAccount,
    Assessment,
    DocumentDirection,
    EfdFiscalGenerator,
    EfdInput,
    Establishment,
    FiscalDocument,
    FiscalItem,
    IcmsObligation,
    InventoryItem,
    InventorySnapshot,
    IpiAssessment,
    IpiConsolidation,
    Participant,
    Product,
    Unit,
)


def main() -> None:
    period_start = date(2027, 1, 1)
    period_end = date(2027, 1, 31)
    establishment = Establishment(
        cnpj="12345678000195",
        name="Indústria Modelo",
        state="CE",
        state_registration="060000015",
        municipality_code="2304400",
        profile="A",
        is_industrial=True,
        industrial_class="01",
        postal_code="60000000",
        address="Rua das Oficinas",
        address_number="100",
        district="Centro",
    )
    accountant = Accountant(
        name="Contabilista Modelo",
        cpf="52998224725",
        crc="CE123456O0",
        municipality_code="2304400",
        email="contabilidade@example.test",
    )
    participant = Participant(
        code="PARCEIRO",
        name="Distribuidora Modelo",
        country_code="1058",
        cnpj="11222333000181",
        municipality_code="2304400",
        address="Rua do Comércio",
        address_number="200",
        district="Centro",
    )
    unit = Unit("UN", "Unidade")
    material = Product("MP01", "Chapa de aço", unit, "01", ncm="72085100")
    product = Product("PA01", "Suporte de aço", unit, "04", ncm="73269090")
    entry = FiscalDocument(
        access_key="23270111222333000181550010000000811701234568",
        number="81",
        series="001",
        issue_date=date(2027, 1, 8),
        direction=DocumentDirection.ENTRY,
        participant=participant,
        total=Decimal("42.00"),
        items=(
            FiscalItem(
                product=material,
                quantity=Decimal("2"),
                total=Decimal("40.00"),
                cfop="1101",
                icms_cst="000",
                icms_base=Decimal("40.00"),
                icms_rate=Decimal("18"),
                icms_value=Decimal("7.20"),
                ipi_base=Decimal("40.00"),
                ipi_rate=Decimal("5"),
                ipi_value=Decimal("2.00"),
                ipi_cst="00",
            ),
        ),
    )
    exit_document = FiscalDocument(
        access_key="23270112345678000195550010000000171704321917",
        number="17",
        series="001",
        issue_date=date(2027, 1, 22),
        direction=DocumentDirection.EXIT,
        participant=participant,
        total=Decimal("126.00"),
        items=(
            FiscalItem(
                product=product,
                quantity=Decimal("1"),
                total=Decimal("120.00"),
                cfop="5101",
                icms_cst="000",
                icms_base=Decimal("120.00"),
                icms_rate=Decimal("18"),
                icms_value=Decimal("21.60"),
                ipi_base=Decimal("120.00"),
                ipi_rate=Decimal("5"),
                ipi_value=Decimal("6.00"),
                ipi_cst="50",
            ),
        ),
    )
    ipi = IpiAssessment(
        previous_credit=Decimal("0"),
        debits=Decimal("6.00"),
        credits=Decimal("2.00"),
        carryforward=Decimal("0"),
        due=Decimal("4.00"),
        consolidations=(
            IpiConsolidation("1101", "00", Decimal("42.00"), Decimal("40.00"), Decimal("2.00")),
            IpiConsolidation("5101", "50", Decimal("126.00"), Decimal("120.00"), Decimal("6.00")),
        ),
    )
    assessment = Assessment(
        icms_debits=Decimal("21.60"),
        icms_credits=Decimal("7.20"),
        icms_due=Decimal("14.40"),
        icms_carryforward=Decimal("0"),
        icms_obligations=(
            IcmsObligation("000", Decimal("14.40"), date(2027, 2, 15), "1015", period_start),
        ),
        ipi=ipi,
    )
    account = AccountingAccount("1.01.03", "Estoque de matérias-primas", period_start, "01", "A", 3)
    inventory = InventorySnapshot(
        date=period_end,
        total=Decimal("20.00"),
        reason_code="01",
        items=(
            InventoryItem(
                product_code=material.code,
                unit_code=unit.code,
                quantity=Decimal("1"),
                unit_value=Decimal("20.00"),
                total=Decimal("20.00"),
                account_code=account.code,
            ),
        ),
    )
    data = EfdInput(
        establishment=establishment,
        period_start=period_start,
        period_end=period_end,
        documents=(entry, exit_document),
        assessment=assessment,
        inventory=inventory,
        accountant=accountant,
        products=(material, product),
        accounts=(account,),
    )

    result = EfdFiscalGenerator().generate(data)
    if result.errors:
        diagnostics = "\n".join(f"{error.code}: {error.message}" for error in result.errors)
        raise SystemExit(f"Falha na geração da EFD ICMS/IPI.\n{diagnostics}")
    if result.content is None:
        raise SystemExit("A geração da EFD ICMS/IPI retornou sem conteúdo.")
    Path("efd_icms_ipi.txt").write_bytes(result.content)


if __name__ == "__main__":
    main()
