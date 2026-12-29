from dataclasses import replace

import pytest

import pagfor
from pagfor_bb_return_fixtures import record
from test_pagfor_banrisul import remittance
from test_pagfor_banrisul_account_return import a, b, batch, content, z


def test_payroll_serializes_optional_purpose_and_multilot(remittance):
    first = pagfor.BanrisulPayrollPayment(remittance.payments[0], "12")
    second = pagfor.BanrisulPayrollPayment(replace(remittance.payments[0], reference="OUTRO"))
    payroll = replace(remittance, payments=(first, second))
    generator = pagfor.BanrisulPagForGenerator()
    result = generator.generate_payroll(payroll)
    assert result.errors == ()
    rows = result.content.decode("ascii").splitlines()
    assert rows[1][7:16] == "1C3001107"
    assert [row[224:226] for row in rows if row[7] == "3" and row[13] == "A"] == ["12", "  "]
    mixed = generator.generate_batches((remittance, payroll), operations=("include", "payroll"))
    assert mixed.errors == ()
    lines = mixed.content.decode("ascii").splitlines()
    assert [row[9:11] for row in lines if row[7] == "1"] == ["20", "30"]


def test_payroll_preserves_alphanumeric_identification_for_manual_review(remittance):
    company = replace(remittance.company, tax_id="12ABC34501DE35")
    payment = remittance.payments[0]
    payment = replace(payment, beneficiary=replace(payment.beneficiary, tax_id="23DEF45602FG42"))
    item = pagfor.BanrisulPayrollPayment(payment, "12")
    payroll = replace(remittance, company=company, payments=(item,))
    generator = pagfor.BanrisulPagForGenerator()

    original = generator.generate_payroll(payroll)
    cancellation = generator.generate_payroll_cancellation(
        replace(payroll, sequence=payroll.sequence + 1),
        original_agreement_code=company.agreement_code, last_file_sequence=payroll.sequence,
    )

    assert not original.errors and not cancellation.errors
    before, after = original.content.decode("ascii").splitlines(), cancellation.content.decode("ascii").splitlines()
    assert before[0][17:32] == before[1][17:32] == "212ABC34501DE35"
    assert before[3][17:32] == after[3][17:32] == "223DEF45602FG42"
    assert after[2][14:17] == "999"
    returned_b = bytearray(b())
    returned_b[17:32] = b"223DEF45602FG42"
    returned = batch(a(), bytes(returned_b), z(3))
    returned[0] = returned[0][:9] + b"30" + returned[0][11:]
    parsed = pagfor.parse_banrisul_return(content(returned), production=True, payment_file=True)
    received = parsed.batches[0].payments[0]
    assert received.beneficiary_document == "23DEF45602FG42"
    assert not received.is_settled


def test_payroll_optional_address_survives_cancellation_and_multilote(remittance):
    address = pagfor.PostalAddress("Rua das Flores", "12", "Porto Alegre", "90010123", "RS",
                                  complement="Sala 2", neighborhood="Centro")
    first = pagfor.BanrisulPayrollPayment(remittance.payments[0], "12", address)
    second = pagfor.BanrisulPayrollPayment(replace(remittance.payments[0], reference="OUTRO"))
    payroll = replace(remittance, payments=(first, second))
    generator = pagfor.BanrisulPagForGenerator()
    original = generator.generate_payroll(payroll)
    canceled = generator.generate_payroll_cancellation(
        replace(payroll, sequence=payroll.sequence + 1), original_agreement_code="0042", last_file_sequence=78,
    )
    mixed = generator.generate_batches((payroll,), operations=("payroll",))

    assert not original.errors and not canceled.errors and not mixed.errors
    before, after = original.content.decode("ascii").splitlines(), canceled.content.decode("ascii").splitlines()
    assert mixed.content == original.content
    expected = ("RUA DAS FLORES".ljust(30) + "00012" + "SALA 2".ljust(15) + "CENTRO".ljust(15)
                + "PORTO ALEGRE".ljust(20) + "90010123" + "RS")
    assert before[3][32:127] == after[3][32:127] == expected
    assert before[5][32:127] == " " * 30 + "00000" + " " * 50 + "0" * 8 + " " * 2


def test_payroll_invalid_address_rejects_batch_with_payment_reference(remittance):
    address = pagfor.PostalAddress("Rua", "1", "Cidade", "INVALIDO", "RS")
    item = pagfor.BanrisulPayrollPayment(remittance.payments[0], address=address)
    result = pagfor.BanrisulPagForGenerator().generate_payroll(replace(remittance, payments=(item,)))
    assert result.content is None
    assert (result.errors[0].field, result.errors[0].reference) == ("address.postal_code", item.payment.reference)


@pytest.mark.parametrize("purpose", ["06", "02", "00", "1", "XX"])
def test_payroll_rejects_unknown_purpose(remittance, purpose):
    item = pagfor.BanrisulPayrollPayment(remittance.payments[0], purpose)
    result = pagfor.BanrisulPagForGenerator().generate_payroll(replace(remittance, payments=(item,)))
    assert result.errors and result.errors[0].field == "purpose"


