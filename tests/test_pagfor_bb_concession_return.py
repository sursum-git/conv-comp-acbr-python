from datetime import date
from decimal import Decimal

import pytest

from pagfor import parse_bb_concession_return
from pagfor_bb_return_fixtures import contents, record, w, z


def payment(batch=1, sequence=1, movement="000", codes="00", reference="00000000000000000001"):
    return record((1, f"001{batch:04d}3{sequence:05d}O{movement}"),
                  (18, "8" * 44), (62, "Água municipal"), (92, "1012202610122026"),
                  (108, "000000000012345"), (123, reference), (143, "ABC-0000000000000001"), (231, codes))


def lot(*details, batch=1, codes="", test_mode=False):
    return [record((1, f"001{batch:04d}1C9811003"), (51, "TS" if test_mode else "")),
            *details, record((1, f"001{batch:04d}5"), (18, f"{len(details) + 2:06d}"), (231, codes))]


def fgts_w1(batch=1, sequence=2, tax_identifier="01", revenue="0418  ", contributor_type="01", contributor_id="01234567890123",
            fgts_identifier="FGTS-00000000001", seal_number="LACRE-001", seal_digit="07", codes=""):
    return record(
        (1, f"001{batch:04d}3{sequence:05d}W19"), (177, tax_identifier), (179, revenue),
        (185, contributor_type), (187, contributor_id), (201, fgts_identifier),
        (217, seal_number), (226, seal_digit), (231, codes),
    )


@pytest.mark.parametrize("cross_batch", [False, True])
@pytest.mark.parametrize("second_payer,second_bank,expected", [
    ("PAYER-1", "BANK-2", False),
    ("PAYER-2", "BANK-1", False),
    ("PAYER-2", "BANK-2", True),
])
def test_concession_duplicate_identifiers_are_not_settled(cross_batch, second_payer, second_bank, expected):
    """Catches repeated company or bank references confirming two O records."""
    def with_refs(row, payer, bank):
        return row[:122] + payer.encode("ascii").ljust(20) + bank.encode("ascii").ljust(20) + row[162:]

    first = with_refs(payment(), "PAYER-1", "BANK-1")
    second = with_refs(payment(batch=2 if cross_batch else 1, sequence=1 if cross_batch else 2),
                       second_payer, second_bank)
    batches = (lot(first), lot(second, batch=2)) if cross_batch else (lot(first, second),)
    result = parse_bb_concession_return(contents(*batches, stage="PROCESSAMEN"))

    payments = [item for batch in result.batches for item in batch.payments]
    assert [item.is_settled for item in payments] == [expected, expected]


def _concession_references(row, payer, bank):
    return row[:122] + payer.encode("ascii").ljust(20) + bank.encode("ascii").ljust(20) + row[162:]


@pytest.mark.parametrize("reference", ["", "0" * 20, " 00 00 "])
def test_concession_without_useful_identifiers_stays_for_conference(reference):
    """Catches settlement of an O without a meaningful identifier."""
    row = _concession_references(payment(), reference, reference)
    item = parse_bb_concession_return(contents(lot(row), stage="PROCESSAMEN")).batches[0].payments[0]
    assert not item.is_settled


def test_concession_zero_space_reference_does_not_collide():
    first = _concession_references(payment(), " 00 00 ", "BANK-1")
    second = _concession_references(payment(sequence=2), " 00 00 ", "BANK-2")
    items = parse_bb_concession_return(contents(lot(first, second), stage="PROCESSAMEN")).batches[0].payments
    assert [item.is_settled for item in items] == [True, True]


@pytest.mark.parametrize("invalid_field", ["payer", "bank"])
@pytest.mark.parametrize("control", ["\x00", "\t", "\x7f"])
def test_concession_control_character_reference_stays_for_conference(invalid_field, control):
    """Catches a malformed reference confirming an O despite a second valid reference."""
    invalid = "REF" + control + "123"
    payer, bank = (invalid, "BANK-1") if invalid_field == "payer" else ("PAYER-1", invalid)
    item = parse_bb_concession_return(contents(
        lot(_concession_references(payment(), payer, bank)), stage="PROCESSAMEN",
    )).batches[0].payments[0]
    assert (item.payer_reference, item.our_number) == (payer, bank)
    assert not item.is_settled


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
    cancelled = payment(sequence=3, movement="999", codes="BF", reference="00002")
    cancelled = cancelled[:142] + b"CANCEL-BANK".ljust(20) + cancelled[162:]
    next_payment = payment(batch=2, reference="SECOND-PAYER")
    next_payment = next_payment[:142] + b"SECOND-BANK".ljust(20) + next_payment[162:]
    first = lot(payment(), z(), cancelled)
    second = lot(next_payment, batch=2)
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
    assert paid.raw_w_complements == ()
    assert paid.fgts_w1_complements == ()
    assert (paid.authentication.legal_authentication, paid.authentication.bank_protocol) == ("A" * 64, "P" * 25)
    assert (deleted.movement, deleted.occurrences, deleted.is_settled) == ("999", ("BF",), False)
    assert deleted.authentication is None
    assert batch_two.number == 2 and batch_two.payments[0].sequence == 1


