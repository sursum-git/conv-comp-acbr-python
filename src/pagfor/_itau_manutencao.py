"""Movimentos 517, 519 e 999 do SISPAG. As posições seguem as tabelas do manual (base 1)."""

from dataclasses import dataclass

from ._cnab240 import _InvalidField, _cents, _date_field, _identifier
from .models import ItauScheduleInstruction


@dataclass(frozen=True, slots=True)
class _ScheduleLayout:
    segment: str
    date_start: int
    amount_start: int
    amount_width: int
    numeric_fields: tuple[tuple[int, int], ...]


# Os campos numéricos não utilizados recebem zeros. Os alfanuméricos recebem espaços.
_ACCOUNT = _ScheduleLayout("A", 94, 120, 15, ((18, 23), (94, 101), (115, 134), (155, 177), (198, 217)))
_BOLETO = _ScheduleLayout("J", 145, 153, 15, ((18, 61), (92, 182)))
_COLLECTION = _ScheduleLayout("O", 137, 122, 15, ((96, 103), (107, 159), (163, 171)))
_VEHICLE = _ScheduleLayout("N", 117, 95, 14, ((18, 19), (24, 51), (54, 58), (67, 124), (154, 165)))
_DARJ = _ScheduleLayout("N", 142, 120, 14, ((18, 24), (39, 62), (64, 155)))
_LAYOUTS = {
    **dict.fromkeys(("01", "02", "03", "05", "06", "10", "32", "41", "43", "45", "60"), _ACCOUNT),
    **dict.fromkeys(("30", "31", "47"), _BOLETO),
    **dict.fromkeys(("13", "19", "91"), _COLLECTION),
    "17": _ScheduleLayout("N", 100, 86, 14, ((18, 107),)),  # GPS
    "16": _ScheduleLayout("N", 128, 106, 14, ((18, 24), (39, 135))),  # DARF
    "18": _ScheduleLayout("N", 128, 106, 14, ((18, 24), (39, 59), (64, 135))),  # DARF Simples
    "22": _ScheduleLayout("N", 147, 125, 14, ((18, 154),)),  # GARE-SP ICMS
    "21": _DARJ,  # DARJ
    "25": _VEHICLE, "26": _VEHICLE, "27": _VEHICLE,  # IPVA, licenciamento e DPVAT
    "35": _ScheduleLayout("N", 144, 152, 14, ((18, 38), (87, 113), (144, 165))),  # FGTS
}


def _detail(instruction: ItauScheduleInstruction, sequence: int, layout: _ScheduleLayout) -> str:
    number = _identifier(instruction.our_number, 15, "our_number")
    if not number.strip(" 0"):
        raise _InvalidField("our_number", "Informe o Nosso Número atribuído pelo Itaú no retorno.")
    if instruction.action == "cancel" and instruction.payment_form in ("45", "47"):
        raise _InvalidField("action", "O Itaú não permite cancelar Pix agendado por arquivo.")
    line = [" "] * 240
    for start, end in layout.numeric_fields:
        line[start - 1:end] = "0" * (end - start + 1)
    if instruction.payment_form == "32":
        # A da liquidação eletrônica contém campos numéricos próprios.
        line[104:119] = "0" * 15
        line[177:191] = "0" * 14
        line[217] = "0"
    if instruction.action == "change_amount":
        movement = "517"
        if instruction.new_payment_date is not None:
            raise _InvalidField("new_payment_date", "Na alteração de valor, omita a nova data de pagamento.")
        cents = _cents(
            instruction.new_payment_amount,
            "new_payment_amount",
            integer_digits=layout.amount_width - 2,
        )
        line[layout.amount_start - 1:layout.amount_start - 1 + layout.amount_width] = f"{cents:0{layout.amount_width}d}"
    elif instruction.action == "reschedule":
        movement = "519"
        if instruction.new_payment_amount is not None:
            raise _InvalidField("new_payment_amount", "No reagendamento, omita o novo valor de pagamento.")
        line[layout.date_start - 1:layout.date_start + 7] = _date_field(instruction.new_payment_date, "new_payment_date")
    elif instruction.action == "cancel":
        movement = "999"
        if instruction.new_payment_date is not None:
            raise _InvalidField("new_payment_date", "Na exclusão, omita a nova data de pagamento.")
        if instruction.new_payment_amount is not None:
            raise _InvalidField("new_payment_amount", "Na exclusão, omita o novo valor de pagamento.")
    else:
        raise _InvalidField("action", "Informe cancel para excluir, reschedule para alterar a data ou change_amount para alterar o valor.")
    line[:17] = f"34100013{sequence:05d}{layout.segment}{movement}"
    start = 134 if layout.segment == "A" else 215
    line[start:start + 15] = number
    return "".join(line)


def _schedule_details(payments: tuple) -> tuple[list[str], str, str, str, str]:
    form = payments[0].payment_form
    payroll = payments[0].payroll
    if type(payroll) is not bool:
        raise _InvalidField("payroll", "Informe payroll como booleano.")
    if (payroll and form not in ("01", "60")) or (not payroll and form == "60"):
        raise _InvalidField("payment_form", "A folha exige forma 01 ou 60; a forma 60 exige payroll=True.")
    layout = _LAYOUTS.get(form) if isinstance(form, str) else None
    if layout is None:
        error = _InvalidField("payment_form", "Informe a forma original de pagamento coberta pela manutenção SISPAG.")
        error.reference = getattr(payments[0], "our_number", None)
        raise error
    details = []
    for sequence, instruction in enumerate(payments, 1):
        try:
            if not isinstance(instruction, ItauScheduleInstruction):
                raise _InvalidField("payments", "Separe a manutenção das inclusões em lotes distintos.")
            if type(instruction.payroll) is not bool or instruction.payroll != payroll:
                raise _InvalidField("payroll", "Separe as instruções de folha das demais instruções.")
            if instruction.payment_form != form:
                raise _InvalidField("payment_form", "Separe as formas originais de pagamento em lotes distintos.")
            details.append(_detail(instruction, sequence, layout))
        except _InvalidField as err:
            err.reference = getattr(instruction, "our_number", None)
            raise
    total_width = 56 if payroll else {"A": 36, "J": 36, "O": 33, "N": 56}[layout.segment]
    totals = ("0" * total_width).ljust(217)
    service = "30" if payroll else "22" if layout.segment == "N" or form in ("19", "91") else "20"
    return details, service, form, "040" if layout.segment == "A" else "030", totals
