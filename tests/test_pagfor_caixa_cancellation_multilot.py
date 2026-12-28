from dataclasses import replace
from datetime import date

import pytest

from pagfor import CaixaPagForConfig, CaixaPagForGenerator
from test_pagfor_caixa import boleto, concession, fgts, gps, order_payment, qr_boleto, remittance
from test_pagfor_caixa_payroll import payroll_remittance


def generator():
    return CaixaPagForGenerator(CaixaPagForConfig("07", "T"))


def cancel(lots, operations, agreement="001234010098", last_sequence=6):
    return generator().generate_cancellation_batches(
        lots, operations=operations, original_agreement_code=agreement, last_file_sequence=last_sequence,
    )


def test_combines_selected_nonconsecutive_cancellations_with_zero_totals(remittance, boleto):
    second = replace(remittance, payments=(replace(boleto, payer_reference="43"),))
    caixa = generator()
    options = {"original_agreement_code": "001234010098", "last_file_sequence": 6}
    originals = [caixa.generate_account_cancellation(remittance, **options),
                 caixa.generate_boleto_cancellation(second, **options)]
    assert all(not result.errors for result in originals)
    assert cancel((remittance,), ("account",)).content == originals[0].content
    result = cancel((remittance, second), ("account", "boleto"))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    first, last = [item.content.decode("ascii").splitlines() for item in originals]
    assert rows[1:-1] == first[1:-1] + [row[:3] + "0002" + row[7:] for row in last[1:-1]]
    assert rows[-1][17:35] == f"{2:06d}{len(rows):06d}000000"
    assert all(row[23:41] == "0" * 18 for row in rows if row[7] == "5")


def test_savings_and_current_cancellations_can_use_separate_lots(remittance):
    original, = remittance.payments
    savings = replace(original, reference="29", beneficiary=replace(
        original.beneficiary, bank_account=replace(original.beneficiary.bank_account, account_type="03"),
    ))
    savings_lot = replace(remittance, payments=(savings,))
    result = cancel((remittance, savings_lot), ("account", "account"))
    assert not result.errors
    rows = result.content.splitlines()
    assert [row[11:13] for row in rows if row[7:8] == b"1"] == [b"01", b"05"]
    assert [row[14:17] for row in rows if row[7:8] == b"3" and row[13:14] == b"A"] == [b"900", b"900"]
    assert all(row[23:41] == b"0" * 18 for row in rows if row[7:8] == b"5")


def test_repeated_original_reference_and_date_is_rejected_across_lots(remittance, boleto):
    duplicate = replace(remittance, payments=(boleto,))
    result = cancel((remittance, duplicate), ("account", "boleto"))
    assert result.content is None and result.errors[0].field == "payer_reference"
    next_day = replace(remittance, payments=(replace(boleto, payment_date=date(2026, 12, 16)),))
    assert not cancel((remittance, next_day), ("account", "boleto")).errors


def test_order_reference_cannot_repeat_even_on_another_date(remittance, order_payment):
    later = replace(order_payment, payment=replace(order_payment.payment, payment_date=date(2026, 12, 16)))
    first = replace(remittance, payments=(order_payment,))
    second = replace(remittance, payments=(later,))
    result = cancel((first, second), ("order", "order"))
    assert result.content is None and result.errors[0].field == "reference"


def test_invalid_lot_nsa_agreement_and_operation_are_atomic(remittance, boleto):
    second = replace(remittance, payments=(replace(boleto, barcode="bad"),))
    result = cancel((remittance, second), ("account", "boleto"))
    assert result.content is None and result.errors[0].field == "barcode"
    for agreement, sequence, field in (("001234010099", 6, "original_agreement_code"),
                                       ("001234010098", 5, "sequence")):
        result = cancel((remittance,), ("account",), agreement, sequence)
        assert result.content is None and result.errors[0].field == field
    for operations in ((), ("unknown",), ([],)):
        result = cancel((remittance,), operations)
        assert result.content is None and result.errors[0].field == "operations"


def test_pix_header_requires_a_separate_cancellation_file(remittance, qr_boleto):
    qr = replace(remittance, payments=(replace(qr_boleto, payer_reference="29"),))
    assert not cancel((qr,), ("boleto",)).errors
    result = cancel((remittance, qr), ("account", "boleto"))
    assert result.content is None and result.errors[0].field == "remittances"


@pytest.mark.parametrize("operation,fixture", [
    ("order", "order_payment"), ("concession", "concession"), ("fgts", "fgts"), ("tax", "gps"),
])
def test_other_supported_modalities_match_their_single_lot_generator(remittance, operation, fixture, request):
    lot = replace(remittance, payments=(request.getfixturevalue(fixture),))
    unit = getattr(generator(), f"generate_{operation}_cancellation")(
        lot, original_agreement_code="001234010098", last_file_sequence=6,
    )
    combined = cancel((lot,), (operation,))
    assert not unit.errors and not combined.errors
    assert combined.content == unit.content


def test_payroll_uses_its_original_commitment():
    lot = payroll_remittance()
    result = cancel((lot,), ("payroll",), agreement="001234020098")
    unit = generator().generate_payroll_cancellation(
        lot, original_agreement_code="001234020098", last_file_sequence=6,
    )
    assert not unit.errors and not result.errors
    assert result.content == unit.content
