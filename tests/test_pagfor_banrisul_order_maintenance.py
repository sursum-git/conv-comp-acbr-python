"""Manutenção de OP Banrisul a partir de dados fictícios originais."""

from dataclasses import replace
from datetime import date

import pytest

import pagfor
from test_pagfor_banrisul import order_payment, remittance


@pytest.mark.parametrize(("action", "movement"), [("cancel", "999"), ("reschedule", "519")])
def test_order_maintenance_preserves_original_fields_and_totals(remittance, order_payment, action, movement):
    generator = pagfor.BanrisulPagForGenerator()
    original = generator.generate(replace(remittance, payments=(order_payment,))).content.decode("ascii").splitlines()
    day = date(2026, 12, 18) if action == "reschedule" else None
    entry = pagfor.BanrisulOrderScheduleInstruction(order_payment, action, day)
    result = generator.generate_order_maintenance(replace(remittance, payments=(entry,)),
                                                    original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][8:16] == "C2010107" and rows[2][14:17] == movement
    assert rows[2][17:93] == original[2][17:93] and rows[2][101:] == original[2][101:]
    assert rows[2][93:101] == ("18122026" if day else "15122026")
    assert rows[3] == original[3]
    assert rows[-2][17:41] == original[-2][17:41]
    assert rows[-1][17:29] == "000001000006"


@pytest.mark.parametrize(("action", "movement"), [("cancel", "999"), ("reschedule", "519")])
def test_order_preserves_alphanumeric_cnpj_in_inclusion_and_maintenance(remittance, order_payment, action, movement):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    beneficiary = replace(order_payment.beneficiary, tax_id="23DEF45602FG42")
    payment = replace(order_payment, beneficiary=beneficiary)
    generator = pagfor.BanrisulPagForGenerator()
    original = generator.generate(replace(remittance, company=company, payments=(payment,)))
    day = date(2026, 12, 18) if action == "reschedule" else None
    entry = pagfor.BanrisulOrderScheduleInstruction(payment, action, day)
    result = generator.generate_order_maintenance(replace(remittance, company=company, payments=(entry,)),
                                                   original_agreement_code="0042", last_file_sequence=77)

    assert not original.errors and not result.errors
    before, after = original.content.decode("ascii").splitlines(), result.content.decode("ascii").splitlines()
    assert before[0][17:32] == before[1][17:32] == "212ABC34501DE35"
    assert after[0][17:32] == after[1][17:32] == "212ABC34501DE35"
    assert before[3][17:32] == after[3][17:32] == "223DEF45602FG42"
    assert after[2][14:17] == movement


def test_order_maintenance_validates_actions_dates_and_identity(remittance, order_payment):
    generator = pagfor.BanrisulPagForGenerator()
    entry = pagfor.BanrisulOrderScheduleInstruction(order_payment, "cancel")
    for entries, field in (
        ((replace(entry, action="bad"),), "action"),
        ((replace(entry, action="reschedule"),), "new_payment_date"),
        ((replace(entry, action="reschedule", new_payment_date=date(2026, 12, 9)),), "new_payment_date"),
        ((replace(entry, new_payment_date=date(2026, 12, 18)),), "new_payment_date"),
        ((entry, entry), "reference"),
        ((entry, order_payment), "payments"),
    ):
        result = generator.generate_order_maintenance(replace(remittance, payments=entries),
                                                       original_agreement_code="0042", last_file_sequence=77)
        assert result.content is None and result.errors[0].field == field
    result = generator.generate_order_maintenance(replace(remittance, payments=(entry,)),
                                                   original_agreement_code="0043", last_file_sequence=77)
    assert result.content is None and result.errors[0].field == "original_agreement_code"
    assert generator.generate(replace(remittance, payments=(entry,))).content is None


def test_order_maintenance_multilot_and_repeated_reference(remittance, order_payment):
    generator = pagfor.BanrisulPagForGenerator()
    entry = pagfor.BanrisulOrderScheduleInstruction(order_payment, "cancel")
    lot = replace(remittance, payments=(entry,))
    other = replace(remittance, payments=(replace(entry, original_payment=replace(order_payment, reference="OP-2")),))
    result = generator.generate_batches((lot, other), operations=("maintain_order", "maintain_order"),
                                        original_agreement_code="0042", last_file_sequence=77)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][3:17] == "0001300001A999" and rows[6][3:17] == "0002300001A999"
    assert rows[-1][17:29] == f"000002{len(rows):06d}"
    result = generator.generate_batches((lot, lot), operations=("maintain_order", "maintain_order"),
                                        original_agreement_code="0042", last_file_sequence=77)
    assert result.content is None and result.errors[0].field == "reference"
