from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pagfor
import pytest


def generate(*instructions):
    company = pagfor.Company("Empresa", "12345678000195", pagfor.BankAccount("341", "1", " ", "234", "5"), "")
    remittance = pagfor.PaymentRemittance(company, 1, datetime(2026, 12, 1), instructions)
    return pagfor.ItauPagForGenerator().generate(remittance)


@pytest.mark.parametrize("form,segment,service,version,date_start,our_start,zero_total", [
    ("01", "A", "20", "040", 94, 135, 36), ("03", "A", "20", "040", 94, 135, 36),
    ("05", "A", "20", "040", 94, 135, 36), ("06", "A", "20", "040", 94, 135, 36),
    ("10", "A", "20", "040", 94, 135, 36),
    ("41", "A", "20", "040", 94, 135, 36), ("43", "A", "20", "040", 94, 135, 36),
    ("30", "J", "20", "030", 145, 216, 36), ("31", "J", "20", "030", 145, 216, 36),
    ("13", "O", "20", "030", 137, 216, 33),
    ("19", "O", "22", "030", 137, 216, 33),
    ("91", "O", "22", "030", 137, 216, 33),
    ("17", "N", "22", "030", 100, 216, 56), ("16", "N", "22", "030", 128, 216, 56),
    ("18", "N", "22", "030", 128, 216, 56), ("22", "N", "22", "030", 147, 216, 56),
    ("25", "N", "22", "030", 117, 216, 56), ("27", "N", "22", "030", 117, 216, 56),
    ("21", "N", "22", "030", 142, 216, 56), ("26", "N", "22", "030", 117, 216, 56),
    ("35", "N", "22", "030", 144, 216, 56),
])
def test_cancel_and_reschedule_have_one_physical_record_each(form, segment, service, version, date_start,
                                                            our_start, zero_total):
    cancel = pagfor.ItauScheduleInstruction(form, "0000Ab123456789", "cancel")
    reschedule = pagfor.ItauScheduleInstruction(form, "Ab19", "reschedule", date(2026, 12, 15))
    result = generate(cancel, reschedule)
    assert result.errors == ()
    *rows, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(row) for row in rows] == [240] * 6
    header, batch, first, second, subtotal, trailer = rows
    assert header[14:17] == "081" and batch[:17] == "34100011C" + service + form + version + " "
    assert batch[212:220] == "0" * 8 and batch[222:230] == " " * 8
    assert first[:17] == "3410001300001" + segment + "999"
    assert second[:17] == "3410001300002" + segment + "519"
    assert first[our_start - 1:our_start + 14] == cancel.our_number
    assert second[our_start - 1:our_start + 14] == reschedule.our_number.ljust(15)
    assert first[date_start - 1:date_start + 7] == "00000000"
    assert second[date_start - 1:date_start + 7] == "15122026"
    assert subtotal[17:] == "000004" + "0" * zero_total + " " * (217 - zero_total)
    assert trailer[17:] == "000001000006" + " " * 211
    if segment == "A":
        assert first[17:134] == "0" * 6 + " " * 70 + "0" * 8 + " " * 13 + "0" * 20
        assert first[149:] == " " * 5 + "0" * 23 + " " * 20 + "0" * 20 + " " * 23
    elif segment == "J":
        assert first[17:215] == "0" * 44 + " " * 30 + "0" * 91 + " " * 33
    elif segment == "O":
        assert first[17:215] == " " * 78 + "0" * 8 + " " * 3 + "0" * 53 + " " * 3 + "0" * 9 + " " * 44
    elif form in ("16", "18"):
        assert first[24:38] == " " * 14 and first[135:215] == " " * 80
    elif form == "21":
        assert first[17:24] == "0" * 7 and first[24:38] == " " * 14
        assert first[38:62] == "0" * 24 and first[62] == " "
        assert first[63:155] == "0" * 92 and first[155:215] == " " * 60


