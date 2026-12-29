from datetime import date
from decimal import Decimal

import pagfor
import pytest

from pagfor_bb_return_fixtures import record
from test_pagfor_caixa_concession_return import PROTOCOL, REFERENCE, batch, content, z


def n(sequence=1, lot=1, form="16", **changes):
    fields = {
        1: f"104{lot:04d}3{sequence:05d}N000", 18: REFERENCE, 58: "Comércio Sul",
        88: "15122026", 96: "000000000012345", 111: "  0211" if form == "16" else "  2100", 117: "01",
        119: "12345678000195", 133: form, 231: "00",
    }
    if form == "16":
        fields.update({135: "30112026", 143: "00000000000000042", 160: "000000000010000",
                       175: "000000000002000", 190: "000000000000345", 205: "18122026"})
    else:
        fields.update({135: "112026", 141: "000000000010000", 156: "000000000002000", 171: "000000000000345"})
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def n4(sequence=1, lot=1, form="22", **changes):
    fields = {
        1: f"104{lot:04d}3{sequence:05d}N000", 18: REFERENCE, 58: "Comércio Sul",
        88: "15122026", 96: "000000000012345",
        111: f"N4-CAIXA-RETORNO-{form}-SEM-CONTRATO".ljust(120), 133: form, 231: "00",
    }
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def n567(sequence=1, lot=1, form="25", **changes):
    fields = {
        1: f"104{lot:04d}3{sequence:05d}N000", 18: REFERENCE, 58: "Comércio Sul",
        88: "15122026", 96: "000000000012345",
        111: "00123402" + "00052998224725" + form,
        135: "2026" + "123456789" + "SP" + "35503" + "ABC1234", 231: "00",
    }
    vehicle_tail = "5" if form == "27" else "3" if form == "25" else "5" + "1"
    fields[162] = vehicle_tail + "123456789012"
    fields.update((int(key[1:]), value) for key, value in changes.items())
    return record(*fields.items())


def file(*details, form="16", total=12345, **options):
    return content(batch(*details, form=form, total=total), **options)


@pytest.mark.parametrize("form", ["16", "17"])
def test_caixa_tax_return_preserves_both_guides_and_their_receipts(form):
    payload = file(n(form=form), z(), form=form)
    result = pagfor.parse_caixa_tax_return(payload, production=True)
    assert isinstance(result, pagfor.CaixaTaxReturn)
    assert (result.file_version, result.file_sequence, result.environment) == ("080", 22, "P")
    group, = result.batches
    assert (group.agreement_code, group.form, group.total_amount) == ("001234010098", form, Decimal("123.45"))
    payment, = group.payments
    assert isinstance(payment, pagfor.CaixaTaxReturnPayment)
    assert (payment.sequence, payment.movement, payment.payer_reference, payment.our_number) == (1, "000", REFERENCE, "")
    assert (payment.taxpayer_name, payment.payment_date, payment.payment_amount) == ("Comércio Sul", date(2026, 12, 15), Decimal("123.45"))
    guide = payment.guide
    assert (guide.revenue_code, guide.registration_type, guide.registration_number, guide.tax_code) == (
        "  0211" if form == "16" else "  2100", "01", "12345678000195", form,
    )
    assert guide.principal == Decimal("100")
    if form == "16":
        assert (guide.period, guide.reference, guide.due_date) == ("30112026", "00000000000000042", date(2026, 12, 18))
        assert (guide.penalty, guide.interest) == (Decimal("20"), Decimal("3.45"))
    else:
        assert (guide.period, guide.other_entities, guide.monetary_update) == ("112026", Decimal("20"), Decimal("3.45"))
    assert payment.authentication.protocol == PROTOCOL and payment.authentication.sequence == 2
    assert payment.is_settled
    assert not pagfor.parse_caixa_tax_return(payload).batches[0].payments[0].is_settled


