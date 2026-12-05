from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


class DocumentDirection(StrEnum):
    ENTRY = "entry"
    EXIT = "exit"


class DocumentStatus(StrEnum):
    REGULAR = "regular"
    CANCELLED = "cancelled"


class OperationPurpose(StrEnum):
    NORMAL = "normal"
    RETURN = "return"


@dataclass(frozen=True, slots=True)
class Establishment:
    cnpj: str
    name: str
    state: str
    state_registration: str
    municipality_code: str
    profile: str
    is_industrial: bool = False
    trade_name: str | None = None
    postal_code: str | None = None
    address: str | None = None
    address_number: str | None = None
    address_complement: str | None = None
    district: str | None = None
    phone: str | None = None
    fax: str | None = None
    email: str | None = None
    industrial_class: str | None = None


@dataclass(frozen=True, slots=True)
class Accountant:
    name: str
    cpf: str
    crc: str
    cnpj: str | None = None
    postal_code: str | None = None
    address: str | None = None
    address_number: str | None = None
    address_complement: str | None = None
    district: str | None = None
    phone: str | None = None
    fax: str | None = None
    email: str | None = None
    municipality_code: str | None = None


@dataclass(frozen=True, slots=True)
class Participant:
    code: str
    name: str
    country_code: str
    cnpj: str | None = None
    cpf: str | None = None
    state_registration: str | None = None
    municipality_code: str | None = None
    address: str | None = None
    address_number: str | None = None
    address_complement: str | None = None
    district: str | None = None


@dataclass(frozen=True, slots=True)
class Unit:
    code: str
    description: str


@dataclass(frozen=True, slots=True)
class Product:
    code: str
    description: str
    unit: Unit
    item_type: str
    ncm: str | None = None


@dataclass(frozen=True, slots=True)
class FiscalItem:
    product: Product
    quantity: Decimal
    total: Decimal
    cfop: str
    icms_cst: str
    unit: Unit | None = None
    icms_base: Decimal | None = None
    icms_rate: Decimal | None = None
    icms_value: Decimal | None = None
    icms_st_base: Decimal | None = None
    icms_st_rate: Decimal | None = None
    icms_st_value: Decimal | None = None
    fcp_value: Decimal | None = None
    difal_value: Decimal | None = None
    ipi_base: Decimal | None = None
    ipi_rate: Decimal | None = None
    ipi_value: Decimal | None = None
    ipi_cst: str | None = None
    ipi_enq_code: str | None = None
    pis_value: Decimal | None = None
    cofins_value: Decimal | None = None
    pis_st_value: Decimal | None = None
    cofins_st_value: Decimal | None = None
    fcp_own_value: Decimal | None = None
    fcp_st_value: Decimal | None = None
    fcp_retained_value: Decimal | None = None
    fcp_destination_value: Decimal | None = None
    difal_destination_value: Decimal | None = None
    difal_origin_value: Decimal | None = None
    pis_cst: str | None = None
    pis_base: Decimal | None = None
    pis_rate: Decimal | None = None
    cofins_cst: str | None = None
    cofins_base: Decimal | None = None
    cofins_rate: Decimal | None = None
    icms_base_reduction: Decimal | None = None


@dataclass(frozen=True, slots=True)
class DocumentAdjustment:
    code: str
    description: str
    item_code: str | None = None
    icms_base: Decimal | None = None
    icms_rate: Decimal | None = None
    icms_value: Decimal | None = None
    other_value: Decimal | None = None
    observation_code: str | None = None
    observation_text: str | None = None
    benefit_indicator: str | None = None


@dataclass(frozen=True, slots=True)
class FiscalDocument:
    access_key: str
    number: str
    series: str
    issue_date: date
    direction: DocumentDirection
    model: str = "55"
    status: DocumentStatus = DocumentStatus.REGULAR
    purpose: OperationPurpose = OperationPurpose.NORMAL
    participant: Participant | None = None
    items: tuple[FiscalItem, ...] = ()
    adjustments: tuple[DocumentAdjustment, ...] = ()
    total: Decimal | None = None
    entry_exit_date: date | None = None
    payment_indicator: str = "2"
    ibs_in_total: Decimal = Decimal(0)
    cbs_in_total: Decimal = Decimal(0)
    selective_tax_in_total: Decimal = Decimal(0)


