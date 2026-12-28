"""TED Santander para conta poupança de outro banco."""

from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_santander import generate, remittance
from test_pagfor_santander_account_return import detail, make_batch, make_file


def _savings_ted(remittance):
    payment, = remittance.payments
    account = replace(payment.beneficiary.bank_account, bank_code="001", account_type="03")
    return replace(payment, beneficiary=replace(payment.beneficiary, bank_account=account),
                   transfer_method="TED", transfer_code="00010", clearing_house_code="018")


def test_external_savings_ted_preserves_pp_in_remittance_and_maintenance(remittance):
    payment = _savings_ted(remittance)
    generator = pagfor.SantanderPagForGenerator()
    included = generator.generate(replace(remittance, payments=(payment,)))
    assert not included.errors
    _, batch, a, b, total, _ = included.content.decode("ascii").splitlines()
    assert batch[8:16] == "C2003031"
    assert a[13:23] == "A000018001" and a[219:226] == "00010PP"
    assert b[13] == "B" and total[17:41] == "000004000000000000002513"
    for action, movement in (("block", "510"), ("unblock", "511"), ("cancel", "999")):
        entry = pagfor.SantanderScheduleInstruction(payment, "BANCO-1", action)
        result = generator.generate(replace(remittance, payments=(entry,)))
        assert not result.errors
        _, _, changed, same_b, _, _ = result.content.decode("ascii").splitlines()
        assert changed[14:17] == movement and changed[224:226] == "PP"
        assert changed[134:154] == "BANCO-1".ljust(20) and same_b == b


def test_savings_and_current_ted_can_share_batch(remittance):
    savings = _savings_ted(remittance)
    current = replace(savings, reference="CURRENT", beneficiary=replace(
        savings.beneficiary, bank_account=replace(savings.beneficiary.bank_account, account_type="01")))
    result = generate(replace(remittance, payments=(savings, current)))
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert rows[2][224:226] == "PP" and rows[4][224:226] == "  "
    assert rows[-2][17:41] == "000006000000000000005026"


@pytest.mark.parametrize(("changes", "field"), [
    ({"transfer_method": "DOC", "clearing_house_code": "700", "transfer_code": "07"}, "account_type"),
    ({"clearing_house_code": "810"}, "clearing_house_code"),
    ({"ispb": "12345678"}, "account_type"),
])
def test_external_savings_rejects_unsupported_routes(remittance, changes, field):
    result = generate(replace(remittance, payments=(replace(_savings_ted(remittance), **changes),)))
    assert result.content is None and result.errors[0].field == field


def test_external_savings_requires_b_identifying_beneficiary(remittance):
    payment = _savings_ted(remittance)
    address = pagfor.PostalAddress("Rua Um", "12", "Sao Paulo", "01001000", "SP")
    different = pagfor.SantanderConventionalSegmentB("12345678000195", address)
    for segments in ((), (different,)):
        wrapped = pagfor.SantanderConventionalSegmentBPayment(payment, segments)
        result = generate(replace(remittance, payments=(wrapped,)))
        assert result.content is None and result.errors[0].field == "segments_b"


def test_savings_ted_return_exposes_purpose_without_automatic_settlement():
    a = detail(p18="018001", p220="00010", p225="PP")
    b = record((1, "0330001300002B"), (18, "100052998224725"), (232, "N"))
    returned = pagfor.parse_santander_account_return(make_file(make_batch(a, b, form="03")), production=True)
    item = returned.batches[0].payments[0]
    assert item.purpose_complement == "PP"
    assert not item.is_settled
    ordinary = detail(p18="018001", p220="00010", p225="CC")
    item = pagfor.parse_santander_account_return(make_file(make_batch(ordinary, b, form="03")), production=True).batches[0].payments[0]
    assert item.purpose_complement == "CC" and item.is_settled
