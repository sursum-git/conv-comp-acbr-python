from datetime import date
from decimal import Decimal, DefaultContext, Overflow, localcontext

import pytest

from pagfor import (
    BanrisulDdaReturn, BanrisulDdaReturnBatch, BanrisulDdaReturnH, BanrisulDdaReturnParty,
    BanrisulDdaReturnPayer, BanrisulDdaReturnTitle, BanrisulDdaReturnY03, parse_banrisul_dda_return,
)
from pagfor_bb_return_fixtures import record


def details(lot=1, start=1, movement="01", currency="09", nominal=12345, quantity=0):
    prefix = f"041{lot:04d}3"
    return [
        record((1, f"{prefix}{start:05d}G {movement}"), (18, "0419" + "1" * 40),
               (62, "2012345678000195"), (78, "CEDENTE"), (108, "31122026"),
               (116, f"{nominal:015d}{quantity:015d}{currency}"), (148, "FATURA-001"),
               (163, "01234"), (169, "GRAVATAÍ"), (179, "10201122026"), (190, "000000000000123"),
               (205, "120122026000000000000500"), (229, "00531122026")),
        record((1, f"{prefix}{start + 1:05d}H {movement}"), (18, "1000001234567890"),
               (34, "AVALISTA"), (74, "119122026000000000000222"), (98, "218122026000000000000333"),
               (122, "101012027000000000000444000000000000555"),
               (161, "PRIMEIRA MENSAGEM"), (201, "SEGUNDA MENSAGEM")),
        record((1, f"{prefix}{start + 2:05d}Y {movement}03"), (20, "2012345678000195"),
               (36, "SACADO"), (76, "RUA DAS FLORES"), (116, "CENTRO"),
               (131, "94000123GRAVATAÍ"), (154, "RS")),
    ]


def batch(*rows, lot=1, version="022", total=12345, quantity=0):
    return [
        record((1, f"041{lot:04d}1I03  {version}"), (18, "2012345678000195"), (34, "001234"),
               (54, "01234"), (60, "000000012345"), (73, "0EMPRESA")),
        *rows,
        record((1, f"041{lot:04d}5"), (18, f"{len(rows) + 2:06d}{total:018d}{quantity:018d}")),
    ]


def records(*lots, version="084"):
    rows = [record((1, "04100000"), (18, "212345678000195"), (33, "001234"), (53, "01234"),
                   (59, "000000012345"), (73, "EMPRESA"), (103, "BANRISUL"),
                   (143, "215122026150000000071"), (164, version), (167, "01600"),
                   (192, "RESERVA DA EMPRESA"))]
    for lot in lots:
        rows.extend(lot)
    rows.append(record((1, "04199999"), (18, f"{len(lots):06d}{len(rows) + 1:06d}000000")))
    return rows


def encode(rows):
    return b"\r\n".join(rows) + b"\r\n\x1a"


def change(row, position, value):
    start = position - 1
    return row[:start] + value + row[start + len(value):]