@pytest.mark.parametrize("form", ["22", "23", "24"])
def test_caixa_gare_sp_return_keeps_n4_structural_only_even_in_production(form):
    detail = n4(form=form)
    result = pagfor.parse_caixa_tax_return(file(detail, form=form), production=True)

    group, = result.batches
    payment, = group.payments
    assert (group.form, group.total_amount) == (form, Decimal("123.45"))
    assert (payment.sequence, payment.movement, payment.payer_reference, payment.our_number) == (
        1, "000", REFERENCE, "",
    )
    assert (payment.taxpayer_name, payment.payment_date, payment.payment_amount) == (
        "Comércio Sul", date(2026, 12, 15), Decimal("123.45"),
    )
    assert payment.guide is None
    assert payment.raw_guide == detail[110:230].decode("latin-1")
    assert payment.authentication is None and not payment.is_settled


@pytest.mark.parametrize("kind", ["B", "W", "Z"])
def test_caixa_gare_sp_return_requires_matching_n4_form_and_no_unconfirmed_complements(kind):
    with pytest.raises(ValueError, match="N4"):
        pagfor.parse_caixa_tax_return(file(n4(p133="24"), form="22"), production=True)

    complement = z() if kind == "Z" else record((1, f"1040001300002{kind}"))
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(n4(), complement, form="22"), production=True)

    with pytest.raises(ValueError, match="detalhe 1"):
        pagfor.parse_caixa_tax_return(file(n4(sequence=2), form="22"), production=True)


def test_caixa_gare_sp_return_preserves_each_physical_n4_without_reconciliation():
    first = n4(p18="28")
    second = n4(sequence=2, p18="29", p96="000000000000100", p111="SEGUNDO-N4".ljust(120))
    result = pagfor.parse_caixa_tax_return(file(first, second, form="22", total=12445), production=True)

    group, = result.batches
    assert group.total_amount == Decimal("124.45")
    assert [payment.payer_reference for payment in group.payments] == ["28", "29"]
    assert [payment.raw_guide for payment in group.payments] == [
        first[110:230].decode("latin-1"), second[110:230].decode("latin-1"),
    ]
    assert all(payment.guide is None and not payment.is_settled for payment in group.payments)


@pytest.mark.parametrize(("form", "option", "withdrawal"), [
    ("25", "3", None), ("27", "5", None), ("26", "5", "1"),
])
def test_caixa_vehicle_tax_return_is_structural_and_never_settles(form, option, withdrawal):
    """Catches N5--N7 being rejected or accidentally settling a Caixa payment."""
    result = pagfor.parse_caixa_tax_return(file(n567(form=form), form=form), production=True)

    batch_result, = result.batches
    item, = batch_result.payments
    assert (batch_result.form, batch_result.total_amount) == (form, Decimal("123.45"))
    assert item.authentication is None and item.is_settled is False
    assert (item.guide.tax_code, item.guide.revenue_code) == (form, "001234")
    assert (item.guide.registration_type, item.guide.registration_number) == ("02", "00052998224725")
    assert isinstance(item.guide.vehicle, pagfor.CaixaTaxReturnVehicle)
    assert (
        item.guide.vehicle.exercise, item.guide.vehicle.renavam, item.guide.vehicle.state,
        item.guide.vehicle.municipality, item.guide.vehicle.plate, item.guide.vehicle.payment_option,
        item.guide.vehicle.withdrawal_option, item.guide.vehicle.new_renavam,
    ) == ("2026", "123456789", "SP", "35503", "ABC1234", option, withdrawal, "123456789012")


def test_caixa_vehicle_tax_return_preserves_each_physical_n_and_total_for_conference():
    """Catches a second N5 being lost or producing a financial settlement candidate."""
    first = n567(p18="28")
    second = n567(sequence=2, p18="29", p96="000000000000100")

    group, = pagfor.parse_caixa_tax_return(
        file(first, second, form="25", total=12445), production=True,
    ).batches

    assert group.total_amount == Decimal("124.45")
    assert [payment.payer_reference for payment in group.payments] == ["28", "29"]
    assert [payment.guide.vehicle.payment_option for payment in group.payments] == ["3", "3"]
    assert all(payment.authentication is None and not payment.is_settled for payment in group.payments)


