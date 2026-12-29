import pagfor
import pytest

from test_pagfor_santander_account_return import detail, make_batch, make_file, payment_account_complement
from test_pagfor_santander_payroll_return import a as payroll_a, b as payroll_b, payroll_batch, payroll_file


@pytest.mark.parametrize(("service", "form"), [("20", "03"), ("20", "45"), ("23", "03")])
def test_santander_return_exposes_purpose_and_original_a(service, form):
    row = detail(p220="00005", p225="CC", p230="3")
    extra = (payment_account_complement(sequence=2),) if service == "23" else ()
    payment = pagfor.parse_santander_account_return(
        make_file(make_batch(row, *extra, service=service, form=form)), production=True,
    ).batches[0].payments[0]

    assert payment.raw_segment_a == row.decode("latin-1")
    assert payment.ted_purpose == "00005"
    assert payment.purpose_complement == "CC"
    assert payment.beneficiary_notice == ("3" if service == "20" else None)


def test_santander_payroll_keeps_original_a_without_ted_interpretation():
    row = payroll_a(p220="00005")
    payment = pagfor.parse_santander_payroll_return(
        payroll_file(payroll_batch(row, payroll_b())), production=True,
    ).batches[0].payments[0]

    assert payment.raw_segment_a == row.decode("latin-1")
    assert payment.ted_purpose is None
    assert payment.beneficiary_notice is None
    assert not payment.is_settled


def test_santander_judicial_return_keeps_message_even_when_interpreted():
    row = detail(p18="018001", p178="JUD" + "1" * 18 + "2" * 14 + "00000", p220="00012")
    payment = pagfor.parse_santander_account_return(
        make_file(make_batch(row, form="03")), production=True,
    ).batches[0].payments[0]

    assert payment.judicial is not None
    assert payment.ted_purpose == "00012"
    assert payment.raw_segment_a == row.decode("latin-1")
    assert not payment.is_settled
