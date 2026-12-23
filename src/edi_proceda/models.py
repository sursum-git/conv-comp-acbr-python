from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


ZERO = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class Conemb31Header:
    sender: str
    recipient: str
    generated_at: datetime
    sequence: int
    interchange_id: str | None = None


@dataclass(frozen=True, slots=True)
class Conemb31Carrier:
    tax_id: str
    legal_name: str


@dataclass(frozen=True, slots=True)
class Conemb31Invoice:
    series: str
    number: str


@dataclass(frozen=True, slots=True)
class Conemb31Values:
    transported_weight: Decimal = ZERO
    total_freight: Decimal = ZERO
    icms_base: Decimal = ZERO
    icms_rate: Decimal = ZERO
    icms_amount: Decimal = ZERO
    freight_weight_volume: Decimal = ZERO
    freight_value: Decimal = ZERO
    sec_cat_value: Decimal = ZERO
    itr_value: Decimal = ZERO
    dispatch_value: Decimal = ZERO
    toll_value: Decimal = ZERO
    ademe_gris_value: Decimal = ZERO


@dataclass(frozen=True, slots=True)
class Conemb31Complement:
    transport_mode: str = ""
    extra_expenses: Decimal = ZERO
    iss_amount: Decimal = ZERO
    contractor_branch: str = ""
    contractor_series: str = ""
    contractor_number: str = ""
    collection_request: str = ""
    trip_document: str = ""
    authorization_document: str = ""
    access_key: str = ""
    document_type: str = ""


@dataclass(frozen=True, slots=True)
class Conemb31Knowledge:
    branch: str
    series: str
    number: str
    issued_on: date
    freight_condition: str
    values: Conemb31Values
    tax_substitution: str
    issuer_tax_id: str
    shipper_tax_id: str
    invoices: tuple[Conemb31Invoice, ...]
    action: str = "I"
    knowledge_type: str = "N"
    continuation: str = "U"
    cfop: str = ""
    complement: Conemb31Complement | None = None


@dataclass(frozen=True, slots=True)
class Conemb31Document:
    carrier: Conemb31Carrier
    knowledges: tuple[Conemb31Knowledge, ...]
    total_amount: Decimal
    document_id: str | None = None


@dataclass(frozen=True, slots=True)
class Conemb31:
    header: Conemb31Header
    documents: tuple[Conemb31Document, ...]
    profile: str = "proceda_31"
