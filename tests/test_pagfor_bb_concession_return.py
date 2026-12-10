from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_bb_concession_return
from pagfor_bb_return_fixtures import contents, record, z


def payment(batch=1, sequence=1, movement="000", codes="00", reference="00000000000000000001"):
    return record((1, f"001{batch:04d}3{sequence:05d}O{movement}"),
                  (18, "8" * 44), (62, "Água municipal"), (92, "1012202610122026"),
                  (108, "000000000012345"), (123, reference), (143, "ABC-0000000000000001"), (231, codes))


def lot(*details, batch=1, codes="", test_mode=False):
    return [record((1, f"001{batch:04d}1C9811003"), (51, "TS" if test_mode else "")),
            *details, record((1, f"001{batch:04d}5"), (18, f"{len(details) + 2:06d}"), (231, codes))]


@pytest.mark.parametrize("data,error,message", [
    ("", TypeError, "Informe o conteúdo do arquivo de retorno em bytes."),
    (b"001", ValueError, "Linha 1: esperado registro BB de 240 bytes."),
    (b"", ValueError, "Esperados cabeçalho de retorno do BB e trailer de arquivo."),
    (contents(stage="INVALID"), ValueError, "Tipo de retorno BB desconhecido nas posições 181–191: 'INVALID    '."),
    (contents(), ValueError, "Esperado ao menos um lote de arrecadação."),
    (contents(lot(payment(batch=2), batch=2)), ValueError, "Esperado lote 0001, encontrado '0002'."),
    (contents(lot(payment())).replace(b"000001000005", b"000001000004"), ValueError,
     "Quantidade de lotes ou registros divergente no trailer de arquivo."),
])
def test_preserves_concession_envelope_errors(data, error, message):
    with pytest.raises(error) as raised:
        parse_bb_concession_return(data)
    assert str(raised.value) == message


def test_reads_two_batches_and_associates_optional_z_with_only_the_preceding_payment():
    first = lot(payment(), z(), payment(sequence=3, movement="999", codes="BF", reference="00002"))
    second = lot(payment(batch=2), batch=2)
    result = parse_bb_concession_return(contents(first, second, sep=b"\n"))
    assert result.kind == "PROCESSAMEN"
    batch_one, batch_two = result.batches
    paid, deleted = batch_one.payments
    assert (paid.sequence, paid.payer_reference, paid.our_number) == (1, "00000000000000000001", "ABC-0000000000000001")
    assert paid.occurrences == ("00",)
    assert (paid.barcode, paid.concessionaire_name) == ("8" * 44, "Água municipal")
    assert paid.due_date == paid.payment_date == date(2026, 12, 10)
    assert paid.payment_amount == Decimal("123.45")
    assert paid.is_settled and paid.movement == "000"
    assert (paid.authentication.legal_authentication, paid.authentication.bank_protocol) == ("A" * 64, "P" * 25)
    assert (deleted.movement, deleted.occurrences, deleted.is_settled) == ("999", ("BF",), False)
    assert deleted.authentication is None
    assert batch_two.number == 2 and batch_two.payments[0].sequence == 1


@pytest.mark.parametrize("stage,codes,movement,expected", [
    ("PREVIA    J", "00", "000", False), ("PREVIA", "BD", "000", False),
    ("CONSOLIDADJ", "00", "000", False), ("RECUSADO  J", "00", "000", False),
    ("PROCESSAMEN", "03", "000", True), ("PROCESSAMEJ", "00AA01BFZZ", "000", False),
    ("PROCESSAMEJ", "00", "999", False), ("PROCESSAMEJ", "", "000", False),
])
def test_settlement_requires_processing_and_positive_payment_occurrences(stage, codes, movement, expected):
    result = parse_bb_concession_return(contents(lot(payment(codes=codes, movement=movement)), stage=stage))
    item = result.batches[0].payments[0]
    assert item.occurrences == tuple(codes[i:i + 2] for i in range(0, len(codes), 2))
    assert item.is_settled is expected


def test_exposes_batch_and_z_occurrences_and_respects_test_mode():
    for batch in (lot(payment(), codes="HA"), lot(payment(), z(codes="ZZ")), lot(payment(), test_mode=True)):
        result = parse_bb_concession_return(contents(batch)).batches[0]
        assert not result.payments[0].is_settled
    assert parse_bb_concession_return(contents(lot(payment(), codes="HA"))).batches[0].trailer_occurrences == ("HA",)
    item = parse_bb_concession_return(contents(lot(payment(), z(codes="ZZ")))).batches[0].payments[0]
    assert item.authentication.occurrences == ("ZZ",)