@pytest.mark.parametrize("form,segment", [("45", "A"), ("47", "J")])
def test_pix_cancellation_is_rejected_without_affecting_other_instructions(form, segment):
    cancel = pagfor.ItauScheduleInstruction(form, "NossoNumero", "cancel")
    result = generate(cancel)
    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("action", "NossoNumero")]
    reschedule = pagfor.ItauScheduleInstruction(form, "NossoNumero", "reschedule", date(2026, 12, 15))
    result = generate(reschedule)
    assert not result.errors
    assert result.content.decode("ascii").splitlines()[2][13:17] == segment + "519"
    changed = generate(replace(cancel, action="change_amount", new_payment_amount=Decimal("125.50")))
    assert not changed.errors
    detail = changed.content.decode("ascii").splitlines()[2]
    start = 119 if form == "45" else 152
    assert detail[13:17] == segment + "517"
    assert detail[start:start + 15] == "000000000012550"


@pytest.mark.parametrize("changes,field", [
    ({"our_number": ""}, "our_number"), ({"our_number": " " * 15}, "our_number"),
    ({"our_number": "0" * 15}, "our_number"), ({"our_number": " 000 00 "}, "our_number"),
    ({"our_number": "A" * 16}, "our_number"), ({"our_number": "x\ny"}, "our_number"),
    ({"payment_form": "99"}, "payment_form"), ({"action": "517"}, "action"),
    ({"action": "reschedule"}, "new_payment_date"),
    ({"action": "cancel", "new_payment_date": date(2026, 12, 15)}, "new_payment_date"),
    ({"action": "reschedule", "new_payment_date": "2026-12-15"}, "new_payment_date"),
])
def test_invalid_schedule_instruction_returns_diagnostic(changes, field):
    command = replace(pagfor.ItauScheduleInstruction("01", "DoBanco", "cancel"), **changes)
    result = generate(command)
    assert result.content is None and [err.field for err in result.errors] == [field]


@pytest.mark.parametrize("payment_form", ["99"])
def test_unsupported_first_schedule_form_preserves_reference(payment_form):
    command = pagfor.ItauScheduleInstruction(payment_form, "DoBanco", "change_amount", new_payment_amount=Decimal("1.00"))

    result = generate(command)

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("payment_form", "DoBanco")]


def test_maintenance_requires_same_form_and_does_not_mix_inclusions():
    first = pagfor.ItauScheduleInstruction("01", "DoBanco", "cancel")
    different = replace(first, payment_form="41", our_number="outro")
    inclusion = pagfor.PixTransferPayment(pagfor.IdentifiedParty("Ana", "01234567890"),
                                          date(2026, 12, 10), Decimal("1.00"), "nova", "+5511999999999")
    for items, field in (((first, different), "payment_form"), ((first, inclusion), "payments"),
                         ((inclusion, first), "payments")):
        result = generate(*items)
        assert result.content is None and result.errors[0].field == field


@pytest.mark.parametrize("form,segment,amount_start,amount_end,our_start", [
    ("01", "A", 120, 134, 135),
    ("03", "A", 120, 134, 135),
    ("05", "A", 120, 134, 135),
    ("06", "A", 120, 134, 135),
    ("10", "A", 120, 134, 135),
    ("41", "A", 120, 134, 135),
    ("43", "A", 120, 134, 135),
    ("30", "J", 153, 167, 216),
    ("31", "J", 153, 167, 216),
    ("13", "O", 122, 136, 216),
    ("19", "O", 122, 136, 216),
    ("91", "O", 122, 136, 216),
    ("17", "N", 86, 99, 216),
    ("16", "N", 106, 119, 216),
    ("18", "N", 106, 119, 216),
    ("22", "N", 125, 138, 216),
    ("25", "N", 95, 108, 216),
    ("27", "N", 95, 108, 216),
    ("21", "N", 120, 133, 216),
    ("26", "N", 95, 108, 216),
    ("35", "N", 152, 165, 216),
])
def test_change_amount_only_updates_movement_and_value(form, segment, amount_start, amount_end, our_start):
    cancel = pagfor.ItauScheduleInstruction(form, "Nosso517", "cancel")
    change_amount = replace(cancel, action="change_amount", new_payment_amount=Decimal("125.50"))

    canceled = generate(cancel)
    changed = generate(change_amount)
    assert canceled.errors == changed.errors == ()
    reference = canceled.content.decode("ascii").split("\r\n")[2]
    detail = changed.content.decode("ascii").split("\r\n")[2]

    assert len(detail) == 240
    assert detail[:17] == "3410001300001" + segment + "517"
    assert detail[our_start - 1:our_start + 14] == "Nosso517       "
    assert detail[amount_start - 1:amount_end] == "12550".zfill(amount_end - amount_start + 1)
    assert detail[17:amount_start - 1] == reference[17:amount_start - 1]
    assert detail[amount_end:] == reference[amount_end:]