@dataclass(frozen=True, slots=True)
class AdjustmentDocument:
    model: str
    number: str
    issue_date: date
    value: Decimal
    participant_code: str | None = None
    series: str | None = None
    subseries: str | None = None
    item_code: str | None = None
    access_key: str | None = None


@dataclass(frozen=True, slots=True)
class IcmsAdjustmentDetail:
    collection_document: str | None = None
    process_number: str | None = None
    process_origin: str | None = None
    process_description: str | None = None
    description: str | None = None


@dataclass(frozen=True, slots=True)
class IcmsAdjustment:
    code: str
    value: Decimal
    description: str | None = None
    benefit_indicator: str | None = None
    details: tuple[IcmsAdjustmentDetail, ...] = ()
    documents: tuple[AdjustmentDocument, ...] = ()


@dataclass(frozen=True, slots=True)
class IcmsAdditionalInfo:
    code: str
    value: Decimal
    description: str | None = None


@dataclass(frozen=True, slots=True)
class IcmsObligation:
    code: str
    value: Decimal
    due_date: date
    revenue_code: str
    reference_month: date
    process_number: str | None = None
    process_origin: str | None = None
    process_description: str | None = None
    description: str | None = None


@dataclass(frozen=True, slots=True)
class IpiConsolidation:
    cfop: str
    cst: str
    accounting_value: Decimal
    base: Decimal
    value: Decimal


@dataclass(frozen=True, slots=True)
class IpiAdjustment:
    indicator: str
    value: Decimal
    code: str
    document_origin: str
    description: str
    document_number: str | None = None
    documents: tuple[AdjustmentDocument, ...] = ()


@dataclass(frozen=True, slots=True)
class IpiAssessment:
    previous_credit: Decimal
    debits: Decimal
    credits: Decimal
    carryforward: Decimal
    due: Decimal
    consolidations: tuple[IpiConsolidation, ...] = ()
    adjustments: tuple[IpiAdjustment, ...] = ()


@dataclass(frozen=True, slots=True)
class Assessment:
    no_movement: bool = False
    icms_debits: Decimal | None = None
    icms_credits: Decimal | None = None
    icms_due: Decimal | None = None
    icms_carryforward: Decimal | None = None
    icms_previous_credit: Decimal = Decimal("0")
    icms_document_debits: Decimal = Decimal("0")
    icms_document_credits: Decimal = Decimal("0")
    icms_document_deductions: Decimal = Decimal("0")
    icms_document_special_debits: Decimal = Decimal("0")
    icms_adjustments: tuple[IcmsAdjustment, ...] = ()
    icms_additional_info: tuple[IcmsAdditionalInfo, ...] = ()
    icms_obligations: tuple[IcmsObligation, ...] = ()
    ipi: IpiAssessment | None = None
    requires_icms_st_assessment: bool = False
    requires_interstate_difal_assessment: bool = False


@dataclass(frozen=True, slots=True)
class AccountingAccount:
    code: str
    name: str
    effective_date: date
    nature_code: str
    account_type: str
    level: int


@dataclass(frozen=True, slots=True)
class InventoryItem:
    product_code: str
    unit_code: str
    quantity: Decimal
    unit_value: Decimal
    total: Decimal
    account_code: str | None = None


@dataclass(frozen=True, slots=True)
class InventorySnapshot:
    date: date
    total: Decimal
    reason_code: str
    items: tuple[InventoryItem, ...]


@dataclass(frozen=True, slots=True)
class EfdInput:
    establishment: Establishment
    period_start: date
    period_end: date
    documents: tuple[FiscalDocument, ...]
    assessment: Assessment | None
    inventory: InventorySnapshot | None = None
    accountant: Accountant | None = None
    products: tuple[Product, ...] = ()
    accounts: tuple[AccountingAccount, ...] = ()
    additional_required_records: tuple[str, ...] = ()