def test_reads_positions_in_all_three_segments_and_batch():
    rows = details()
    result = parse_banrisul_dda_return(encode(records(batch(*rows))))
    assert isinstance(result, BanrisulDdaReturn)
    assert (result.file_version, result.file_sequence, result.generated_on) == ("084", 71, date(2026, 12, 15))
    lot, = result.batches
    assert isinstance(lot, BanrisulDdaReturnBatch)
    assert (lot.number, lot.version, lot.company_registration_type, lot.company_registration_number,
            lot.agreement_code, lot.debit_branch, lot.debit_account, lot.company_name) == (
        1, "022", "2", "012345678000195", "001234", "01234", "000000012345", "EMPRESA",
    )
    title, = lot.titles
    assert isinstance(title, BanrisulDdaReturnTitle)
    assert title.raw_segments == tuple(row.decode("latin-1") for row in rows)
    assert title.beneficiary == BanrisulDdaReturnParty("2", "012345678000195", "CEDENTE")
    assert (title.barcode, title.document_number, title.due_date, title.nominal_amount) == (
        "0419" + "1" * 40, "FATURA-001", date(2026, 12, 31), Decimal("123.45"))
    assert (title.collecting_branch, title.collection_city, title.wallet_code, title.title_species,
            title.issued_on, title.daily_interest) == ("01234", "GRAVATAÍ", "1", "02", date(2026, 12, 1), Decimal("1.23"))
    assert (title.discount_one_code, title.discount_one_date, title.discount_one_amount, title.protest_code,
            title.protest_days, title.deadline_date) == ("1", date(2026, 12, 20), Decimal("5.00"), "0", "05", date(2026, 12, 31))
    h = title.h
    assert isinstance(h, BanrisulDdaReturnH)
    assert h.guarantor == BanrisulDdaReturnParty("1", "000001234567890", "AVALISTA")
    assert (h.discount_two_amount, h.discount_three_amount, h.fine_amount, h.allowance_amount) == (
        Decimal("2.22"), Decimal("3.33"), Decimal("4.44"), Decimal("5.55"))
    assert (h.discount_two_date, h.discount_three_date, h.fine_starts_on, h.message_one, h.message_two) == (
        date(2026, 12, 19), date(2026, 12, 18), date(2027, 1, 1), "PRIMEIRA MENSAGEM", "SEGUNDA MENSAGEM")
    assert isinstance(title.y03, BanrisulDdaReturnY03)
    assert title.y03.payer == BanrisulDdaReturnPayer("2", "012345678000195", "SACADO", "RUA DAS FLORES",
                                                     "CENTRO", "94000", "123", "GRAVATAÍ", "RS")
    assert (title.sequence, h.sequence, title.y03.sequence) == (1, 2, 3)


def test_preserves_duplicate_events_and_restarts_sequences_in_next_batch():
    rows = records(batch(*details(movement="02"), *details(start=4, movement="02"), total=24690),
                   batch(*details(lot=2, movement="31", currency="14", nominal=0, quantity=1234567),
                         lot=2, version="023", total=0, quantity=1234567), version="100")
    first, second = parse_banrisul_dda_return(encode(rows)).batches
    assert [(t.sequence, t.movement, t.h.movement, t.y03.movement) for t in first.titles] == [
        (1, "02", "02", "02"), (4, "02", "02", "02")]
    assert all(not hasattr(title, "is_settled") for title in first.titles)
    third, = second.titles
    assert (third.sequence, third.movement, second.version, third.nominal_amount, third.currency_quantity) == (
        1, "31", "023", Decimal("0.00"), Decimal("12.34567"))
    assert (second.total_amount, second.total_currency_quantity) == (Decimal("0.00"), Decimal("12.34567"))
    rows[-1] = change(rows[-1], 18, b"000001")
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(rows))


def test_preserves_unconvertible_optional_values():
    rows = details()
    rows[0] = change(rows[0], 108, b"31022026")
    rows[1] = change(rows[1], 131, b" " * 15)
    title, = parse_banrisul_dda_return(encode(records(batch(*rows)))).batches[0].titles
    assert (title.due_date_raw, title.due_date, title.h.fine_amount_raw, title.h.fine_amount) == (
        "31022026", None, " " * 15, None)


@pytest.mark.parametrize("transform", [
    lambda data: data[:-1], lambda data: data + b"\x1a", lambda data: data + b"\r\n",
    lambda data: data[:-3] + b"\x1a", lambda data: data.replace(b"\r\n", b"\n", 1),
    lambda data: data.replace(b"CEDENTE", b"CE\x1aENTE"), lambda data: data[:239] + data[240:],
    lambda data: data[:240] + b" " + data[240:],
])
def test_rejects_invalid_physical_file(transform):
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(transform(encode(records(batch(*details())))))


