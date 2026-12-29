"""Retorno Multipag Bradesco de tributos sem código de barras (N1 a N4)."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturn, AccountReturnBatch, aligned_identifier, unique_account_identities
from ._bradesco_collection_return import MultipagCollectionAuthentication, ordinary_receipt, read_collection_batch, read_complements
from ._cnab240_return import _check_duplicate_keys, _occurrences, _positive_digits, _read_amount, _read_date
from ._collection_barcode import FIRST_BRL_DAY
from ._darj_return import DarjReturnGuide, read_darj_return_guide, validate_darj_complement_order
from ._tax_return import read_acbr_vehicle_tax_guide, valid_numeric_registration
from .bradesco_account_return import BradescoReturnDebitList, _read_multipag_return


_VEHICLE_FORMS = ("25", "26", "27")
_FORMS = ("16", "17", "18", "21", "22", "23", "24") + _VEHICLE_FORMS


@dataclass(frozen=True, slots=True)
class BradescoTaxReturnAuthentication(MultipagCollectionAuthentication):
    pass


@dataclass(frozen=True, slots=True)
class BradescoTaxReturnGuide:
    revenue_code: str
    registration_type: str
    registration_number: str
    tax_code: str
    period: str | None = None
    principal: Decimal | None = None
    penalty: Decimal | None = None
    interest: Decimal | None = None
    due_date: date | None = None
    reference: str | None = None
    other_entities: Decimal | None = None
    monetary_update: Decimal | None = None
    gross_revenue: Decimal | None = None
    percentage: Decimal | None = None
    state_identifier: str | None = None
    active_debt: str | None = None
    installment: str | None = None
    vehicle: "BradescoTaxReturnVehicle | None" = None

    @property
    def _numeric_revenue(self) -> str:
        return self.revenue_code.rstrip(" ").lstrip("0")


@dataclass(frozen=True, slots=True)
class BradescoTaxReturnVehicle:
    """Dados de veículo preservados nos complementos N5, N6 e N7."""

    exercise: str
    renavam: str
    state: str
    municipality: str
    plate: str
    payment_option: str
    withdrawal_option: str | None
    new_renavam: str


@dataclass(frozen=True, slots=True)
class BradescoTaxReturnPayment:
    sequence: int
    movement: str
    payer_reference: str
    our_number: str
    taxpayer_name: str
    payment_date: date | None
    payment_amount: Decimal | None
    guide: BradescoTaxReturnGuide
    raw_complement: str
    occurrences: tuple[str, ...]
    raw_w_complements: tuple[str, ...]
    raw_b_complement: str | None
    debit_list: BradescoReturnDebitList | None
    authentication: BradescoTaxReturnAuthentication | None
    is_settled: bool
    darj: DarjReturnGuide | None = None
    raw_b_complements: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BradescoTaxReturnBatch(AccountReturnBatch):
    debit_notice: str
    payments: tuple[BradescoTaxReturnPayment, ...]


@dataclass(frozen=True, slots=True)
class BradescoTaxReturn(AccountReturn):
    environment_marker: str
    batches: tuple[BradescoTaxReturnBatch, ...]


def _guide(row: str, form: str, darj: DarjReturnGuide | None = None) -> BradescoTaxReturnGuide:
    if form == "21":
        darj = darj or read_darj_return_guide(row)
        return BradescoTaxReturnGuide(
            darj.revenue_code, darj.registration_type, darj.registration_number, "21",
            period=darj.period_or_installment, principal=darj.principal_amount, penalty=darj.penalty_amount,
            interest=darj.mora_amount, due_date=darj.due_date, monetary_update=darj.monetary_update_amount,
            state_identifier=darj.state_registration, active_debt=darj.origin_document,
            installment=darj.period_or_installment,
        )
    tax = row[132:134]
    common = (row[110:116], row[116:118], row[118:132], tax)
    if tax in _VEHICLE_FORMS:
        return read_acbr_vehicle_tax_guide(
            row, tax, BradescoTaxReturnGuide, BradescoTaxReturnVehicle,
        )
    if tax == "17":
        return BradescoTaxReturnGuide(*common, period=row[134:140], principal=_read_amount(row[140:155]),
                                      other_entities=_read_amount(row[155:170]), monetary_update=_read_amount(row[170:185]))
    if tax == "16":
        return BradescoTaxReturnGuide(*common, period=row[134:142], reference=row[142:159], principal=_read_amount(row[159:174]),
                                      penalty=_read_amount(row[174:189]), interest=_read_amount(row[189:204]),
                                      due_date=_read_date(row[204:212]))
    if tax == "18":
        return BradescoTaxReturnGuide(*common, period=row[134:142], gross_revenue=_read_amount(row[142:157]),
                                      percentage=_read_amount(row[157:164]), principal=_read_amount(row[164:179]),
                                      penalty=_read_amount(row[179:194]), interest=_read_amount(row[194:209]))
    if tax in ("22", "23", "24"):
        return BradescoTaxReturnGuide(*common, period=row[167:173], due_date=_read_date(row[134:142]),
                                      state_identifier=row[142:154], active_debt=row[154:167], installment=row[173:186],
                                      principal=_read_amount(row[186:201]), interest=_read_amount(row[201:215]),
                                      penalty=_read_amount(row[215:229]))
    return BradescoTaxReturnGuide(*common)


def _guide_matches(row: str, guide: BradescoTaxReturnGuide, form: str, day: date, amount: Decimal) -> bool:
    if (guide.tax_code != form or form == "18" or not _positive_digits(guide.revenue_code.rstrip(" "))
            or guide.principal is None or guide.principal <= 0
            or guide.registration_type not in ("01", "02")
            or not valid_numeric_registration(guide.registration_number, cpf=guide.registration_type == "02")):
        return False
    if form == "16":
        period = _read_date(guide.period)
        fees = (guide.penalty, guide.interest)
        controls = guide._numeric_revenue != "6106" and _positive_digits(guide.reference) and row[212:230] == " " * 18
    else:
        period = _read_date("01" + guide.period)
        if form == "17":
            fees = (guide.other_entities, guide.monetary_update)
            controls = row[185:230] == " " * 45
        else:
            fees = (guide.penalty, guide.interest)
            controls = (_positive_digits(guide.state_identifier) and row[154:167].isascii() and row[154:167].isdigit()
                        and row[173:186].isascii() and row[173:186].isdigit() and row[229] == " ")
    return (controls and period is not None and FIRST_BRL_DAY <= period <= day
            and (form == "17" or (guide.due_date is not None and period <= guide.due_date))
            and None not in fees and guide.principal + sum(fees) == amount)


def _payment(group: list[str], confirmed: bool, generated: date | None, form: str) -> BradescoTaxReturnPayment:
    row, *extra = group
    if form in _VEHICLE_FORMS and row[132:134] != form:
        raise ValueError("Forma tributária do registro N diverge do cabeçalho do lote.")
    if form == "21":
        validate_darj_complement_order(extra, repeatable_b=True)
    b_records = tuple(item for item in extra if item[13] == "B")
    first_b = True
    single_b_extra = []
    for item in extra:
        if item[13] == "B":
            if not first_b:
                continue
            first_b = False
        single_b_extra.append(item)
    tax, b, debit, auth = read_complements(single_b_extra, BradescoTaxReturnAuthentication, tax_form=form)
    if form == "21" and debit is not None:
        raise ValueError("Complemento 5 não é suportado no retorno DARJ Bradesco.")
    payer, ours, name = (row[start:end].rstrip(" ") for start, end in ((17, 37), (37, 57), (57, 87)))
    day, amount = _read_date(row[87:95]), _read_amount(row[95:110])
    darj = read_darj_return_guide(row) if form == "21" else None
    guide, codes = _guide(row, form, darj), _occurrences(row)
    settled = (form not in ("21", *_VEHICLE_FORMS) and confirmed and row[14:17] == "000" and codes == ("00",)
               and aligned_identifier(payer) and aligned_identifier(ours) and aligned_identifier(name)
               and day is not None and generated is not None and FIRST_BRL_DAY <= day <= generated
               and amount is not None and amount > 0 and _guide_matches(row, guide, form, day, amount)
               and ordinary_receipt(tax, b, debit, auth))
    return BradescoTaxReturnPayment(int(row[8:13]), row[14:17], payer, ours, name, day, amount, guide, row[110:230],
                                    codes, tax, b, debit, auth, settled, darj, b_records)


def _guide_identity(payment: BradescoTaxReturnPayment):
    return replace(payment.guide, revenue_code=payment.guide._numeric_revenue), payment.payment_date, payment.payment_amount


def parse_bradesco_tax_return(content: bytes, *, production: bool = False) -> BradescoTaxReturn:
    """Lê guias tributárias Multipag, inclusive DARJ N8 089/C/22/21/040 para conferência."""
    batch_reader = partial(
        read_collection_batch, principal="N", forms=_FORMS, payment_reader=_payment, batch_type=BradescoTaxReturnBatch,
        layout_versions={"21": "040"}, debit_indicators={"21": "  ", "25": "01", "26": "01", "27": "01"},
    )
    version, seq, generated, marker, candidate, batches = _read_multipag_return(
        content, production, batch_reader, "Esperado ao menos um lote de tributos Bradesco.",
    )
    if candidate:
        batches = unique_account_identities(batches, normalize=lambda field: field.lstrip(" "))
        batches = _check_duplicate_keys(batches, _guide_identity)
    return BradescoTaxReturn(version, seq, generated, marker, batches)