@pytest.mark.parametrize("kind", ["B", "W", "Z"])
def test_caixa_vehicle_tax_return_requires_matching_form_and_n_only(kind):
    """Catches a vehicle N under another form or with unsupported Caixa complements."""
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(n567(form="25"), form="26"), production=True)

    complement = z() if kind == "Z" else record((1, f"1040001300002{kind}"))
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(n567(), complement, form="25"), production=True)


def test_caixa_darf_accepts_numeric_cpf_and_unassigned_tax_reference():
    detail = n(p117="02", p119="00052998224725", p143="0" * 17)
    payment, = pagfor.parse_caixa_tax_return(file(detail, z()), production=True).batches[0].payments
    assert payment.guide.registration_number == "00052998224725"
    assert payment.guide.reference == "0" * 17
    assert payment.is_settled


@pytest.mark.parametrize("details, options", [
    ((n(),), {}), ((n(), z()), {"environment": "T"}), ((n(p231="BD"), z()), {}),
    ((n(p1="1040001300001N900", p231="BF"), z()), {"total": 0}),
    ((n(p231="0001"), z()), {}), ((n(p38="NUMERO DO BANCO"), z()), {}),
    ((n(p18=" 123"), z()), {}), ((n(p88="01011900"), z()), {}), ((n(p88="17122026"), z()), {}),
    ((n(p111="  6106"), z()), {}), ((n(p111="0211  "), z()), {}),
    ((n(p117="03"), z()), {}), ((n(p119="12345678000194"), z()), {}),
    ((n(p133="17"), z()), {}), ((n(p135="31112026"), z()), {}),
    ((n(p160="000000000010001"), z()), {}), ((n(p217="12345678000195"), z()), {}),
    ((n(), z(protocol="0" * 25)), {}), ((n(), z(reserved="X")), {}), ((n(), z()), {"total": 12346}),
])
def test_caixa_tax_requires_financial_evidence_and_preserves_manual_cases(details, options):
    payment, = pagfor.parse_caixa_tax_return(file(*details, **options), production=True).batches[0].payments
    assert not payment.is_settled
    assert payment.raw_guide == details[0][110:230].decode("latin-1")


@pytest.mark.parametrize("reader", [pagfor.parse_caixa_tax_return, pagfor.parse_caixa_return])
@pytest.mark.parametrize("lote,registro", [("16", "17"), ("17", "16")])
def test_caixa_federal_tax_with_mismatched_type_preserves_raw_without_decoding(reader, lote, registro):
    detail = n(form=registro)
    payment, = reader(file(detail, z(), form=lote), production=True).batches[0].payments

    assert payment.guide is None
    assert payment.raw_guide == detail[110:230].decode("latin-1")
    assert not payment.is_settled


@pytest.mark.parametrize("form", ["16", "17"])
@pytest.mark.parametrize("revenue", ["     1", "999999", "000211", "  0000"])
def test_caixa_tax_requires_four_revenue_digits_after_two_spaces(form, revenue):
    detail = n(form=form, p111=revenue)
    payment, = pagfor.parse_caixa_tax_return(file(detail, z(), form=form), production=True).batches[0].payments
    assert payment.guide.revenue_code == revenue
    assert not payment.is_settled


@pytest.mark.parametrize("hour,settled", [("000000", True), ("235959", True), ("256099", False), ("ABCDEF", False)])
def test_caixa_tax_requires_valid_file_hour_for_settlement(hour, settled):
    header, *remaining = file(n(), z()).splitlines()
    payload = b"\r\n".join([header[:151] + hour.encode() + header[157:], *remaining])
    payment, = pagfor.parse_caixa_tax_return(payload, production=True).batches[0].payments
    assert payment.payer_reference == REFERENCE and payment.authentication.protocol == PROTOCOL
    assert payment.is_settled == settled