def test_change_amount_can_share_maintenance_batch_with_reschedule_and_cancel():
    change_amount = pagfor.ItauScheduleInstruction("01", "NovoValor", "change_amount", None, Decimal("125.50"))
    reschedule = pagfor.ItauScheduleInstruction("01", "NovaData", "reschedule", date(2026, 12, 15))
    cancel = pagfor.ItauScheduleInstruction("01", "Cancelar", "cancel")

    result = generate(change_amount, reschedule, cancel)

    assert result.errors == ()
    *rows, end = result.content.decode("ascii").split("\r\n")
    assert end == "" and [len(row) for row in rows] == [240] * 7
    _, _, first, second, third, subtotal, trailer = rows
    assert [row[7:17] for row in (first, second, third)] == ["300001A517", "300002A519", "300003A999"]
    assert subtotal[17:] == "000005" + "0" * 36 + " " * 181
    assert trailer[17:] == "000001000007" + " " * 211


@pytest.mark.parametrize("form,value", [
    ("01", None),
    ("01", Decimal("0")),
    ("01", Decimal("-1")),
    ("01", Decimal("1.001")),
    ("01", 1),
    ("01", 1.0),
    ("01", "1.00"),
    ("01", Decimal("NaN")),
    ("01", Decimal("Infinity")),
    ("01", Decimal("10000000000000.00")),
    ("17", Decimal("1000000000000.00")),
])
def test_change_amount_rejects_invalid_new_value(form, value):
    command = pagfor.ItauScheduleInstruction(form, "Nosso517", "change_amount", new_payment_amount=value)

    result = generate(command)

    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("new_payment_amount", "Nosso517")]


@pytest.mark.parametrize("form,amount_start,amount_end,value,expected", [
    ("01", 120, 134, Decimal("9999999999999.99"), "999999999999999"),
    ("17", 86, 99, Decimal("999999999999.99"), "99999999999999"),
])
def test_change_amount_accepts_value_that_fills_layout(form, amount_start, amount_end, value, expected):
    command = pagfor.ItauScheduleInstruction(form, "Nosso517", "change_amount", new_payment_amount=value)

    result = generate(command)

    assert result.errors == ()
    detail = result.content.decode("ascii").split("\r\n")[2]
    assert detail[amount_start - 1:amount_end] == expected


@pytest.mark.parametrize("action,new_date,new_amount,field", [
    ("change_amount", date(2026, 12, 15), Decimal("125.50"), "new_payment_date"),
    ("reschedule", date(2026, 12, 15), Decimal("125.50"), "new_payment_amount"),
    ("cancel", None, Decimal("125.50"), "new_payment_amount"),
])
def test_maintenance_actions_reject_incompatible_fields(action, new_date, new_amount, field):
    command = pagfor.ItauScheduleInstruction("01", "Nosso517", action, new_date, new_amount)

    result = generate(command)

    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [(field, "Nosso517")]


def test_change_amount_invalid_second_instruction_discards_remittance():
    first = pagfor.ItauScheduleInstruction("17", "Primeiro", "change_amount", new_payment_amount=Decimal("100.00"))
    second = replace(first, our_number="Segundo", new_payment_amount=Decimal("1000000000000.00"))

    result = generate(first, second)

    assert result.content is None
    assert [(err.field, err.reference) for err in result.errors] == [("new_payment_amount", "Segundo")]