def test_reads_rejected_payment_with_unusable_amount_and_dates():
    data = contents(lot(payment(codes="APAR")), stage="PREVIA    J")
    data = data.replace(b"1012202610122026000000000012345", b"0000000031022026" + b" " * 15)
    item = parse_bb_concession_return(data).batches[0].payments[0]
    assert item.payment_date is item.due_date is item.payment_amount is None
    assert item.occurrences == ("AP", "AR") and not item.is_settled


def test_test_file_never_confirms_production_settlement():
    data = contents(lot(payment()))
    data = data[:50] + b"TS" + data[52:]
    assert not parse_bb_concession_return(data).batches[0].payments[0].is_settled


@pytest.mark.parametrize("file_flag,batch_flag", [(b"XY", b"  "), (b"  ", b"00"), (b" T", b"XY")])
def test_unknown_environment_in_either_header_keeps_payment_unsettled(file_flag, batch_flag):
    batch = lot(payment())
    batch[0] = batch[0][:50] + batch_flag + batch[0][52:]
    data = contents(batch)
    data = data[:50] + file_flag + data[52:]
    item = parse_bb_concession_return(data).batches[0].payments[0]
    assert item.occurrences == ("00",) and not item.is_settled


@pytest.mark.parametrize("when,cents,expected_date,expected_amount", [
    (b"00000000", b"000000000000001", None, Decimal("0.01")),
    (b"31022026", b"000000000000001", None, Decimal("0.01")),
    (b"10122026", b" " * 15, date(2026, 12, 10), None),
    (b"10122026", b"0" * 15, date(2026, 12, 10), Decimal("0.00")),
])
def test_payment_is_preserved_but_requires_valid_date_and_positive_amount_for_settlement(
        when, cents, expected_date, expected_amount):
    row = payment()
    data = contents(lot(row[:99] + when + cents + row[122:], z()))
    item = parse_bb_concession_return(data).batches[0].payments[0]
    assert (item.occurrences, item.payment_date, item.payment_amount) == (("00",), expected_date, expected_amount)
    assert item.authentication is not None and not item.is_settled


@pytest.mark.parametrize("data", [contents(), contents(lot()), contents(lot(payment()), lot(batch=2))],
                         ids=["no-batches", "empty-batch", "second-batch-empty"])
def test_requires_at_least_one_payment_in_every_batch(data):
    with pytest.raises(ValueError):
        parse_bb_concession_return(data)


def test_preserves_header_occurrences_and_refuses_automatic_settlement_on_batch_error():
    batch = lot(payment())
    batch[0] = batch[0][:230] + b"AG        "
    result = parse_bb_concession_return(contents(batch)).batches[0]
    assert result.header_occurrences == ("AG",)
    assert not result.payments[0].is_settled


@pytest.mark.parametrize("data", [
    contents(lot(z(sequence=1))), contents(lot(payment(), z(), z(sequence=3))),
    contents(lot(payment(batch=2))), contents(lot(payment(sequence=2))),
    contents(lot(payment())).replace(b"00001O", b"00001W"),
    contents(lot(payment())).replace(b"00100011C9811", b"00100011C9831"),
    contents(lot(payment())).replace(b"00100015         000003", b"00100015         000004"),
    contents(lot(payment())).replace(b"00199999         000001000005", b"00199999         000001000004"),
    contents(lot(payment()))[1:], contents(lot(payment()))[:-5],
    contents(lot(payment())).replace(b"00100000", b"03300000"),
    contents(lot(payment()))[:142] + b"1" + contents(lot(payment()))[143:],
    contents(lot(payment(codes="0 "))), contents(lot(payment()), stage="DESCONHEC"),
], ids=[
    "orphan-z", "duplicate-z", "wrong-batch", "wrong-sequence", "unsupported-segment",
    "wrong-form", "batch-count", "file-count", "short-header", "short-trailer",
    "wrong-bank", "remittance", "partial-code", "unknown-stage",
])
def test_rejects_invalid_or_out_of_scope_file_without_partial_result(data):
    with pytest.raises(ValueError):
        parse_bb_concession_return(data)
