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
    ("41", "A", "20", "040", 94, 135, 36), ("45", "A", "20", "040", 94, 135, 36),
    ("30", "J", "20", "030", 145, 216, 36), ("31", "J", "20", "030", 145, 216, 36),
    ("47", "J", "20", "030", 145, 216, 36), ("13", "O", "20", "030", 137, 216, 33),
    ("19", "O", "22", "030", 137, 216, 33),
    ("17", "N", "22", "030", 100, 216, 56), ("16", "N", "22", "030", 128, 216, 56),
    ("18", "N", "22", "030", 128, 216, 56), ("22", "N", "22", "030", 147, 216, 56),
    ("25", "N", "22", "030", 117, 216, 56), ("27", "N", "22", "030", 117, 216, 56),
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


@pytest.mark.parametrize("changes,field", [
    ({"our_number": ""}, "our_number"), ({"our_number": " " * 15}, "our_number"),
    ({"our_number": "0" * 15}, "our_number"), ({"our_number": " 000 00 "}, "our_number"),
    ({"our_number": "A" * 16}, "our_number"), ({"our_number": "x\ny"}, "our_number"),
    ({"payment_form": "99"}, "payment_form"), ({"payment_form": "21"}, "payment_form"),
    ({"payment_form": "26"}, "payment_form"), ({"action": "517"}, "action"),
    ({"action": "reschedule"}, "new_payment_date"),
    ({"action": "cancel", "new_payment_date": date(2026, 12, 15)}, "new_payment_date"),
    ({"action": "reschedule", "new_payment_date": "2026-12-15"}, "new_payment_date"),
])
def test_invalid_schedule_instruction_returns_diagnostic(changes, field):
    command = replace(pagfor.ItauScheduleInstruction("01", "DoBanco", "cancel"), **changes)
    result = generate(command)
    assert result.content is None and [err.field for err in result.errors] == [field]


def test_maintenance_requires_same_form_and_does_not_mix_inclusions():
    first = pagfor.ItauScheduleInstruction("01", "DoBanco", "cancel")
    different = replace(first, payment_form="41", our_number="outro")
    inclusion = pagfor.PixTransferPayment(pagfor.IdentifiedParty("Ana", "01234567890"),
                                          date(2026, 12, 10), Decimal("1.00"), "nova", "+5511999999999")
    for items, field in (((first, different), "payment_form"), ((first, inclusion), "payments"),
                         ((inclusion, first), "payments")):
        result = generate(*items)
        assert result.content is None and result.errors[0].field == field
