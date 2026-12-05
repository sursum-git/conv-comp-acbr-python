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


@dataclass(frozen=True, slots=True)
class DocumentAdjustment:
    code: str
    description: str
    item_code: str | None = None
    icms_base: Decimal | None = None
    icms_rate: Decimal | None = None
    icms_value: Decimal | None = None
    other_value: Decimal | None = None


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


@dataclass(frozen=True, slots=True)
class Assessment:
    no_movement: bool = False
    icms_debits: Decimal | None = None
    icms_credits: Decimal | None = None
    icms_due: Decimal | None = None
    icms_carryforward: Decimal | None = None


@dataclass(frozen=True, slots=True)
class InventoryItem:
    product_code: str
    unit_code: str
    quantity: Decimal
    unit_value: Decimal
    total: Decimal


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