def test_payroll_return_remains_for_manual_reconciliation():
    rows = batch(a(), b(), z(3))
    original = pagfor.parse_banrisul_return(content(rows), production=True, payment_file=True)
    assert original.batches[0].payments[0].is_settled
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    data = content(rows)
    parsed = pagfor.parse_banrisul_payroll_return(data)
    assert parsed.batches[0].service == "30"
    assert not parsed.batches[0].payments[0].is_settled
    mixed = pagfor.parse_banrisul_return(data, production=True, payment_file=True)
    assert mixed.batch_types == ("payroll",)
    assert not mixed.batches[0].payments[0].is_settled


def test_payroll_return_exposes_conventional_b_and_notice_in_both_readers():
    complement = record((1, "0410001300002B"), (18, "223DEF45602FG42"), (33, "RUA CENTRAL"),
                        (63, "00012"), (68, "SALA 2"), (83, "CENTRO"), (98, "PORTO ALEGRE"),
                        (118, "90010123"), (126, "RS"), (128, "15122026"), (136, f"{12345:015d}"),
                        (211, "DOC-1"), (226, "0"), (227, "123456"), (233, "01234567"))
    rows = batch(a(p230="7"), complement, z(3))
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    payload = content(rows)
    direct = pagfor.parse_banrisul_payroll_return(payload).batches[0].payments[0]
    mixed = pagfor.parse_banrisul_return(payload, production=True, payment_file=True).batches[0].payments[0]

    for payment in (direct, mixed):
        beneficiary = payment.beneficiary
        assert (beneficiary.registration_type, beneficiary.registration_number) == ("2", "23DEF45602FG42")
        assert (beneficiary.street, beneficiary.address_number, beneficiary.address_complement) == ("RUA CENTRAL", "00012", "SALA 2")
        assert (beneficiary.district, beneficiary.city, beneficiary.postal_code, beneficiary.state) == ("CENTRO", "PORTO ALEGRE", "90010123", "RS")
        assert (beneficiary.document_code, beneficiary.occurrences, beneficiary.raw_occurrences) == ("DOC-1", (), complement[230:].decode("ascii"))
        assert payment.beneficiary_notice == "7" and payment.ispb == "01234567"
        assert payment.raw_b_complement == complement[14:].decode("ascii")
        assert not payment.is_settled


def test_payroll_return_without_b_and_pix_batch_do_not_expose_conventional_b():
    payroll = batch(a())
    payroll[0] = payroll[0][:9] + b"30" + payroll[0][11:]
    assert pagfor.parse_banrisul_payroll_return(content(payroll)).batches[0].payments[0].beneficiary is None
    pix = pagfor.parse_banrisul_return(content(batch(a(), b(), form="45"))).batches[0].payments[0]
    assert pix.beneficiary is None


def test_payroll_return_preserves_complete_authentication_record_in_both_readers():
    segment = bytearray(z(3))
    segment[54:55] = b"X"
    segment[73:78] = b"EXTRA"
    segment[93:101] = b"RESTO-Z!"
    rows = batch(a(), b(), bytes(segment))
    rows[0] = rows[0][:9] + b"30" + rows[0][11:]
    payload = content(rows)

    direct = pagfor.parse_banrisul_payroll_return(payload).batches[0].payments[0]
    mixed = pagfor.parse_banrisul_return(payload, production=True, payment_file=True).batches[0].payments[0]
    assert direct.authentication.raw_record == mixed.authentication.raw_record == segment.decode("ascii")
    assert direct.authentication.raw_record[54] == "X"
    assert direct.authentication == replace(direct.authentication, raw_record="")
    assert "RESTO-Z!" not in repr(direct.authentication)
    assert not direct.is_settled and not mixed.is_settled


def test_payroll_cancellation_preserves_original_details(remittance):
    generator = pagfor.BanrisulPagForGenerator()
    item = pagfor.BanrisulPayrollPayment(remittance.payments[0], "12")
    inclusion = replace(remittance, payments=(item,))
    original = generator.generate_payroll(inclusion)
    cancellation = replace(inclusion, sequence=inclusion.sequence + 1)
    result = generator.generate_payroll_cancellation(
        cancellation, original_agreement_code=inclusion.company.agreement_code,
        last_file_sequence=inclusion.sequence,
    )
    assert not original.errors and not result.errors
    old = original.content.decode("ascii").splitlines()
    new = result.content.decode("ascii").splitlines()
    assert new[1][7:16] == "1C3001107"
    assert new[2][14:17] == "999"
    assert new[2][:14] + "000" + new[2][17:] == old[2]
    assert new[3:] == old[3:]
    multi = generator.generate_batches(
        (cancellation,), operations=("cancel_payroll",),
        original_agreement_code=inclusion.company.agreement_code, last_file_sequence=inclusion.sequence,
    )
    assert not multi.errors and multi.content == result.content
    invalid = generator.generate_payroll_cancellation(
        cancellation, original_agreement_code=inclusion.company.agreement_code,
        last_file_sequence=inclusion.sequence + 1,
    )
    assert invalid.errors and not invalid.content