def test_reads_repeated_w_complements_without_automatically_settling_the_group():
    first, second = w(sequence=2, text="FGTS W1 PRIMEIRO"), w(sequence=3, text="FGTS W2 SEGUNDO")
    item = parse_bb_concession_return(contents(lot(payment(), first, second, z(sequence=4)))).batches[0].payments[0]
    assert item.raw_w_complements == (first.decode("latin-1"), second.decode("latin-1"))
    assert item.authentication is not None
    assert not item.is_settled


def test_exposes_w1_fgts_fields_without_settling_the_bb_group():
    generic = w(sequence=2, text="COMPLEMENTO INFORMATIVO")
    non_fgts = fgts_w1(sequence=3, tax_identifier="99")
    first = fgts_w1(sequence=4)
    second = fgts_w1(sequence=5, revenue="0604  ", contributor_id="98765432109876",
                     fgts_identifier="FGTS-00000000002", seal_number="LACRE-002", seal_digit="08", codes="AA")
    item = parse_bb_concession_return(contents(lot(payment(), generic, non_fgts, first, second, z(sequence=6)))).batches[0].payments[0]

    assert item.raw_w_complements == (
        generic.decode("latin-1"), non_fgts.decode("latin-1"), first.decode("latin-1"), second.decode("latin-1"),
    )
    assert [(entry.sequence, entry.tax_identifier, entry.revenue_code, entry.contributor_type, entry.contributor_id,
             entry.fgts_identifier, entry.seal_number, entry.seal_digit, entry.occurrences)
            for entry in item.fgts_w1_complements] == [
                (4, "01", "0418", "01", "01234567890123", "FGTS-00000000001", "LACRE-001", "07", ()),
                (5, "01", "0604", "01", "98765432109876", "FGTS-00000000002", "LACRE-002", "08", ("AA",)),
            ]
    assert item.authentication is not None
    assert not item.is_settled


def test_associates_structured_w1_with_its_preceding_o_only():
    first_w = fgts_w1(sequence=2, fgts_identifier="FGTS-00000000001")
    second_w = fgts_w1(sequence=5, fgts_identifier="FGTS-00000000002")
    result = parse_bb_concession_return(contents(lot(
        payment(), first_w, z(sequence=3), payment(sequence=4, reference="00000000000000000002"), second_w, z(sequence=6),
    ))).batches[0]
    first, second = result.payments

    assert [entry.fgts_identifier for entry in first.fgts_w1_complements] == ["FGTS-00000000001"]
    assert [entry.fgts_identifier for entry in second.fgts_w1_complements] == ["FGTS-00000000002"]
    assert not first.is_settled and not second.is_settled


def test_preserves_malformed_w1_without_losing_the_following_payment():
    malformed = fgts_w1(sequence=2, codes="0 ")
    valid = fgts_w1(sequence=5, fgts_identifier="FGTS-00000000002")
    result = parse_bb_concession_return(contents(lot(
        payment(), malformed, z(sequence=3), payment(sequence=4, reference="00000000000000000002"), valid, z(sequence=6),
    ))).batches[0]
    first, second = result.payments

    assert first.raw_w_complements == (malformed.decode("latin-1"),)
    assert first.fgts_w1_complements == ()
    assert second.raw_w_complements == (valid.decode("latin-1"),)
    assert [entry.fgts_identifier for entry in second.fgts_w1_complements] == ["FGTS-00000000002"]
    assert not first.is_settled and not second.is_settled


def test_associates_w_complements_with_the_correct_o_in_a_multi_payment_batch():
    first_w = w(sequence=2, text="FGTS PRIMEIRO")
    second_w, third_w = w(sequence=5, text="FGTS SEGUNDO A"), w(sequence=6, text="FGTS SEGUNDO B")
    result = parse_bb_concession_return(contents(lot(
        payment(), first_w, z(sequence=3), payment(sequence=4, reference="00000000000000000002"),
        second_w, third_w, z(sequence=7),
    ))).batches[0]
    first, second = result.payments
    assert first.raw_w_complements == (first_w.decode("latin-1"),)
    assert second.raw_w_complements == (second_w.decode("latin-1"), third_w.decode("latin-1"))
    assert first.authentication is not None and second.authentication is not None
    assert not first.is_settled and not second.is_settled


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


@pytest.mark.parametrize("details", [
    (w(sequence=1),),
    (payment(), z(), w(sequence=3)),
    (payment(), w(), z(sequence=3), z(sequence=4)),
], ids=["orphan-w", "w-after-z", "duplicate-z-after-w"])
def test_rejects_w_groups_outside_the_physical_o_w_z_order(details):
    with pytest.raises(ValueError):
        parse_bb_concession_return(contents(lot(*details)))