@pytest.mark.parametrize(("row", "pos", "value"), [
    (0, 8, b"1"), (0, 143, b"1"), (0, 164, b"083"), (0, 164, b"0A4"), (0, 172, b"X"),
    (1, 9, b"C"), (1, 10, b"20"), (1, 13, b"0"), (1, 14, b"021"), (1, 14, b"1A0"),
    (1, 40, b"9"), (1, 54, b"1"), (1, 59, b"X"), (1, 72, b"1"), (1, 73, b" "), (1, 104, b"X"),
    (2, 9, b"00002"), (2, 116, b"X"), (2, 131, b"X"), (2, 146, b"14"), (2, 229, b"1"), (2, 240, b"X"),
    (3, 16, b"02"), (4, 16, b"31"), (4, 18, b"53"), (4, 156, b"X"), (4, 1, b"033"),
    (5, 18, b"000004"), (5, 41, b"6"), (5, 59, b"1"), (5, 60, b"0"),
    (6, 4, b"0000"), (6, 24, b"000006"), (6, 35, b"1"), (6, 36, b"0"),
])
def test_rejects_invalid_controls_or_totals(row, pos, value):
    rows = records(batch(*details()))
    rows[row] = change(rows[row], pos, value)
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(rows))


@pytest.mark.parametrize("order", [(), (0,), (0, 1), (0, 2), (0, 2, 1), (1, 0, 2),
                                  (0, 1, 1, 2), (0, 1, 2, 2), (0, 0, 1, 2)])
def test_rejects_invalid_groups_even_with_valid_physical_sequence(order):
    originals = details()
    rows = [change(originals[i], 9, f"{seq:05d}".encode()) for seq, i in enumerate(order, 1)]
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(records(batch(*rows, total=order.count(0) * 12345))))


def test_checks_nominal_total_even_in_mixed_currency_batch():
    lot = batch(*details(), *details(start=4, currency="14", nominal=0, quantity=1234567),
                total=12345, quantity=1234567)
    result = parse_banrisul_dda_return(encode(records(lot)))
    assert result.batches[0].total_amount == Decimal("123.45")
    lot[-1] = change(lot[-1], 41, b"6")
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(records(lot)))


def test_rejects_unknown_movement_even_when_all_segments_agree():
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(records(batch(*details(movement="03")))))


def test_rejects_last_digit_mismatch_under_reduced_decimal_precision():
    rows = details(currency="14", nominal=0, quantity=123456789012345)
    lot = batch(*rows, total=0, quantity=123456789012346)
    with localcontext() as context:
        context.prec = 12
        with pytest.raises(ValueError):
            parse_banrisul_dda_return(encode(records(lot)))


def test_keeps_exact_values_and_both_sums_under_reduced_decimal_precision():
    lot = batch(*details(nominal=123456789012345),
                *details(start=4, currency="14", nominal=0, quantity=123456789012345),
                total=123456789012345, quantity=123456789012345)
    with localcontext() as context:
        context.prec = 12
        result, = parse_banrisul_dda_return(encode(records(lot))).batches
        assert context.prec == 12
    assert result.total_amount == result.titles[0].nominal_amount == Decimal("1234567890123.45")
    assert result.total_currency_quantity == result.titles[1].currency_quantity == Decimal("1234567890.12345")


@pytest.mark.parametrize("movement", ["01", "02"])
@pytest.mark.parametrize(("segment", "position"), [(0, 205), (1, 74), (1, 98)])
def test_rejects_discount_cancellation_outside_change_event(movement, segment, position):
    rows = details(movement=movement)
    rows[segment] = change(rows[segment], position, b"7")
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(records(batch(*rows))))


def test_change_event_preserves_discount_cancellations():
    g, h, y = details(movement="31")
    lot = batch(change(g, 205, b"7"), change(change(h, 74, b"7"), 98, b"7"), y)
    title, = parse_banrisul_dda_return(encode(records(lot))).batches[0].titles
    assert (title.movement, title.discount_one_code, title.h.discount_two_code,
            title.h.discount_three_code) == ("31", "7", "7", "7")


def test_rejects_mismatched_quantities_when_default_context_overflows_silently(monkeypatch):
    monkeypatch.setattr(DefaultContext, "Emax", 8)
    monkeypatch.setitem(DefaultContext.traps, Overflow, False)
    rows = details(currency="14", nominal=0, quantity=123456789012345)
    with pytest.raises(ValueError):
        parse_banrisul_dda_return(encode(records(batch(*rows, total=0, quantity=123456789012346))))
    lot, = parse_banrisul_dda_return(encode(records(batch(*rows, total=0, quantity=123456789012345)))).batches
    assert lot.total_currency_quantity == lot.titles[0].currency_quantity == Decimal("1234567890.12345")
