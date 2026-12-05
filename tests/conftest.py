from datetime import date
from decimal import Decimal as D

import pytest

from efd_fiscal import (
    Accountant, AccountingAccount, Assessment, DocumentDirection, EfdInput, Establishment,
    FiscalDocument, FiscalItem, IcmsObligation, InventoryItem, InventorySnapshot,
    IpiAssessment, IpiConsolidation, Participant, Product, Unit,
)


@pytest.fixture
def full_input():
    start, end = date(2027, 1, 1), date(2027, 1, 31)
    company = Establishment(
        "12345678000195", "Fabrica Modelo", "CE", "060000015", "2304400", "A", True,
        postal_code="60000000", address="Rua Um", address_number="1", district="Centro", industrial_class="01",
    )
    accountant = Accountant(
        "Contador Modelo", "52998224725", "CE123456O0", postal_code="60000000",
        address="Rua Dois", address_number="2", district="Centro", municipality_code="2304400",
        phone="8533331234", email="contador@example.test",
    )
    party = Participant("P1", "Empresa Parceira", "1058", cnpj="11222333000181",
                        municipality_code="2304400", address="Rua Tres", address_number="3", district="Centro")
    sku = Product("M1", "Mercadoria", Unit("UN", "Unidade"), "04", ncm="09012100")
    inbound = FiscalItem(sku, D(1), D(50), "1101", "000", icms_base=D(50),
                         icms_rate=D(18), icms_value=D(9), ipi_base=D(50), ipi_rate=D(10),
                         ipi_value=D(5), ipi_cst="00")
    outbound = FiscalItem(sku, D(1), D(100), "5101", "000", icms_base=D(100),
                          icms_rate=D(18), icms_value=D(18), ipi_base=D(100), ipi_rate=D(10),
                          ipi_value=D(10), ipi_cst="50")
    docs = (
        FiscalDocument("23270111222333000181550010000000431123456782", "43", "001",
                       date(2027, 1, 2), DocumentDirection.ENTRY, participant=party,
                       items=(inbound,), total=D(55)),
        FiscalDocument("23270112345678000195550010000000421123456786", "42", "001",
                       date(2027, 1, 3), DocumentDirection.EXIT, participant=party,
                       items=(outbound,), total=D(110)),
    )
    ipi = IpiAssessment(D(0), D(10), D(5), D(0), D(5), (
        IpiConsolidation("1101", "00", D(55), D(50), D(5)),
        IpiConsolidation("5101", "50", D(110), D(100), D(10)),
    ))
    assessment = Assessment(
        icms_debits=D(18), icms_credits=D(9), icms_due=D(9), icms_carryforward=D(0), ipi=ipi,
        icms_obligations=(IcmsObligation("000", D(9), date(2027, 2, 15), "1015", start),),
    )
    account = AccountingAccount("1.03", "Estoques", start, "01", "A", 2)
    inventory = InventorySnapshot(end, D(50), "01", (InventoryItem("M1", "UN", D(1), D(50), D(50), account.code),))
    return EfdInput(company, start, end, docs, assessment, inventory, accountant, (sku,), (account,))