@pytest.mark.parametrize("line", [1, 2, 4], ids=["batch-header", "detail-n", "batch-trailer"])
@pytest.mark.parametrize("offset", [0, 2, 8])
def test_caixa_tax_only_accepts_confirmation_in_first_occurrence_pair(line, offset):
    lines = file(n(), z()).splitlines()
    raw = (" " * offset + "00").ljust(10)
    lines[line] = lines[line][:230] + raw.encode("ascii")
    batch_result, = pagfor.parse_caixa_tax_return(b"\r\n".join(lines), production=True).batches
    payment, = batch_result.payments
    assert payment.is_settled == (offset == 0)
    occurrences, raw_occurrences = {
        1: (batch_result.header_occurrences, batch_result.raw_header_occurrences),
        2: (payment.occurrences, payment.raw_occurrences),
        4: (batch_result.trailer_occurrences, batch_result.raw_trailer_occurrences),
    }[line]
    assert occurrences == ("00",) and raw_occurrences == raw


def test_caixa_tax_requires_detail_confirmation_and_preserves_blank_occurrences():
    batch_result, = pagfor.parse_caixa_tax_return(file(n(p231=" " * 10), z()), production=True).batches
    payment, = batch_result.payments
    assert not payment.is_settled and payment.occurrences == ()
    assert payment.raw_occurrences == batch_result.raw_header_occurrences == batch_result.raw_trailer_occurrences == " " * 10


@pytest.mark.parametrize(("raw_z_occurrences", "settled"), [(" " * 10, True), ("00" + " " * 8, False)])
def test_caixa_tax_requires_blank_z_occurrences_for_settlement(raw_z_occurrences, settled):
    lines = file(n(), z()).splitlines()
    z_index = next(index for index, line in enumerate(lines) if line[13:14] == b"Z")
    lines[z_index] = lines[z_index][:230] + raw_z_occurrences.encode("ascii")

    payment, = pagfor.parse_caixa_tax_return(b"\r\n".join(lines), production=True).batches[0].payments

    assert payment.is_settled is settled


@pytest.mark.parametrize("form,first_changes,second_changes,settled", [
    ("16", {}, {}, False),
    ("16", {}, {"p143": "00000000000000043"}, True),
    ("16", {"p143": "0" * 17}, {"p143": "0" * 17}, True),
    ("17", {}, {}, False),
    ("17", {}, {"p135": "102026"}, True),
])
def test_caixa_tax_uses_fiscal_identity_across_batches_independently_of_receipts(form, first_changes,
                                                                               second_changes, settled):
    first = batch(n(form=form, p18="101", **first_changes), z(), form=form, total=12345)
    second_amount = {"p160" if form == "16" else "p141": "000000000010001"}
    second = batch(n(lot=2, form=form, p18="102", p88="16122026", p96="000000000012346",
                     **second_amount, **second_changes), z(lot=2, protocol="2" * 25), lot=2, form=form, total=12346)
    result = pagfor.parse_caixa_tax_return(content(first, second), production=True)
    payments = [entry.payments[0] for entry in result.batches]
    assert [payment.payer_reference for payment in payments] == ["101", "102"]
    assert [payment.authentication.protocol for payment in payments] == [PROTOCOL, "2" * 25]
    assert [payment.is_settled for payment in payments] == [settled, settled]


@pytest.mark.parametrize("first_ref,second_ref,protocol,settled", [
    ("123", "000123", "2" * 25, False), ("123", "456", PROTOCOL, False), ("123", "456", "2" * 25, True),
])
def test_caixa_tax_detects_repeated_references_and_receipts_across_batches(first_ref, second_ref, protocol, settled):
    first = batch(n(p18=first_ref), z(), form="16", total=12345)
    second = batch(n(lot=2, form="17", p18=second_ref), z(lot=2, protocol=protocol), lot=2, form="17", total=12345)
    result = pagfor.parse_caixa_tax_return(content(first, second), production=True)
    assert [entry.payments[0].is_settled for entry in result.batches] == [settled, settled]


@pytest.mark.parametrize("details,form", [
    ((n(), z()), "11"), ((z(sequence=1), n(sequence=2)), "16"),
    ((n(), z(sequence=3)), "16"), ((n(), z(), z(sequence=3)), "16"),
    ((n(), record((1, "1040001300002B"))), "16"),
])
def test_caixa_tax_rejects_wrong_form_or_unbound_complement(details, form):
    with pytest.raises(ValueError):
        pagfor.parse_caixa_tax_return(file(*details, form=form), production=True)
